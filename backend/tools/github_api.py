"""
GitHub API Tool - Search repositories and code
Free tier: 60 requests/hour without auth, 5000/hour with token.
API Docs: https://docs.github.com/en/rest
"""

import logging
import time
import os
import requests
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)


@dataclass
class GitHubRepo:
    """GitHub repository"""
    full_name: str
    name: str
    description: str
    url: str
    stars: int
    forks: int
    language: str
    topics: List[str]
    updated_at: str
    owner: str
    license: Optional[str] = None
    readme_url: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "full_name": self.full_name,
            "name": self.name,
            "description": self.description,
            "url": self.url,
            "stars": self.stars,
            "forks": self.forks,
            "language": self.language,
            "topics": self.topics,
            "updated_at": self.updated_at,
            "owner": self.owner,
            "license": self.license,
            "readme_url": self.readme_url,
            "source": "github"
        }


class GitHubAPITool:
    """
    Tool for GitHub API.
    
    Usage:
        tool = GitHubAPITool()
        repos = tool.search_repos("vision transformer pytorch")
        repos = tool.search_by_topic("computer-vision")
    """
    
    BASE_URL = "https://api.github.com"
    
    def __init__(self, token: Optional[str] = None):
        self.token = token or os.getenv("GITHUB_TOKEN")
        self.headers = {"Accept": "application/vnd.github.v3+json"}
        if self.token:
            self.headers["Authorization"] = f"token {self.token}"
            self.rate_limit = 5000
        else:
            self.rate_limit = 60
            logger.warning("No GitHub token. Rate limit: 60 req/hr.")
        
        self.last_request_time = 0
        self.min_interval = 0.5
        logger.info("GitHubAPITool initialized")
    
    def _rate_limit_wait(self):
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self.last_request_time = time.time()
    
    def _request(self, endpoint: str, params: Dict = None) -> Optional[Dict]:
        """Make API request"""
        self._rate_limit_wait()
        
        url = f"{self.BASE_URL}/{endpoint}"
        
        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=None)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            if response.status_code == 403:
                logger.error("GitHub rate limit exceeded. Use GITHUB_TOKEN env var.")
            else:
                logger.error(f"GitHub API error: {e}")
            return None
        except Exception as e:
            logger.error(f"GitHub request error: {e}")
            return None
    
    def search_repos(
        self,
        query: str,
        sort: str = "stars",
        order: str = "desc",
        per_page: int = 20
    ) -> List[GitHubRepo]:
        """
        Search repositories.
        
        Args:
            query: Search query (supports GitHub search syntax)
            sort: Sort by 'stars', 'forks', 'updated', 'help-wanted-issues'
            order: 'asc' or 'desc'
            per_page: Results per page (max 100)
        """
        params = {
            "q": query,
            "sort": sort,
            "order": order,
            "per_page": min(per_page, 100)
        }
        
        data = self._request("search/repositories", params)
        
        if not data or "items" not in data:
            return []
        
        return [self._parse_repo(r) for r in data["items"]]
    
    def search_by_topic(self, topic: str, per_page: int = 20) -> List[GitHubRepo]:
        """Search repos by topic"""
        return self.search_repos(f"topic:{topic}", per_page=per_page)
    
    def search_ml_implementations(self, paper_title: str) -> List[GitHubRepo]:
        """Find ML paper implementations"""
        # Try different search strategies
        queries = [
            f"{paper_title} implementation",
            f"{paper_title} pytorch",
            f"{paper_title} tensorflow"
        ]
        
        all_repos = []
        seen = set()
        
        for q in queries:
            repos = self.search_repos(q, per_page=5)
            for r in repos:
                if r.full_name not in seen:
                    seen.add(r.full_name)
                    all_repos.append(r)
        
        return all_repos[:10]
    
    def get_repo(self, owner: str, repo: str) -> Optional[GitHubRepo]:
        """Get specific repository"""
        data = self._request(f"repos/{owner}/{repo}")
        if not data:
            return None
        return self._parse_repo(data)
    
    def get_repo_readme(self, owner: str, repo: str) -> Optional[str]:
        """Get repository README content"""
        data = self._request(f"repos/{owner}/{repo}/readme")
        if not data:
            return None
        
        # README is base64 encoded
        import base64
        content = data.get("content", "")
        try:
            return base64.b64decode(content).decode("utf-8")
        except:
            return None
    
    def search_code(
        self,
        query: str,
        language: str = None,
        per_page: int = 20
    ) -> List[Dict]:
        """
        Search code (requires auth token).
        
        Args:
            query: Search query
            language: Filter by language
            per_page: Results per page
        """
        if not self.token:
            logger.warning("Code search requires GitHub token")
            return []
        
        q = query
        if language:
            q += f" language:{language}"
        
        params = {
            "q": q,
            "per_page": min(per_page, 100)
        }
        
        data = self._request("search/code", params)
        
        if not data or "items" not in data:
            return []
        
        results = []
        for item in data["items"]:
            results.append({
                "name": item.get("name"),
                "path": item.get("path"),
                "repository": item.get("repository", {}).get("full_name"),
                "html_url": item.get("html_url"),
                "source": "github_code"
            })
        
        return results
    
    def get_trending(self, language: str = None, since: str = "weekly") -> List[GitHubRepo]:
        """
        Get trending repos (approximation via search).
        
        Args:
            language: Programming language filter
            since: 'daily', 'weekly', or 'monthly'
        """
        # GitHub doesn't have a trending API, so we approximate with search
        from datetime import datetime, timedelta
        
        days = {"daily": 1, "weekly": 7, "monthly": 30}.get(since, 7)
        date_from = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        
        q = f"created:>{date_from} stars:>100"
        if language:
            q += f" language:{language}"
        
        return self.search_repos(q, sort="stars", per_page=20)
    
    def _parse_repo(self, data: Dict) -> GitHubRepo:
        """Parse repository data"""
        return GitHubRepo(
            full_name=data.get("full_name", ""),
            name=data.get("name", ""),
            description=data.get("description") or "",
            url=data.get("html_url", ""),
            stars=data.get("stargazers_count", 0),
            forks=data.get("forks_count", 0),
            language=data.get("language") or "",
            topics=data.get("topics", []),
            updated_at=data.get("updated_at", ""),
            owner=data.get("owner", {}).get("login", ""),
            license=data.get("license", {}).get("name") if data.get("license") else None,
            readme_url=f"https://raw.githubusercontent.com/{data.get('full_name', '')}/main/README.md"
        )


# Convenience function
def search_github(query: str, max_results: int = 10) -> List[Dict]:
    """Quick search for GitHub repos"""
    tool = GitHubAPITool()
    results = tool.search_repos(query, per_page=max_results)
    return [r.to_dict() for r in results]
