"""
Zenith Browser Agent — GitHub API Tool
========================================
Search GitHub repositories and code via API.
Used by the Scout agent for code discovery.
"""

import os
import requests
from typing import Optional, List, Dict, Any


GITHUB_API_BASE = "https://api.github.com"


def _get_headers() -> Dict[str, str]:
    """Get headers with optional auth token."""
    headers = {"Accept": "application/vnd.github.v3+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"token {token}"
    return headers


def search_repos(
    query: str,
    language: str = "",
    sort: str = "updated",
    order: str = "desc",
    limit: int = 10,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    Search GitHub repositories.
    
    Args:
        query: Search query
        language: Filter by programming language
        sort: Sort by (stars, forks, updated)
        order: asc or desc
        limit: Max results
        
    Returns:
        List of repo info dicts
    """
    q = query
    if language:
        q += f" language:{language}"

    params = {
        "q": q,
        "sort": sort,
        "order": order,
        "per_page": min(limit, 30),
    }

    try:
        response = requests.get(
            f"{GITHUB_API_BASE}/search/repositories",
            params=params,
            headers=_get_headers(),
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()
        
        return [
            {
                "id": repo["full_name"],
                "title": repo["full_name"],
                "url": repo["html_url"],
                "description": repo.get("description", "") or "",
                "stars": repo.get("stargazers_count", 0),
                "forks": repo.get("forks_count", 0),
                "language": repo.get("language", ""),
                "updated_at": repo.get("updated_at", ""),
                "topics": repo.get("topics", []),
            }
            for repo in data.get("items", [])
        ]
    except Exception as e:
        print(f"⚠️ GitHub API error: {e}")
        return []


def search_code(
    query: str,
    language: str = "",
    limit: int = 10,
    **kwargs,
) -> List[Dict[str, Any]]:
    """Search GitHub code."""
    q = query
    if language:
        q += f" language:{language}"

    params = {
        "q": q,
        "per_page": min(limit, 30),
    }

    try:
        response = requests.get(
            f"{GITHUB_API_BASE}/search/code",
            params=params,
            headers=_get_headers(),
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()
        
        return [
            {
                "id": item.get("path", ""),
                "title": item.get("name", ""),
                "url": item.get("html_url", ""),
                "repo": item.get("repository", {}).get("full_name", ""),
                "description": f"File {item.get('name', '')} in {item.get('repository', {}).get('full_name', '')}",
            }
            for item in data.get("items", [])
        ]
    except Exception as e:
        print(f"⚠️ GitHub code search error: {e}")
        return []
