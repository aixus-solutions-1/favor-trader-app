"""
database.py - Database Connection & Session Management
======================================================

This module handles:
- Creating the SQLite database file
- Managing database sessions (connections)
- Providing a clean interface for the rest of the app

WHY SQLITE FOR DEMO?
- Zero configuration: just a file, no server needed
- Perfect for development and small communities
- Easy to backup: just copy the .db file
- Swap to PostgreSQL later by changing one line

TEACHING POINT: Database sessions are like "conversations"
with the database. You open one, do your work, then close it.
The `get_db()` function below handles this automatically.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from contextlib import contextmanager
import os

from models import Base

# ---------------------------------------------------------------------------
# DATABASE CONFIGURATION
# ---------------------------------------------------------------------------

# Database file location - can be overridden with environment variable
# This lets you use different databases for dev/test/production
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./favor_trader.db")

# TEACHING POINT: For PostgreSQL in production, you'd use:
# DATABASE_URL = "postgresql://user:password@localhost/favor_trader"

# Create the database engine
# - check_same_thread=False is SQLite-specific (needed for FastAPI's async)
# - echo=True logs all SQL queries (helpful for learning, disable in prod)
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
    echo=False  # Set to True to see all SQL queries in console
)

# Session factory - creates new database sessions
# - autocommit=False: you control when changes are saved
# - autoflush=False: you control when changes are sent to DB
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# ---------------------------------------------------------------------------
# DATABASE INITIALIZATION
# ---------------------------------------------------------------------------

def init_db():
    """
    Create all database tables if they don't exist.
    
    TEACHING POINT: This reads all the classes that inherit from Base
    (User, Favor, Match) and creates corresponding tables in SQLite.
    
    Safe to call multiple times - won't destroy existing data.
    """
    Base.metadata.create_all(bind=engine)
    print("✓ Database initialized")


def reset_db():
    """
    ⚠️ DANGER: Drops all tables and recreates them.
    
    Use only for:
    - Starting fresh during development
    - Resetting demo data
    
    NEVER use in production with real user data!
    """
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    print("✓ Database reset (all data cleared)")


# ---------------------------------------------------------------------------
# SESSION MANAGEMENT
# ---------------------------------------------------------------------------

def get_db():
    """
    Dependency injection for FastAPI routes.
    
    TEACHING POINT: This is a "generator function" (note the `yield`).
    FastAPI uses it to:
    1. Create a database session before handling a request
    2. Give that session to your route function
    3. Automatically close the session after the request
    
    Usage in routes:
    ```python
    @app.get("/users")
    def get_users(db: Session = Depends(get_db)):
        return db.query(User).all()
    ```
    
    The `finally` block ensures the session closes even if errors occur.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_context():
    """
    Context manager for non-FastAPI code (scripts, tests, etc.)
    
    Usage:
    ```python
    with get_db_context() as db:
        users = db.query(User).all()
    ```
    
    TEACHING POINT: The @contextmanager decorator turns a generator
    into something you can use with `with` statements. Same pattern
    as opening files: resources are cleaned up automatically.
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()  # Save changes if no errors
    except Exception:
        db.rollback()  # Undo changes if something went wrong
        raise
    finally:
        db.close()


# ---------------------------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------------------------

def seed_demo_data():
    """
    Populate database with example data for testing and demos.
    
    CUSTOMIZE THIS for your community! Change the example users
    and favors to reflect real skills in your pod.
    """
    from models import User, Favor, FavorType
    
    with get_db_context() as db:
        # Check if we already have data
        if db.query(User).count() > 0:
            print("Database already has data, skipping seed")
            return
        
        # Create example community members
        users = [
            User(
                name="Alex Chen",
                bio="Software developer, love teaching coding. Can help with Python, web dev, and automation."
            ),
            User(
                name="Maria Santos",
                bio="Urban gardener with 10 years experience. Happy to share seedlings and knowledge!"
            ),
            User(
                name="Jordan Williams",
                bio="Handyperson and bike mechanic. If it's broken, I can probably fix it."
            ),
            User(
                name="Sam Patel",
                bio="Home cook and meal prep enthusiast. Love sharing recipes and techniques."
            ),
        ]
        
        for user in users:
            db.add(user)
        
        db.flush()  # Get user IDs before creating favors
        
        # Create example favors
        favors = [
            # Alex's offers and requests
            Favor(
                user_id=users[0].id,
                favor_type=FavorType.OFFER,
                title="Python tutoring",
                description="Can teach Python basics to intermediate. 1-2 hour sessions, flexible schedule. Good for beginners who want to automate tasks or learn programming fundamentals.",
                category="education"
            ),
            Favor(
                user_id=users[0].id,
                favor_type=FavorType.REQUEST,
                title="Help with vegetable garden",
                description="Want to start a small vegetable garden on my balcony. Need advice on what grows well in containers and how to get started.",
                category="gardening"
            ),
            
            # Maria's offers and requests
            Favor(
                user_id=users[1].id,
                favor_type=FavorType.OFFER,
                title="Garden consultation",
                description="Can help plan and start your garden. Know what grows well locally, companion planting, organic pest control. Can share starter plants too!",
                category="gardening"
            ),
            Favor(
                user_id=users[1].id,
                favor_type=FavorType.REQUEST,
                title="Set up automated watering",
                description="Looking for help setting up a simple automated watering system with a timer. Not very tech-savvy but willing to learn!",
                category="tech"
            ),
            
            # Jordan's offers and requests
            Favor(
                user_id=users[2].id,
                favor_type=FavorType.OFFER,
                title="Bike repair and maintenance",
                description="Can fix most bike issues: flat tires, brake adjustment, gear tuning, chain replacement. Have tools and basic parts. Teach you to do it yourself!",
                category="repair"
            ),
            Favor(
                user_id=users[2].id,
                favor_type=FavorType.REQUEST,
                title="Learn to cook healthy meals",
                description="Trying to eat healthier but my cooking skills are basic. Would love to learn some simple, nutritious recipes I can make in bulk.",
                category="food"
            ),
            
            # Sam's offers and requests
            Favor(
                user_id=users[3].id,
                favor_type=FavorType.OFFER,
                title="Meal prep coaching",
                description="Can teach batch cooking and meal prep. Save time and money while eating well! I'll share my favorite recipes and techniques.",
                category="food"
            ),
            Favor(
                user_id=users[3].id,
                favor_type=FavorType.REQUEST,
                title="Fix squeaky bike brakes",
                description="My bike brakes squeak loudly and don't feel as responsive as they used to. Need someone to take a look.",
                category="repair"
            ),
        ]
        
        for favor in favors:
            db.add(favor)
        
        print(f"✓ Seeded {len(users)} users and {len(favors)} favors")


# Run initialization when this module is imported
if __name__ == "__main__":
    init_db()
    seed_demo_data()
