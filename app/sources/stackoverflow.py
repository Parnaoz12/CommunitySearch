import httpx
from typing import List, Dict, Any, Optional
from datetime import datetime
import re


class StackOverflowSearch:
    """
    Search Stack Overflow using the Stack Exchange API.
    Fetches questions with accepted answers for higher quality results.
    No API key required for basic usage (lower rate limits).
    """

    BASE_URL = "https://api.stackexchange.com/2.3"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self.base_params = {
            "site": "stackoverflow",
            "pagesize": 10,
            "order": "desc",
        }
        if api_key:
            self.base_params["key"] = api_key

    async def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Search Stack Overflow with multiple strategies for better results.
        """
        results = []

        # Strategy 1: Search for questions with accepted answers (higher quality)
        answered_results = await self._search_with_filter(query, limit // 2, filter_accepted=True)
        results.extend(answered_results)

        # Strategy 2: General search for broader coverage
        general_results = await self._search_with_filter(query, limit // 2, filter_accepted=False)
        results.extend(general_results)

        # Deduplicate by URL
        seen_urls = set()
        unique_results = []
        for r in results:
            if r["url"] not in seen_urls:
                seen_urls.add(r["url"])
                unique_results.append(r)

        # Sort by score and return
        return sorted(unique_results, key=lambda x: x.get("score", 0), reverse=True)[:limit]

    async def _search_with_filter(
        self,
        query: str,
        limit: int,
        filter_accepted: bool = False
    ) -> List[Dict[str, Any]]:
        """Search with optional accepted answer filter."""
        results = []

        params = {
            **self.base_params,
            "q": query,
            "pagesize": limit,
            "sort": "relevance",
        }

        if filter_accepted:
            params["filter"] = "withaccepted"  # Include accepted answers

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # First, search for questions
                response = await client.get(
                    f"{self.BASE_URL}/search/advanced",
                    params=params
                )

                if response.status_code == 200:
                    data = response.json()
                    items = data.get("items", [])

                    for item in items:
                        # Skip low-quality questions
                        if item.get("score", 0) < 0:
                            continue

                        result = await self._fetch_question_with_answer(item, query)
                        if result:
                            results.append(result)

        except httpx.HTTPError as e:
            print(f"Stack Overflow search error: {e}")
        except Exception as e:
            print(f"Stack Overflow search unexpected error: {e}")

        return results

    async def _fetch_question_with_answer(
        self,
        question: Dict,
        query: str
    ) -> Optional[Dict[str, Any]]:
        """Fetch question details including top answer."""
        question_id = question.get("question_id")
        if not question_id:
            return None

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # Fetch answers for this question
                answers_response = await client.get(
                    f"{self.BASE_URL}/questions/{question_id}/answers",
                    params={
                        **self.base_params,
                        "sort": "votes",
                        "filter": "withbody"
                    }
                )

                answer_content = ""
                is_answered = False
                answer_count = 0

                if answers_response.status_code == 200:
                    answers_data = answers_response.json()
                    answers = answers_data.get("items", [])
                    answer_count = len(answers)

                    if answers:
                        is_answered = True
                        # Use the top-voted answer
                        top_answer = answers[0]
                        answer_content = self._clean_markdown(top_answer.get("body", ""))

                # Build result
                return {
                    "source": "stackoverflow",
                    "title": question.get("title", ""),
                    "url": question.get("link", ""),
                    "content": answer_content or self._clean_markdown(question.get("body", ""))[:500],
                    "score": question.get("score", 0),
                    "author": question.get("owner", {}).get("display_name", "Anonymous"),
                    "created": self._format_timestamp(question.get("creation_date")),
                    "tags": question.get("tags", []),
                    "is_answered": is_answered,
                    "answer_count": answer_count,
                    "view_count": question.get("view_count", 0),
                    "accepted_answer_id": question.get("accepted_answer_id"),
                }

        except Exception as e:
            print(f"Error fetching SO answer: {e}")
            # Return basic result without answer
            return {
                "source": "stackoverflow",
                "title": question.get("title", ""),
                "url": question.get("link", ""),
                "content": self._clean_markdown(question.get("body", ""))[:500],
                "score": question.get("score", 0),
                "author": question.get("owner", {}).get("display_name", "Anonymous"),
                "created": self._format_timestamp(question.get("creation_date")),
                "tags": question.get("tags", []),
                "is_answered": question.get("is_answered", False),
                "answer_count": question.get("answer_count", 0),
                "view_count": question.get("view_count", 0),
            }

    def _clean_markdown(self, text: str) -> str:
        """Clean Stack Overflow markdown to plain text."""
        if not text:
            return ""

        # Remove code blocks (keep the code itself for context)
        def replace_code_block(match):
            code = match.group(1)
            return f"\nCode: {code[:200]}...\n" if len(code) > 200 else f"\nCode: {code}\n"

        text = re.sub(r'```\w*\n(.*?)```', replace_code_block, text, flags=re.DOTALL)
        text = re.sub(r'`([^`]+)`', r'\1', text)

        # Remove HTML tags
        text = re.sub(r'<[^>]+>', '', text)

        # Remove images
        text = re.sub(r'!\[.*?\]\(.*?\)', '', text)

        # Clean up markdown links (keep link text)
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)

        # Remove other markdown
        text = re.sub(r'\*+', '', text)
        text = re.sub(r'_+', '', text)
        text = re.sub(r'^#+\s*', '', text, flags=re.MULTILINE)

        # Normalize whitespace
        text = re.sub(r'\n\s*\n', '\n\n', text)
        text = re.sub(r' +', ' ', text)

        return text.strip()

    def _format_timestamp(self, utc_timestamp: Optional[int]) -> Optional[str]:
        """Convert Unix timestamp to ISO format."""
        if utc_timestamp is None:
            return None
        return datetime.utcfromtimestamp(utc_timestamp).isoformat()
