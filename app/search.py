import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

from .sources.reddit import RedditSearch
from .sources.stackoverflow import StackOverflowSearch
from .sources.github import GitHubSearch
from .sources.hackernews import HackerNewsSearch


class CommunitySearch:
    """
    Orchestrates searches across multiple community sources.
    Features:
    - Parallel search across all sources
    - Query expansion for better matching
    - Smart ranking combining score, recency, and quality signals
    """

    def __init__(
        self,
        github_token: Optional[str] = None,
        stack_exchange_key: Optional[str] = None,
    ):
        self.sources = {
            "reddit": RedditSearch(),
            "stackoverflow": StackOverflowSearch(api_key=stack_exchange_key),
            "github": GitHubSearch(token=github_token),
            "hackernews": HackerNewsSearch(),
        }

    async def search(
        self,
        query: str,
        sources: Optional[List[str]] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search across all specified community sources in parallel.

        Args:
            query: Search query string
            sources: List of source IDs to search (default: all)
            limit: Max results per source

        Returns:
            Combined list of results from all sources, sorted by relevance
        """
        if sources is None:
            sources = list(self.sources.keys())

        # Filter to only valid sources
        valid_sources = [s for s in sources if s in self.sources]

        if not valid_sources:
            return []

        # Expand query for better matching
        expanded_queries = self._expand_query(query)

        # Run searches in parallel for all queries
        all_results = []
        for expanded_query in expanded_queries:
            tasks = [
                self._search_source(source_id, expanded_query, limit)
                for source_id in valid_sources
            ]

            results_lists = await asyncio.gather(*tasks, return_exceptions=True)

            # Flatten results and handle any exceptions
            for result in results_lists:
                if isinstance(result, Exception):
                    print(f"Search error: {result}")
                elif isinstance(result, list):
                    all_results.extend(result)

        # Deduplicate and rank results
        return self._deduplicate_and_rank(all_results, limit * len(valid_sources))

    async def _search_source(
        self,
        source_id: str,
        query: str,
        limit: int
    ) -> List[Dict[str, Any]]:
        """Search a single source."""
        source = self.sources[source_id]
        return await source.search(query=query, limit=limit)

    def _expand_query(self, query: str) -> List[str]:
        """
        Expand query with synonyms and related terms for better matching.
        Returns original query + expanded variants.
        """
        queries = [query]  # Always include original

        # Common tech synonyms
        expansions = {
            "js": ["javascript"],
            "py": ["python"],
            "how to": ["how do i", "how do you", "ways to", "best way to"],
            "best": ["top", "recommended"],
            "vs": ["versus", "compared to", "or"],
            "tutorial": ["guide", "learn", "introduction"],
            "error": ["bug", "issue", "problem", "fix"],
            "install": ["setup", "configure", "get started"],
            "example": ["sample", "demo", "code"],
            "async": ["asynchronous", "async/await"],
            "api": ["rest api", "endpoint"],
        }

        query_lower = query.lower()
        expanded = query

        for short_form, alternatives in expansions.items():
            if short_form in query_lower:
                # Add alternative queries
                for alt in alternatives[:2]:  # Max 2 alternatives
                    alt_query = query_lower.replace(short_form, alt)
                    if alt_query != query_lower:
                        queries.append(alt_query)

        return list(set(queries))  # Remove duplicates

    def _deduplicate_and_rank(
        self,
        results: List[Dict[str, Any]],
        max_results: int
    ) -> List[Dict[str, Any]]:
        """
        Deduplicate results by URL and rank by relevance.
        """
        # Deduplicate by URL
        seen_urls = set()
        unique_results = []
        for r in results:
            url = r.get("url", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                unique_results.append(r)

        # Rank results
        ranked = self._rank_results(unique_results)
        return ranked[:max_results]

    def _rank_results(
        self,
        results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Rank results by relevance score.

        Uses a combination of:
        - Upvotes/score (normalized per source)
        - Source priority (SO and Reddit typically have detailed answers)
        - Recency bonus (newer content often more relevant for tech)
        - Quality signals (answered, comments, etc.)
        """
        # Source priority weights
        source_weights = {
            "stackoverflow": 1.3,  # Highest - usually has accepted answers
            "hackernews": 1.2,     # High quality technical discussions
            "reddit": 1.0,         # Good for real user experiences
            "github": 0.95,        # Good for code examples and issues
        }

        # Calculate recency bonus (within last year = full bonus)
        one_year_ago = datetime.utcnow() - timedelta(days=365)

        def score_key(result):
            base_score = result.get("score", 0) or 0
            source_weight = source_weights.get(result["source"], 1.0)

            # Normalize score per source type
            if result["source"] == "github" and result.get("type") == "repository":
                # GitHub repos have star counts in thousands
                base_score = min(base_score / 1000, 100)
            elif result["source"] == "stackoverflow":
                # SO scores tend to be lower, normalize
                base_score = base_score * 1.5

            # Quality bonuses
            quality_bonus = 0

            # Bonus for answered questions (SO)
            if result.get("is_answered"):
                quality_bonus += 5

            # Bonus for accepted answer specifically
            if result.get("accepted_answer_id"):
                quality_bonus += 3

            # Bonus for having comments (indicates discussion/engagement)
            comments = result.get("num_comments", 0) or 0
            if comments > 0:
                quality_bonus += min(comments / 5, 8)  # Cap at 8

            # Bonus for upvote ratio (Reddit)
            upvote_ratio = result.get("upvote_ratio", 0.5)
            if upvote_ratio > 0.8:
                quality_bonus += 2

            # Recency bonus
            created = result.get("created")
            if created:
                try:
                    # Parse ISO format timestamp
                    created_dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
                    days_old = (datetime.utcnow() - created_dt.replace(tzinfo=None)).days
                    if days_old < 30:
                        quality_bonus += 3  # Very recent
                    elif days_old < 180:
                        quality_bonus += 2  # Recent
                    elif days_old < 365:
                        quality_bonus += 1  # Within a year
                except (ValueError, TypeError):
                    pass  # Ignore parsing errors

            return (base_score * source_weight) + quality_bonus

        return sorted(results, key=score_key, reverse=True)
