"""
main.py - FastAPI Web Server for Favor Trader
==============================================

This is the entry point of the application. It:
- Defines all API endpoints (routes)
- Handles HTTP requests and responses
- Coordinates between database and AI systems

WHY FASTAPI?
- Modern Python async support (handles many users)
- Automatic API documentation (visit /docs when running)
- Type hints = fewer bugs and better IDE support
- Easy to learn, hard to outgrow

RUN THE SERVER:
    cd backend
    uvicorn main:app --reload

Then visit:
    http://localhost:8000        - API root
    http://localhost:8000/docs   - Interactive API docs (try it!)
    http://localhost:8000/redoc  - Alternative docs

TEACHING POINT: Each @app.get/post/etc decorator turns a Python
function into an HTTP endpoint. FastAPI handles JSON conversion,
validation, and error responses automatically.
"""

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
import os

from database import get_db, init_db, seed_demo_data
from models import User, Favor, Match, FavorType, FavorStatus
from ai_coordinator import find_matches_for_favor

# ---------------------------------------------------------------------------
# APP INITIALIZATION
# ---------------------------------------------------------------------------

# Create the FastAPI application instance
app = FastAPI(
    title="Favor Trader",
    description="A community coordination app for exchanging skills and resources without money.",
    version="1.0.0",
)

# Enable CORS (Cross-Origin Resource Sharing)
# This allows the frontend (different origin) to call our API
# TEACHING POINT: In production, replace "*" with your actual domain
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins for demo
    allow_credentials=True,
    allow_methods=["*"],  # Allows all HTTP methods
    allow_headers=["*"],  # Allows all headers
)


# Initialize database on startup
@app.on_event("startup")
async def startup_event():
    """
    Runs when the server starts.
    Creates database tables and seeds demo data if empty.
    """
    init_db()
    seed_demo_data()
    print("🚀 Favor Trader API ready!")


# ---------------------------------------------------------------------------
# PYDANTIC MODELS (Request/Response Schemas)
# ---------------------------------------------------------------------------

# TEACHING POINT: Pydantic models define the "shape" of data.
# FastAPI uses them to validate incoming requests and document the API.

class UserCreate(BaseModel):
    """Schema for creating a new user."""
    name: str
    bio: Optional[str] = ""


class UserResponse(BaseModel):
    """Schema for user data in responses."""
    id: int
    name: str
    bio: str
    
    class Config:
        from_attributes = True  # Allows conversion from SQLAlchemy models


class FavorCreate(BaseModel):
    """Schema for creating a new favor."""
    user_id: int
    favor_type: str  # "offer" or "request"
    title: str
    description: str
    category: Optional[str] = "general"


class FavorResponse(BaseModel):
    """Schema for favor data in responses."""
    id: int
    user_id: int
    user_name: Optional[str] = None
    favor_type: str
    title: str
    description: str
    category: str
    status: str
    
    class Config:
        from_attributes = True


class MatchResponse(BaseModel):
    """Schema for match data in responses."""
    id: int
    offer_id: int
    offer_title: str
    offer_user: str
    request_id: int
    request_title: str
    request_user: str
    confidence_score: int
    ai_reasoning: str
    is_confirmed: bool


# ---------------------------------------------------------------------------
# API ROUTES: USERS
# ---------------------------------------------------------------------------

@app.get("/")
async def root():
    """Health check / welcome endpoint."""
    return {
        "message": "Welcome to Favor Trader!",
        "docs": "/docs",
        "status": "running"
    }


@app.post("/users", response_model=UserResponse)
async def create_user(user: UserCreate, db: Session = Depends(get_db)):
    """
    Create a new community member.
    
    TEACHING POINT: The `Depends(get_db)` is dependency injection.
    FastAPI automatically:
    1. Calls get_db() to create a database session
    2. Passes it to this function as `db`
    3. Closes the session after the request completes
    """
    db_user = User(name=user.name, bio=user.bio)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)  # Get the auto-generated ID
    return db_user


