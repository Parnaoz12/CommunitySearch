# CommunitySearch - Quick Start Guide

## What is this?
A community-driven search engine that searches Reddit, Stack Overflow, GitHub, and Hacker News for real user experiences.

## To Restart the Server
```bash
cd C:\Users\surfaceLaptop2\CommunitySearch
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Access Points
- **Web UI:** http://localhost:8000
- **API Docs:** http://localhost:8000/docs

## Test the API
```bash
curl -X POST http://localhost:8000/api/search \
  -H "Content-Type: application/json" \
  -d '{"query": "python async best practices", "limit": 5}'
```

## Project Structure
```
CommunitySearch/
├── app/
│   ├── main.py          # Main FastAPI app
│   ├── search.py        # Search orchestration
│   ├── synthesizer.py   # AI synthesis (OpenAI/Anthropic)
│   └── sources/         # Reddit, SO, GitHub, HN
├── static/
│   └── index.html       # Web UI
├── requirements.txt
└── .env                 # Optional API keys
```

## Optional: Enable AI Summaries
Edit `.env` and add:
```
ANTHROPIC_API_KEY=sk-...
# or
OPENAI_API_KEY=sk-...
```

## Built with
- FastAPI (Python async web framework)
- httpx (async HTTP client)
- Public APIs: Reddit JSON, Stack Exchange, GitHub, Hacker News
