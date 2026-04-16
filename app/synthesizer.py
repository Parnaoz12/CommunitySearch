import os
from typing import List, Dict, Any, Optional
import httpx


class Synthesizer:
    """
    Synthesizes search results into a coherent AI-generated answer.
    Uses OpenAI or Anthropic API if available, otherwise returns a simple summary.
    """

    def __init__(
        self,
        openai_key: Optional[str] = None,
        anthropic_key: Optional[str] = None,
    ):
        self.openai_key = openai_key or os.getenv("OPENAI_API_KEY")
        self.anthropic_key = anthropic_key or os.getenv("ANTHROPIC_API_KEY")

    async def synthesize(
        self,
        query: str,
        results: List[Dict[str, Any]]
    ) -> str:
        """
        Synthesize search results into a helpful answer.

        Args:
            query: Original search query
            results: List of search results from various sources

        Returns:
            AI-generated summary answer
        """
        # Prefer Anthropic if available, then OpenAI, then fallback
        if self.anthropic_key:
            return await self._synthesize_anthropic(query, results)
        elif self.openai_key:
            return await self._synthesize_openai(query, results)
        else:
            return self._synthesize_simple(query, results)

    async def _synthesize_anthropic(
        self,
        query: str,
        results: List[Dict[str, Any]]
    ) -> str:
        """Use Anthropic's Claude API for synthesis."""
        prompt = self._build_prompt(query, results)

        headers = {
            "x-api-key": self.anthropic_key,
            "Content-Type": "application/json",
        }

        payload = {
            "model": "claude-3-haiku-20240307",
            "max_tokens": 1024,
            "messages": [
                {"role": "user", "content": prompt}
            ]
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers=headers,
                    json=payload
                )

                if response.status_code == 200:
                    data = response.json()
                    return data["content"][0]["text"]
                else:
                    print(f"Anthropic API error: {response.status_code}")
                    return self._synthesize_simple(query, results)

        except Exception as e:
            print(f"Anthropic synthesis error: {e}")
            return self._synthesize_simple(query, results)

    async def _synthesize_openai(
        self,
        query: str,
        results: List[Dict[str, Any]]
    ) -> str:
        """Use OpenAI API for synthesis."""
        prompt = self._build_prompt(query, results)

        headers = {
            "Authorization": f"Bearer {self.openai_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": "gpt-3.5-turbo",
            "max_tokens": 1024,
            "messages": [
                {"role": "system", "content": "You are a helpful assistant that synthesizes information from community discussions into clear, actionable answers."},
                {"role": "user", "content": prompt}
            ]
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers=headers,
                    json=payload
                )

                if response.status_code == 200:
                    data = response.json()
                    return data["choices"][0]["message"]["content"]
                else:
                    print(f"OpenAI API error: {response.status_code}")
                    return self._synthesize_simple(query, results)

        except Exception as e:
            print(f"OpenAI synthesis error: {e}")
            return self._synthesize_simple(query, results)

    def _synthesize_simple(
        self,
        query: str,
        results: List[Dict[str, Any]]
    ) -> str:
        """
        Simple synthesis without AI - just format the top results.
        """
        if not results:
            return "No results found for your query."

        # Group by source
        by_source = {}
        for r in results[:10]:  # Top 10 results
            source = r["source"]
            if source not in by_source:
                by_source[source] = []
            by_source[source].append(r)

        response = f"Here's what I found for **\"{query}\"**:\n\n"

        for source, items in by_source.items():
            response += f"## From {source.title()}\n\n"
            for i, item in enumerate(items[:3], 1):
                response += f"{i}. **{item['title']}**\n"
                response += f"   - Score: {item.get('score', 'N/A')} | "
                response += f"Author: {item.get('author', 'Unknown')}\n"
                response += f"   - {item['url']}\n\n"

        response += "---\n*Tip: Set up an API key (OpenAI or Anthropic) for AI-synthesized answers.*"

        return response

    def _build_prompt(
        self,
        query: str,
        results: List[Dict[str, Any]]
    ) -> str:
        """Build the prompt for AI synthesis."""
        formatted_results = "\n\n".join([
            f"Source: {r['source'].title()}\n"
            f"Title: {r['title']}\n"
            f"URL: {r['url']}\n"
            f"Score: {r.get('score', 'N/A')}\n"
            f"Author: {r.get('author', 'Unknown')}\n"
            f"Content: {r['content'][:500]}"
            for r in results[:15]  # Top 15 results for context
        ])

        return f"""Based on the following community discussions, provide a helpful, comprehensive answer to this question: "{query}"

Synthesize the key insights, common solutions, and any disagreements or alternative approaches mentioned.

---
Community Results:

{formatted_results}

---

Please provide a well-structured answer that:
1. Directly addresses the question
2. Summarizes the most upvoted/helpful solutions
3. Mentions any important caveats or alternative approaches
4. Includes relevant links to the source discussions"""
