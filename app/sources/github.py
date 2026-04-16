import httpx
from typing import List, Dict, Any, Optional
from datetime import datetime


class GitHubSearch:
    """
    Search GitHub issues, discussions, and code repositories.
    Uses multiple search strategies for better coverage.
    No token required for basic usage (60 requests/hour rate limit).
    """

    BASE_URL = "https://api.github.com"

    def __init__(self, token: Optional[str] = None):
        self.token = token
        self.headers = {
            "Accept": "application/vnd.github.v3+json",
        }
        if token:
            self.headers["Authorization"] = f"token {token}"

    async def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Search GitHub with multiple strategies for comprehensive results.
        """
        results = []

        # Strategy 1: Search issues (bugs, questions, discussions)
        issues_results = await self._search_issues(query, limit // 2)
        results.extend(issues_results)

        # Strategy 2: Search repositories (for project recommendations)
        repo_results = await self._search_repositories(query, limit // 4)
        results.extend(repo_results)

        # Strategy 3: Search code (for code snippets and examples)
        code_results = await self._search_code(query, limit // 4)
        results.extend(code_results)

        # Deduplicate by URL
        seen_urls = set()
        unique_results = []
        for r in results:
            if r["url"] not in seen_urls:
                seen_urls.add(r["url"])
                unique_results.append(r)

        # Sort by score and return
        return sorted(unique_results, key=lambda x: x.get("score", 0), reverse=True)[:limit]

    async def _search_issues(self, query: str, limit: int) -> List[Dict[str, Any]]:
        """Search GitHub issues and discussions."""
        results = []

        # Build query with multiple search terms for better matching
        search_query = self._build_issue_query(query)

        params = {
            "q": search_query,
            "per_page": min(limit, 30),  # GitHub max is 100
            "sort": "relevance",
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{self.BASE_URL}/search/issues",
                    params=params,
                    headers=self.headers
                )

                if response.status_code == 200:
                    data = response.json()
                    items = data.get("items", [])

                    for item in items:
                        # Skip pull requests (they're mixed in with issues)
                        if "pull_request" in item:
                            continue

                        results.append({
                            "source": "github",
                            "title": item.get("title", ""),
                            "url": item.get("html_url", ""),
                            "content": self._extract_issue_content(item),
                            "score": item.get("reactions", {}).get("+1", 0) +
                                    item.get("reactions", {}).get("heart", 0) +
                                    (item.get("reactions", {}).get("hooray", 0) or 0),
                            "author": item.get("user", {}).get("login", "Anonymous"),
                            "created": item.get("created_at"),
                            "repo": self._extract_repo_name(item.get("repository_url", "")),
                            "state": item.get("state", "open"),
                            "comments": item.get("comments", 0),
                            "type": "issue",
                            "labels": [l.get("name", "") for l in item.get("labels", [])],
                        })

        except httpx.HTTPError as e:
            print(f"GitHub issues search error: {e}")
        except Exception as e:
            print(f"GitHub issues unexpected error: {e}")

        return results

    async def _search_repositories(self, query: str, limit: int) -> List[Dict[str, Any]]:
        """Search GitHub repositories for project recommendations."""
        results = []

        # Search for relevant repositories
        search_query = self._build_repo_query(query)

        params = {
            "q": search_query,
            "per_page": min(limit, 30),
            "sort": "stars",
            "order": "desc",
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{self.BASE_URL}/search/repositories",
                    params=params,
                    headers=self.headers
                )

                if response.status_code == 200:
                    data = response.json()
                    items = data.get("items", [])

                    for item in items:
                        results.append({
                            "source": "github",
                            "title": f"📦 {item.get('full_name', '')}",
                            "url": item.get("html_url", ""),
                            "content": item.get("description", "") or f"Repository: {item.get('full_name', '')}",
                            "score": item.get("stargazers_count", 0),
                            "author": item.get("owner", {}).get("login", "Anonymous"),
                            "created": item.get("created_at"),
                            "repo": item.get("full_name", ""),
                            "type": "repository",
                            "language": item.get("language", ""),
                            "forks": item.get("forks_count", 0),
                            "stars": item.get("stargazers_count", 0),
                        })

        except httpx.HTTPError as e:
            print(f"GitHub repo search error: {e}")
        except Exception as e:
            print(f"GitHub repo unexpected error: {e}")

        return results

    async def _search_code(self, query: str, limit: int) -> List[Dict[str, Any]]:
        """Search GitHub code for code snippets and examples."""
        results = []

        # Search for code containing the query
        search_query = f"{query} in:file language:python OR language:javascript OR language:rust"

        params = {
            "q": search_query,
            "per_page": min(limit, 30),
            "sort": "indexed",
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{self.BASE_URL}/search/code",
                    params=params,
                    headers=self.headers
                )

                if response.status_code == 200:
                    data = response.json()
                    items = data.get("items", [])

                    for item in items:
                        repo_name = item.get("repository", {}).get("full_name", "unknown")
                        results.append({
                            "source": "github",
                            "title": f"💻 Code: {item.get('name', '')}",
                            "url": item.get("html_url", ""),
                            "content": f"File in {repo_name}: {item.get('path', '')}",
                            "score": len(item.get("path", "")),  # No score available for code
                            "author": item.get("repository", {}).get("owner", {}).get("login", "Anonymous"),
                            "created": None,
                            "repo": repo_name,
                            "type": "code",
                            "file_path": item.get("path", ""),
                        })

        except httpx.HTTPError as e:
            print(f"GitHub code search error: {e}")
        except Exception as e:
            print(f"GitHub code unexpected error: {e}")

        return results

    def _build_issue_query(self, query: str) -> str:
        """Build a GitHub issue search query with multiple matching strategies."""
        # Search in title, body, and comments for better coverage
        return f"{query} in:title,body,comments type:issue"

    def _build_repo_query(self, query: str) -> str:
        """Build a GitHub repository search query."""
        # Search in name and description
        return f"{query} in:name,description"

    def _extract_repo_name(self, repo_url: str) -> str:
        """Extract repository name from GitHub API URL."""
        return repo_url.replace("https://api.github.com/repos/", "")

    def _extract_issue_content(self, item: Dict) -> str:
        """Extract and clean issue content."""
        body = item.get("body", "")
        if body:
            # Truncate long bodies but keep meaningful content
            return body[:800] if len(body) > 800 else body
        return item.get("title", "")
