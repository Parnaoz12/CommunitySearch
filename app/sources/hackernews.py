import httpx
from typing import List, Dict, Any, Optional
from datetime import datetime
import re


class HackerNewsSearch:
    """
    Search Hacker News using the Algolia API.
    Searches both stories and comments for comprehensive coverage.
    No authentication required - completely free API.

    API Docs: https://hn.algolia.com/api
    """

    BASE_URL = "https://hn.algolia.com/api/v1"

    async def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Search Hacker News with multiple strategies for better results.
        """
        results = []

        # Strategy 1: Search stories (higher level discussions)
        story_results = await self._search_type(query, "story", limit // 2)
        results.extend(story_results)

        # Strategy 2: Search comments (detailed technical discussions)
        comment_results = await self._search_type(query, "comment", limit // 2)
        results.extend(comment_results)

        # Deduplicate by URL
        seen_urls = set()
        unique_results = []
        for r in results:
            if r["url"] not in seen_urls:
                seen_urls.add(r["url"])
                unique_results.append(r)

        # Sort by score (comments with high points are usually insightful)
        return sorted(unique_results, key=lambda x: x.get("score", 0), reverse=True)[:limit]

    async def _search_type(
        self,
        query: str,
        search_type: str,
        limit: int
    ) -> List[Dict[str, Any]]:
        """Search HN by type (story or comment)."""
        results = []

        params = {
            "query": query,
            "hitsPerPage": limit,
            "tags": search_type,
            "numericFilters": f"points>=0",  # Only show content with non-negative points
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{self.BASE_URL}/search",
                    params=params
                )

                if response.status_code == 200:
                    data = response.json()
                    hits = data.get("hits", [])

                    for hit in hits:
                        result = self._parse_hit(hit, search_type)
                        if result:
                            results.append(result)

        except httpx.HTTPError as e:
            print(f"Hacker News {search_type} search error: {e}")
        except Exception as e:
            print(f"Hacker News {search_type} unexpected error: {e}")

        return results

    def _parse_hit(self, hit: Dict, search_type: str) -> Optional[Dict[str, Any]]:
        """Parse a HN hit into our result format."""
        object_id = hit.get("objectID", "")
        url = f"https://news.ycombinator.com/item?id={object_id}"

        # Get content
        if search_type == "story":
            title = hit.get("title", "")
            content = hit.get("story_text", "") or hit.get("url", "") or title
            score = hit.get("points", 0)
        else:  # comment
            parent_title = hit.get("story_title", "Unknown discussion")
            title = f"💬 Comment on: {parent_title[:80]}"
            content = hit.get("text", "")
            score = hit.get("points", 0)

        # Clean content
        content = self._strip_html(content)
        if not content:
            return None

        return {
            "source": "hackernews",
            "title": title[:200],
            "url": url,
            "content": content[:1000],  # Keep more content for context
            "score": score,
            "author": hit.get("author", "Anonymous"),
            "created": hit.get("created_at"),
            "num_comments": hit.get("num_comments", 0) if search_type == "story" else 0,
            "type": search_type,
            "parent_id": hit.get("parent_id"),
        }

    def _strip_html(self, html: str) -> str:
        """Strip HTML from HN comments and clean the text."""
        if not html:
            return ""

        # Remove HTML tags
        text = re.sub(r'<[^>]+>', '', html)

        # Decode HTML entities
        text = text.replace('&amp;', '&')
        text = text.replace('&lt;', '<')
        text = text.replace('&gt;', '>')
        text = text.replace('&quot;', '"')
        text = text.replace('&#x27;', "'")
        text = text.replace('&nbsp;', ' ')

        # Normalize whitespace
        text = re.sub(r'\n\s*\n', '\n\n', text)
        text = re.sub(r' +', ' ', text)

        return text.strip()