@app.get("/users", response_model=list[UserResponse])
async def get_users(db: Session = Depends(get_db)):
    """List all community members."""
    return db.query(User).all()


@app.get("/users/{user_id}", response_model=UserResponse)
async def get_user(user_id: int, db: Session = Depends(get_db)):
    """Get a specific user by ID."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


# ---------------------------------------------------------------------------
# API ROUTES: FAVORS
# ---------------------------------------------------------------------------

@app.post("/favors", response_model=FavorResponse)
async def create_favor(favor: FavorCreate, db: Session = Depends(get_db)):
    """
    Post a new favor (offer or request).
    
    This is where the AI matching magic happens!
    After creating the favor, we ask Claude to find matches.
    
    FLOW:
    1. Validate the user exists
    2. Create the favor in database
    3. Fetch all active favors
    4. Send to Claude for matching
    5. Store any matches found
    6. Return the new favor
    """
    # Verify user exists
    user = db.query(User).filter(User.id == favor.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Convert string to enum
    try:
        favor_type = FavorType(favor.favor_type)
    except ValueError:
        raise HTTPException(
            status_code=400, 
            detail="favor_type must be 'offer' or 'request'"
        )
    
    # Create the favor
    db_favor = Favor(
        user_id=favor.user_id,
        favor_type=favor_type,
        title=favor.title,
        description=favor.description,
        category=favor.category
    )
    db.add(db_favor)
    db.commit()
    db.refresh(db_favor)
    
    # Now find matches using AI
    all_active = db.query(Favor).filter(
        Favor.status == FavorStatus.ACTIVE
    ).all()
    
    matches = find_matches_for_favor(db_favor, all_active)
    
    # Store matches in database
    for match_data in matches:
        # Determine which is offer and which is request
        if db_favor.favor_type == FavorType.OFFER:
            offer_id = db_favor.id
            request_id = match_data["favor_id"]
        else:
            offer_id = match_data["favor_id"]
            request_id = db_favor.id
        
        db_match = Match(
            offer_id=offer_id,
            request_id=request_id,
            confidence_score=match_data["score"],
            ai_reasoning=match_data["reasoning"]
        )
        db.add(db_match)
    
    db.commit()
    
    # Build response with user name
    return {
        "id": db_favor.id,
        "user_id": db_favor.user_id,
        "user_name": user.name,
        "favor_type": db_favor.favor_type.value,
        "title": db_favor.title,
        "description": db_favor.description,
        "category": db_favor.category,
        "status": db_favor.status.value
    }


@app.get("/favors", response_model=list[FavorResponse])
async def get_favors(
    favor_type: Optional[str] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    List favors with optional filters.
    
    Query parameters:
    - favor_type: "offer" or "request" to filter
    - category: filter by category
    """
    query = db.query(Favor).filter(Favor.status == FavorStatus.ACTIVE)
    
    if favor_type:
        try:
            query = query.filter(Favor.favor_type == FavorType(favor_type))
        except ValueError:
            pass  # Ignore invalid filter
    
    if category:
        query = query.filter(Favor.category == category)
    
    favors = query.all()
    
    # Enrich with user names
    return [{
        "id": f.id,
        "user_id": f.user_id,
        "user_name": f.user.name if f.user else None,
        "favor_type": f.favor_type.value,
        "title": f.title,
        "description": f.description,
        "category": f.category,
        "status": f.status.value
    } for f in favors]


@app.get("/favors/{favor_id}", response_model=FavorResponse)
async def get_favor(favor_id: int, db: Session = Depends(get_db)):
    """Get a specific favor by ID."""
    favor = db.query(Favor).filter(Favor.id == favor_id).first()
    if not favor:
        raise HTTPException(status_code=404, detail="Favor not found")
    return {
        "id": favor.id,
        "user_id": favor.user_id,
        "user_name": favor.user.name if favor.user else None,
        "favor_type": favor.favor_type.value,
        "title": favor.title,
        "description": favor.description,
        "category": favor.category,
        "status": favor.status.value
    }


# ---------------------------------------------------------------------------
# API ROUTES: MATCHES
# ---------------------------------------------------------------------------

