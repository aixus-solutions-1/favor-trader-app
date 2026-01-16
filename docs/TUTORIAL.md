# Favor Trader: Complete Tutorial

**A comprehensive guide to understanding, customizing, and deploying the Favor Trader app.**

This document is designed for teaching. Every concept is explained with context and rationale.

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Backend Deep Dive](#backend-deep-dive)
3. [AI Integration Explained](#ai-integration-explained)
4. [Frontend Walkthrough](#frontend-walkthrough)
5. [Customization Guide](#customization-guide)
6. [Deployment Options](#deployment-options)
7. [Extending the App](#extending-the-app)

---

## Architecture Overview

### Why This Stack?

**Backend: Python + FastAPI**
- Python is readable and widely known
- FastAPI is modern, fast, and auto-generates documentation
- Type hints catch bugs early and improve IDE support
- Async support handles many concurrent users

**Database: SQLite**
- Zero configuration - just a file
- Perfect for development and small communities (<1000 users)
- Easy backup: copy one file
- Swap to PostgreSQL for production with minimal code changes

**Frontend: Vanilla HTML/CSS/JS as a PWA**
- No build step, no npm, no framework complexity
- Works on any web server
- PWA = installable on mobile devices
- Easy to understand and modify

**AI: Claude API**
- Natural language understanding for matching
- Explains reasoning (transparency)
- Easy to customize via prompts
- No ML training required

### Data Flow

```
User Action          Frontend              Backend              Claude
     │                   │                    │                   │
     │ Posts favor       │                    │                   │
     ├──────────────────▶│ POST /favors       │                   │
     │                   ├───────────────────▶│                   │
     │                   │                    │ Save to DB        │
     │                   │                    │ Get all favors    │
     │                   │                    │ Build prompt      │
     │                   │                    ├──────────────────▶│
     │                   │                    │                   │ Analyze
     │                   │                    │◀──────────────────┤ Return matches
     │                   │                    │ Store matches     │
     │                   │◀───────────────────┤                   │
     │◀──────────────────┤ Show confirmation  │                   │
```

---

## Backend Deep Dive

### models.py - The Data Layer

**Why SQLAlchemy?**

SQLAlchemy is an ORM (Object-Relational Mapper). Instead of writing:

```sql
INSERT INTO users (name, bio) VALUES ('Alice', 'Developer');
```

You write:

```python
user = User(name='Alice', bio='Developer')
db.add(user)
db.commit()
```

Benefits:
- Python objects instead of SQL strings
- Type safety and IDE autocomplete
- Database-agnostic (switch databases without rewriting queries)
- Relationships handled automatically

**Key Models:**

```python
class User:
    # Community members
    id: int           # Unique identifier
    name: str         # Display name
    bio: str          # Self-description
    favors: list      # Relationship to their posted favors

class Favor:
    # Something offered or requested
    id: int
    user_id: int      # Who posted it
    favor_type: enum  # OFFER or REQUEST
    title: str        # Short summary
    description: str  # Detailed explanation (what Claude reads)
    category: str     # For filtering/organization
    status: enum      # ACTIVE, MATCHED, COMPLETED, CANCELLED

class Match:
    # AI-suggested pairing
    offer_id: int         # The offer favor
    request_id: int       # The request favor
    confidence_score: int # 0-100 from Claude
    ai_reasoning: str     # Why Claude matched them
    is_confirmed: bool    # Both parties accepted
```

### database.py - Connection Management

**Sessions Explained:**

A database session is like a conversation:
1. Open a session (start conversation)
2. Do your operations (ask questions, make changes)
3. Commit (finalize changes) or rollback (undo changes)
4. Close session (end conversation)

FastAPI's `Depends(get_db)` handles this automatically:

```python
@app.get("/users")
def get_users(db: Session = Depends(get_db)):
    # db is automatically created before this runs
    # and closed after the response is sent
    return db.query(User).all()
```

### main.py - The API Server

**Route Structure:**

Each route follows a pattern:
1. Validate input (Pydantic does this automatically)
2. Check authorization (who's making this request?)
3. Perform the operation
4. Return the result

Example breakdown:

```python
@app.post("/favors")  # HTTP method and path
async def create_favor(
    favor: FavorCreate,           # Validated input
    db: Session = Depends(get_db) # Database session
):
    # 1. Verify user exists
    user = db.query(User).filter(User.id == favor.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # 2. Create the favor
    db_favor = Favor(...)
    db.add(db_favor)
    db.commit()
    
    # 3. Trigger AI matching
    matches = find_matches_for_favor(db_favor, all_active_favors)
    
    # 4. Store matches
    for match in matches:
        db.add(Match(...))
    db.commit()
    
    # 5. Return result
    return db_favor
```

---

## AI Integration Explained

### How Matching Works

The matching system sends Claude a structured prompt with:
1. The new favor that was just posted
2. All compatible existing favors (opposite type, different user)
3. Instructions for how to evaluate matches
4. Expected output format

**The Prompt Structure:**

```
You are a community coordinator helping match people who can help each other.

A community member just posted this OFFER:
Title: Python tutoring
Description: Can teach Python basics to intermediate. 1-2 hour sessions...

Here are the active REQUESTS from other community members:
[ID:1] Learn to code: Looking for someone to teach me programming basics...
[ID:2] Fix my script: Need help debugging a Python script...
[ID:3] Garden advice: Want help starting a vegetable garden...

Your task: Find the best matches and explain why they're compatible.

SCORING GUIDE:
- 90-100: Perfect match (exact skill/need alignment)
- 70-89: Strong match (related skills, likely helpful)
- 50-69: Possible match (some relevance)
- Below 50: Don't include

Respond with ONLY a JSON array:
[
  {"favor_id": 1, "score": 85, "reasoning": "..."},
  {"favor_id": 2, "score": 72, "reasoning": "..."}
]
```

**Why This Design?**

1. **Clear role definition** - "community coordinator" sets context
2. **Structured data** - Easy for Claude to parse
3. **Scoring criteria** - Consistent evaluation
4. **Output format** - JSON for reliable parsing

### Customizing the AI

To change how matching works, edit `ai_coordinator.py`:

**Adjust scoring criteria:**
```python
# In build_matching_prompt()
SCORING GUIDE:
- 90-100: Perfect match (exact skill/need alignment)
- 70-89: Strong match (related skills, likely helpful)
```

**Add context awareness:**
```python
# Add location to the prompt
f"Location: {new_favor.location}"
f"Available times: {new_favor.availability}"
```

**Change matching strategy:**
```python
# Only return very confident matches
matches = [m for m in matches if m["score"] >= 80]
```

---

## Frontend Walkthrough

### index.html - App Structure

The HTML is a single-page app with three views:
1. **Feed** - Browse all offers and requests
2. **Post** - Create a new favor
3. **Matches** - See your suggested matches

Navigation switches between views by toggling CSS classes:

```html
<section id="view-feed" class="view active">...</section>
<section id="view-post" class="view">...</section>
<section id="view-matches" class="view">...</section>
```

### styles.css - Design System

CSS custom properties create a consistent design system:

```css
:root {
    --primary: #2d5a45;      /* Main brand color */
    --accent: #c4704b;       /* Call-to-action color */
    --bg-primary: #faf7f2;   /* Background */
    --text-primary: #2c2c2c; /* Main text */
}

/* Use variables everywhere */
.button {
    background: var(--accent);
}
```

**To change the theme:** Update the `:root` variables. Everything updates automatically.

### app.js - Application Logic

The JavaScript is organized into modules:

```javascript
const api = { ... };  // Server communication
const ui = { ... };   // DOM manipulation
const app = { ... };  // Business logic
```

**API calls use fetch():**
```javascript
async request(endpoint, options = {}) {
    const response = await fetch(`${API_BASE}${endpoint}`, {
        headers: { 'Content-Type': 'application/json' },
        ...options
    });
    return await response.json();
}
```

**UI updates manipulate the DOM:**
```javascript
renderFavors(favors) {
    list.innerHTML = favors.map(favor => `
        <article class="favor-card">
            <h3>${escapeHtml(favor.title)}</h3>
            <p>${escapeHtml(favor.description)}</p>
        </article>
    `).join('');
}
```

### PWA Features

**manifest.json** makes the app installable:
- Users can "Add to Home Screen" on mobile
- Opens in standalone mode (no browser chrome)
- Custom icon and splash screen

**sw.js** (service worker) enables offline use:
- Caches static assets on first load
- Serves cached content when offline
- Updates cache when online

---

## Customization Guide

### Adding New Fields

**Example: Add location to favors**

1. Update the model (`models.py`):
```python
class Favor(Base):
    # ... existing fields ...
    location = Column(String(100), default="")
```

2. Update the API schema (`main.py`):
```python
class FavorCreate(BaseModel):
    # ... existing fields ...
    location: Optional[str] = ""
```

3. Update the form (`index.html`):
```html
<div class="form-group">
    <label for="favor-location">Location</label>
    <input type="text" id="favor-location" placeholder="e.g., Downtown, Remote">
</div>
```

4. Update form submission (`app.js`):
```javascript
const location = document.getElementById('favor-location').value;
```

5. Update the AI prompt (`ai_coordinator.py`):
```python
f"Location: {new_favor.location}"
```

### Changing Categories

Edit the category options in `index.html`:

```html
<select id="favor-category">
    <option value="general">General</option>
    <option value="childcare">Childcare</option>
    <option value="transportation">Transportation</option>
    <option value="home-repair">Home Repair</option>
    <!-- Add your community's common needs -->
</select>
```

### Styling Changes

Edit CSS variables in `styles.css`:

```css
:root {
    /* Change these for a different look */
    --primary: #4a90a4;      /* Blue instead of green */
    --accent: #e6a832;       /* Gold accent */
    --font-display: 'Playfair Display', serif;
}
```

---

## Deployment Options

### Option 1: Local Network (Simplest)

Run on one computer, access from any device on the same WiFi:

```bash
# Get your local IP
hostname -I  # Linux
ipconfig     # Windows

# Run server on all interfaces
uvicorn main:app --host 0.0.0.0 --port 8000

# Access from other devices
http://192.168.1.XXX:8000/app
```

### Option 2: Cloud VM (DigitalOcean, Linode, etc.)

1. Create a $5/month VM (Ubuntu 22.04)
2. Install Python and dependencies
3. Use nginx as reverse proxy
4. Enable HTTPS with Let's Encrypt

```bash
# On the server
sudo apt update
sudo apt install python3-pip nginx certbot

# Clone your code
git clone your-repo favor-trader
cd favor-trader/backend
pip install -r requirements.txt

# Run with production server
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker
```

### Option 3: Platform as a Service (Render, Railway)

Easiest cloud option - just push your code:

1. Create account on Render.com
2. Connect your GitHub repo
3. Set environment variable: `ANTHROPIC_API_KEY`
4. Deploy!

---

## Extending the App

### Add User Authentication

Replace the demo user selector with real auth:

1. Add password field to User model
2. Use `passlib` for password hashing
3. Add `/login` and `/register` endpoints
4. Use JWT tokens for session management
5. Add `Authorization` header to API calls

Libraries: `python-jose`, `passlib`, `bcrypt`

### Add Notifications

Alert users when they get matched:

1. **Email**: Use `sendgrid` or `mailgun` API
2. **Push notifications**: Add web push with `pywebpush`
3. **In-app**: Poll `/matches` periodically or use WebSockets

### Add Reputation System

Track successful exchanges:

```python
class User(Base):
    # ... existing ...
    completed_exchanges = Column(Integer, default=0)
    rating = Column(Float, default=0.0)
```

### Integrate with Chat

Connect to your community's communication:

- **Discord**: Use `discord.py` to post matches to a channel
- **Slack**: Use Slack webhooks for notifications
- **Matrix**: Use `matrix-nio` for decentralized chat

---

## Troubleshooting

### "ANTHROPIC_API_KEY not set"

The API key environment variable isn't being read:

```bash
# Check if it's set
echo $ANTHROPIC_API_KEY

# Set it in current session
export ANTHROPIC_API_KEY="sk-ant-..."

# Or create a .env file and use python-dotenv
```

### "Database is locked"

SQLite doesn't handle concurrent writes well:

```python
# In database.py, increase timeout
engine = create_engine(
    DATABASE_URL,
    connect_args={
        "check_same_thread": False,
        "timeout": 30  # Wait up to 30 seconds
    }
)
```

For production with multiple users, switch to PostgreSQL.

### "CORS error" in browser

The frontend can't reach the backend:

```python
# In main.py, check CORS settings
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Or your specific domain
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

## Philosophy & Future Directions

This app demonstrates a key idea: **AI as coordination infrastructure**.

Traditional coordination requires either:
- **Markets** (money as universal translator)
- **Bureaucracy** (forms, rules, administrators)
- **Social capital** (knowing the right people)

AI matching offers a fourth path:
- **Semantic understanding** - AI knows "Python tutoring" matches "learn to code"
- **Transparency** - AI explains its reasoning
- **Accessibility** - No money, no gatekeepers

### Where This Could Go

**Federated pods**: Multiple communities run their own instances, occasionally share opportunities across the network.

**Skill chains**: A needs B, B needs C, C needs A - AI finds three-way matches.

**Resource pooling**: Track physical goods (tools, equipment) not just skills.

**Collective intelligence**: Aggregate what communities need most, identify gaps.

---

## Questions?

This tutorial covers the core concepts. For specific questions:

1. Check the code comments - they're extensive
2. Use `/docs` endpoint for API exploration
3. Experiment! The code is designed to be modified

Happy building! 🤝
