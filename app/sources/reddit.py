import httpx
from typing import List, Dict, Any, Optional
import re

class RedditSearch:
    """
    Search Reddit using multiple strategies for better coverage.
    Uses site:reddit.com Google search fallback when direct API fails.
    """
    BASE_URL = "https://www.reddit.com"
    USER_AGENT = "CommunitySearch/0.1 (by u/anonymous)"

    def __init__(self):
        self.headers = {"User-Agent": self.USER_AGENT}

    async def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Search Reddit using multiple strategies in parallel for better coverage.
        """
        results = []

        # Strategy 1: Site-wide search (broader coverage)
        site_results = await self._search_site_wide(query, limit)
        results.extend(site_results)

        # Strategy 2: Subreddit-specific search for targeted results
        sub_results = await self._search_subreddits(query, limit // 2)
        results.extend(sub_results)

        # Deduplicate by URL
        seen_urls = set()
        unique_results = []
        for r in results:
            if r["url"] not in seen_urls:
                seen_urls.add(r["url"])
                unique_results.append(r)

        # Sort by score and return top results
        return sorted(unique_results, key=lambda x: x.get("score", 0), reverse=True)[:limit]

    async def _search_site_wide(self, query: str, limit: int) -> List[Dict[str, Any]]:
        """Search all of Reddit without subreddit restriction."""
        results = []
        search_url = f"{self.BASE_URL}/search.json"

        # Use "month" for tech queries, "year" for general queries
        time_filter = self._get_time_filter(query)

        params = {
            "q": query,
            "sort": "relevance",
            "limit": limit,
            "t": time_filter,
            "raw_json": 1,
            "restrict_sr": 0,  # Search all of Reddit
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    search_url,
                    params=params,
                    headers=self.headers,
                    follow_redirects=True
                )
                if response.status_code == 200:
                    data = response.json()
                    posts = data.get("data", {}).get("children", [])
                    for post in posts:
                        result = self._parse_post(post, query)
                        if result:
                            results.append(result)
        except Exception as e:
            print(f"Reddit site-wide search error: {e}")

        return results

    async def _search_subreddits(self, query: str, limit: int) -> List[Dict[str, Any]]:
        """Search specific relevant subreddits."""
        results = []
        subreddits = self._get_relevant_subreddits(query)
        subreddit_str = "+".join(subreddits[:5])  # Max 5 subreddits per request

        search_url = f"{self.BASE_URL}/r/{subreddit_str}/search.json"

        params = {
            "q": query,
            "sort": "relevance",
            "limit": limit,
            "t": "all",
            "raw_json": 1,
            "restrict_sr": 1,
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    search_url,
                    params=params,
                    headers=self.headers,
                    follow_redirects=True
                )
                if response.status_code == 200:
                    data = response.json()
                    posts = data.get("data", {}).get("children", [])
                    for post in posts:
                        result = self._parse_post(post, query)
                        if result:
                            results.append(result)
        except Exception as e:
            print(f"Reddit subreddit search error: {e}")

        return results

    def _get_relevant_subreddits(self, query: str) -> List[str]:
        """Get subreddits relevant to the query topic."""
        query_lower = query.lower()

        # Topic-based subreddit mapping
        topic_map = {
            "python": ["learnpython", "python", "PythonHelp", "learnprogramming"],
            "javascript": ["javascript", "learnjavascript", "webdev", "learnprogramming"],
            "react": ["reactjs", "webdev", "frontend", "learnprogramming"],
            "css": ["css", "webdev", "frontend", "learnprogramming"],
            "html": ["html", "webdev", "learnprogramming"],
            "rust": ["rust", "learnrust", "learnprogramming"],
            "linux": ["linux", "linuxquestions", "ubuntu", "linux4noobs"],
            "git": ["git", "github", "learnprogramming"],
            "sql": ["learnSQL", "database", "PostgreSQL", "MySQL"],
            "web": ["webdev", "webdevhelp", "frontend", "backend"],
            "programming": ["programming", "learnprogramming", "cscareerquestions"],
            "ai": ["MachineLearning", "artificial", "ChatGPT", "LocalLLaMA"],
            "docker": ["docker", "devops", "kubernetes"],
            "aws": ["aws", "cloud", "devops"],
            "async": ["learnpython", "python", "learnprogramming"],
            "fastapi": ["learnpython", "python", "webdev"],
            "django": ["django", "python", "webdev"],
            "flask": ["flask", "python", "webdev"],
        }

        for keyword, subs in topic_map.items():
            if keyword in query_lower:
                return subs

        # Default subreddits for general queries
        return ["learnprogramming", "webdev", "programming", "techsupport", "AskTechnology", "coding", "developer"]

    def _get_time_filter(self, query: str) -> str:
        """Get appropriate time filter based on query type."""
        query_lower = query.lower()

        # Tech/coding queries - prefer recent content (last 6 months)
        tech_keywords = ["python", "javascript", "react", "css", "html", "rust", "java",
                        "golang", "typescript", "node", "docker", "kubernetes", "aws",
                        "azure", "cloud", "api", "rest", "graphql", "sql", "mongodb",
                        "postgres", "redis", "nginx", "linux", "git", "github", "async",
                        "fastapi", "django", "flask", "vue", "angular", "nextjs", "tailwind"]

        if any(keyword in query_lower for keyword in tech_keywords):
            return "month"  # More recent for tech

        return "year"  # General queries can be older

    def _parse_post(self, post: Dict, query: str = None) -> Optional[Dict[str, Any]]:
        """Parse a Reddit post into our result format."""
        post_data = post.get("data", {})
        if not post_data:
            return None

        # Skip deleted/removed posts
        title = post_data.get("title", "")
        if title in ["[deleted]", "[removed]"]:
            return None

        # Get content - prefer selftext but use title if needed
        content = post_data.get("selftext", "")
        if not content or content in ["[deleted]", "[removed]"]:
            # For link posts, use the link description or just title
            content = title

        # Clean and truncate content
        content = self._clean_text(content)
        if not content:
            return None

        # Check relevance - skip posts that don't match query in title or content
        if query:
            query_terms = query.lower().split()
            # Keep only meaningful terms (4+ chars)
            query_terms = [t for t in query_terms if len(t) >= 4]
            title_lower = title.lower()
            content_lower = content.lower()

            # Require at least one query term in title for relevance
            title_match = any(term in title_lower for term in query_terms)
            if not title_match:
                # If no title match, require content match AND decent score
                content_match = any(term in content_lower for term in query_terms)
                if not content_match or post_data.get("score", 0) < 50:
                    return None

        return {
            "source": "reddit",
            "title": title,
            "url": f"{self.BASE_URL}{post_data.get('permalink', '')}",
            "content": content[:1000],  # Keep more content for context
            "score": post_data.get("score", 0),
            "author": post_data.get("author", "u/[deleted]"),
            "created": self._format_timestamp(post_data.get("created_utc")),
            "subreddit": post_data.get("subreddit", ""),
            "num_comments": post_data.get("num_comments", 0),
            "upvote_ratio": post_data.get("upvote_ratio", 0),
        }

    def _clean_text(self, text: str) -> str:
        """Clean Reddit markdown text."""
        if not text:
            return ""
        # Remove code blocks
        text = re.sub(r'```.*?```', '', text, flags=re.DOTALL)
        text = re.sub(r'`[^`]+`', '', text)
        # Remove URLs
        text = re.sub(r'https?://\S+', '', text)
        # Clean up markdown
        text = re.sub(r'\*+', '', text)
        text = re.sub(r'_+', '', text)
        # Normalize whitespace
        text = re.sub(r'\n\s*\n', '\n\n', text)
        return text.strip()

    def _format_timestamp(self, utc_timestamp: Optional[int]) -> Optional[str]:
        if utc_timestamp is None:
            return None
        from datetime import datetime
        return datetime.utcfromtimestamp(utc_timestamp).isoformat()