@app.get("/matches", response_model=list[MatchResponse])
async def get_matches(user_id: Optional[int] = None, db: Session = Depends(get_db)):
    """
    Get all matches, optionally filtered by user.
    
    If user_id provided, returns matches where that user is involved
    (either as the offer or request poster).
    """
    query = db.query(Match)
    
    if user_id:
        # Find favors by this user, then their matches
        user_favors = db.query(Favor.id).filter(Favor.user_id == user_id).subquery()
        query = query.filter(
            (Match.offer_id.in_(user_favors)) | 
            (Match.request_id.in_(user_favors))
        )
    
    matches = query.all()
    
    # Enrich with favor and user details
    results = []
    for m in matches:
        offer = db.query(Favor).filter(Favor.id == m.offer_id).first()
        request = db.query(Favor).filter(Favor.id == m.request_id).first()
        
        if offer and request:
            results.append({
                "id": m.id,
                "offer_id": m.offer_id,
                "offer_title": offer.title,
                "offer_user": offer.user.name if offer.user else "Unknown",
                "request_id": m.request_id,
                "request_title": request.title,
                "request_user": request.user.name if request.user else "Unknown",
                "confidence_score": m.confidence_score,
                "ai_reasoning": m.ai_reasoning,
                "is_confirmed": m.is_confirmed
            })
    
    return results


@app.post("/matches/{match_id}/accept")
async def accept_match(
    match_id: int,
    user_id: int,
    db: Session = Depends(get_db)
):
    """
    Accept a match as one of the participants.

    Both the offer poster and request poster must accept
    for the match to be confirmed.
    """
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    # Determine which side this user is on
    offer = db.query(Favor).filter(Favor.id == match.offer_id).first()
    request = db.query(Favor).filter(Favor.id == match.request_id).first()

    if offer and offer.user_id == user_id:
        match.offer_accepted = True
    elif request and request.user_id == user_id:
        match.request_accepted = True
    else:
        raise HTTPException(status_code=403, detail="User not part of this match")

    # Check if both accepted
    if match.offer_accepted and match.request_accepted:
        match.is_confirmed = True
        # Update favor statuses
        if offer:
            offer.status = FavorStatus.MATCHED
        if request:
            request.status = FavorStatus.MATCHED

    db.commit()

    return {
        "match_id": match_id,
        "offer_accepted": match.offer_accepted,
        "request_accepted": match.request_accepted,
        "is_confirmed": match.is_confirmed
    }


@app.get("/matches/{match_id}/introduction")
async def get_introduction(match_id: int, db: Session = Depends(get_db)):
    """
    Generate a personalized introduction message for a confirmed match.

    Uses Claude to craft a warm, friendly introduction that:
    - Acknowledges what each person brings to the exchange
    - Suggests next steps
    - Helps break the ice

    Only works for confirmed matches (both parties accepted).
    """
    from ai_coordinator import facilitate_introduction

    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    if not match.is_confirmed:
        raise HTTPException(
            status_code=400,
            detail="Match must be confirmed by both parties before generating introduction"
        )

    # Fetch the offer and request with user details
    offer = db.query(Favor).filter(Favor.id == match.offer_id).first()
    request = db.query(Favor).filter(Favor.id == match.request_id).first()

    if not offer or not request:
        raise HTTPException(status_code=404, detail="Favor data not found")

    # Generate the introduction using Claude
    introduction = facilitate_introduction(offer, request)

    return {
        "match_id": match_id,
        "introduction": introduction,
        "offer_user": offer.user.name if offer.user else "Unknown",
        "request_user": request.user.name if request.user else "Unknown"
    }


# ---------------------------------------------------------------------------
# STATIC FILE SERVING (FRONTEND)
# ---------------------------------------------------------------------------

# Serve frontend files from ../frontend directory
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")

if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
    
    @app.get("/app")
    async def serve_frontend():
        """Serve the main frontend application."""
        return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


# ---------------------------------------------------------------------------
# MAIN ENTRY POINT
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
