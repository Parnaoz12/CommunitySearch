# CommunitySearch

A community-driven search engine that aggregates real user experiences from Reddit, Stack Overflow, GitHub, and Hacker News — then uses AI to synthesize helpful answers.

## Why?

Traditional search engines return SEO-optimized content. CommunitySearch finds **actual people's experiences** and **working solutions**.

## Features

- Search across Reddit, Stack Overflow, GitHub Discussions, and Hacker News
- AI-synthesized answers from real user experiences
- Source citations for verification
- No tracking, no ads

## Quick Start

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Visit `http://localhost:8000`

## API Endpoints

- `POST /api/search` - Search across all communities
- `GET /api/sources` - List available sources
- `GET /health` - Health check

## Project Structure

```
CommunitySearch/
├── app/
│   ├── main.py          # FastAPI application
│   ├── search.py        # Search orchestration
│   ├── sources/         # Source-specific fetchers
│   │   ├── reddit.py
│   │   ├── stackoverflow.py
│   │   ├── github.py
│   │   └── hackernews.py
│   └── synthesizer.py   # AI answer synthesis
├── requirements.txt
├── .env.example
└── README.md
```

## License

MIT
