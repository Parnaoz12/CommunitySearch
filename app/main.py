from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
import os

from .search import CommunitySearch
from .synthesizer import Synthesizer

app = FastAPI(
    title="CommunitySearch",
    description="Search engine for real user experiences from Reddit, Stack Overflow, GitHub, and Hacker News",
    version="0.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
static_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
app.mount("/static", StaticFiles(directory=static_path), name="static")

@app.get("/")
async def root():
    from fastapi.responses import FileResponse
    return FileResponse(os.path.join(static_path, "index.html"))

search_engine = CommunitySearch()
synthesizer = Synthesizer()


class SearchRequest(BaseModel):
    query: str
    sources: Optional[List[str]] = None  # ["reddit", "stackoverflow", "github", "hackernews"]
    limit: Optional[int] = 10  # Results per source
    synthesize: Optional[bool] = True  # Generate AI answer


class SearchResult(BaseModel):
    source: str
    title: str
    url: str
    content: str
    score: Optional[int] = None
    author: Optional[str] = None
    created: Optional[str] = None


class SearchResponse(BaseModel):
    query: str
    results: List[SearchResult]
    synthesized_answer: Optional[str] = None
    sources_used: List[str]
    timestamp: str


@app.get("/health")
async def health():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


@app.get("/api/sources")
async def get_sources():
    return {
        "sources": [
            {"id": "reddit", "name": "Reddit", "enabled": True},
            {"id": "stackoverflow", "name": "Stack Overflow", "enabled": True},
            {"id": "github", "name": "GitHub Discussions", "enabled": True},
            {"id": "hackernews", "name": "Hacker News", "enabled": True},
        ]
    }


@app.post("/api/search", response_model=SearchResponse)
async def search(request: SearchRequest):
    try:
        # Determine which sources to search
        if request.sources:
            sources = request.sources
        else:
            sources = ["reddit", "stackoverflow", "github", "hackernews"]

        # Search across all selected sources
        raw_results = await search_engine.search(
            query=request.query,
            sources=sources,
            limit=request.limit
        )

        # Format results
        results = [
            SearchResult(
                source=r["source"],
                title=r["title"],
                url=r["url"],
                content=r["content"][:500],  # Truncate long content
                score=r.get("score"),
                author=r.get("author"),
                created=r.get("created")
            )
            for r in raw_results
        ]

        # Optionally synthesize an AI answer
        synthesized_answer = None
        if request.synthesize and results:
            synthesized_answer = await synthesizer.synthesize(
                query=request.query,
                results=results
            )

        return SearchResponse(
            query=request.query,
            results=results,
            synthesized_answer=synthesized_answer,
            sources_used=sources,
            timestamp=datetime.utcnow().isoformat()
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
