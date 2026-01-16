# Favor Trader 🤝

**A community coordination app for exchanging skills and resources without money.**

Built with Python + Claude AI to demonstrate how AI can help communities self-organize. Post what you can offer, what you need, and let AI find compatible matches.

---

## Quick Start

### Prerequisites
- Python 3.10+
- Anthropic API key (get one at [console.anthropic.com](https://console.anthropic.com))

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Set Your API Key

```bash
# Linux/Mac
export ANTHROPIC_API_KEY="your-key-here"

# Windows
set ANTHROPIC_API_KEY=your-key-here
```

### 3. Run the Server

```bash
cd backend
uvicorn main:app --reload
```

### 4. Open the App

- **Web App:** http://localhost:8000/app
- **API Docs:** http://localhost:8000/docs (interactive!)

---

## How It Works

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Person A  │     │   Claude    │     │   Person B  │
│ "I can teach│────▶│  analyzes   │◀────│ "I need help│
│   Python"   │     │  & matches  │     │   coding"   │
└─────────────┘     └─────────────┘     └─────────────┘
                           │
                           ▼
                    ┌─────────────┐
                    │   Match!    │
                    │ 85% score   │
                    │ + reasoning │
                    └─────────────┘
```

1. **Post a favor** - Either an offer (what you can do) or request (what you need)
2. **AI matching** - Claude reads all active favors and finds compatible pairs
3. **Review matches** - See why Claude thinks you'd be a good match
4. **Confirm** - Both parties accept, then coordinate your exchange

---

## Project Structure

```
favor-trader/
├── backend/
│   ├── main.py           # FastAPI server & routes
│   ├── models.py         # Database models (User, Favor, Match)
│   ├── database.py       # SQLite setup & helpers
│   ├── ai_coordinator.py # Claude API integration
│   └── requirements.txt  # Python dependencies
├── frontend/
│   ├── index.html        # Main app shell
│   ├── styles.css        # Styling
│   ├── app.js            # Frontend logic
│   ├── manifest.json     # PWA config
│   └── sw.js             # Service worker (offline)
└── docs/
    └── TUTORIAL.md       # Deep-dive documentation
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/users` | List all users |
| `POST` | `/users` | Create a user |
| `GET` | `/favors` | List favors (filter: `?favor_type=offer`) |
| `POST` | `/favors` | Create a favor (triggers AI matching) |
| `GET` | `/matches` | List matches (filter: `?user_id=1`) |
| `POST` | `/matches/{id}/accept` | Accept a match |

Visit `/docs` while running for interactive API documentation.

---

## Customization Ideas

**For your community:**
- Add location fields for in-person favors
- Create custom categories for local skills
- Add a reputation/trust system
- Integrate with messaging (Slack, Discord, etc.)

**For the AI:**
- Tune the matching prompt for your context
- Add time availability matching
- Factor in past successful exchanges
- Generate introduction messages

---

## Learn More

See `docs/TUTORIAL.md` for:
- Line-by-line code explanations
- How to modify the AI matching
- Deployment instructions
- Extending the app

---

## Philosophy

This app demonstrates that **AI can be a coordination tool** for communities, not just individuals. By helping match complementary skills and needs, we reduce friction in mutual aid networks.

The goal isn't to replace human connection - it's to help connections form that wouldn't have happened otherwise.

---

## License

MIT - Use freely, modify freely, share freely.

Built with 💚 for community coordination.
