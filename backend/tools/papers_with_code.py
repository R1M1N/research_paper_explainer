"""
Papers With Code API Tool
Free API - no auth required for basic access.
API Docs: https://paperswithcode.com/api/v1/docs/
"""

import logging
import time
import requests
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)


@dataclass
class PWCPaper:
    """Paper from Papers With Code"""
    id: str
    title: str
    abstract: str
    authors: List[str]
    published: str
    arxiv_id: Optional[str]
    pdf_url: Optional[str]
    url_abs: str
    repository_url: Optional[str]
    tasks: List[str] = field(default_factory=list)
    methods: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "abstract": self.abstract,
            "authors": self.authors,
            "published": self.published,
            "arxiv_id": self.arxiv_id,
            "pdf_url": self.pdf_url,
            "url": self.url_abs,
            "repository_url": self.repository_url,
            "tasks": self.tasks,
            "methods": self.methods,
            "source": "papers_with_code"
        }


@dataclass
class PWCRepository:
    """Code repository from PWC"""
    url: str
    stars: int
    framework: Optional[str]
    is_official: bool
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "url": self.url,
            "stars": self.stars,
            "framework": self.framework,
            "is_official": self.is_official
        }


class PapersWithCodeTool:
    """
    Tool for Papers With Code API.
    
    Aggregates arXiv papers + GitHub implementations.
    Free tier: 100 requests/hour.
    
    Usage:
        tool = PapersWithCodeTool()
        papers = tool.search("vision transformer")
        repos = tool.get_paper_repos("paper-id")
    """
    
    BASE_URL = "https://paperswithcode.com/api/v1"
    
    def __init__(self):
        self.last_request_time = 0
        self.min_interval = 0.5  # Be nice to the API
        logger.info("PapersWithCodeTool initialized")
    
    def _rate_limit(self):
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self.last_request_time = time.time()
    
    def _request(self, endpoint: str, params: Dict = None) -> Optional[Dict]:
        """Make API request"""
        self._rate_limit()
        
        url = f"{self.BASE_URL}/{endpoint}"
        
        try:
            response = requests.get(url, params=params, timeout=None)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"PWC API error: {e}")
            return None
    
    def search(self, query: str, page: int = 1, items_per_page: int = 20) -> List[PWCPaper]:
        """
        Search for papers.
        
        Args:
            query: Search query
            page: Page number (1-indexed)
            items_per_page: Results per page
        """
        params = {
            "q": query,
            "page": page,
            "items_per_page": min(items_per_page, 50)
        }
        
        data = self._request("papers/", params)
        
        if not data or "results" not in data:
            return []
        
        return [self._parse_paper(p) for p in data["results"]]
    
    def get_trending(self, page: int = 1) -> List[PWCPaper]:
        """Get trending papers"""
        params = {"page": page, "items_per_page": 20}
        data = self._request("papers/", params)
        
        if not data or "results" not in data:
            return []
        
        return [self._parse_paper(p) for p in data["results"]]
    
    def get_paper(self, paper_id: str) -> Optional[PWCPaper]:
        """Get specific paper by ID"""
        data = self._request(f"papers/{paper_id}/")
        
        if not data:
            return None
        
        return self._parse_paper(data)
    
    def get_paper_repos(self, paper_id: str) -> List[PWCRepository]:
        """Get code repositories for a paper"""
        data = self._request(f"papers/{paper_id}/repositories/")
        
        if not data or "results" not in data:
            return []
        
        repos = []
        for r in data["results"]:
            repos.append(PWCRepository(
                url=r.get("url", ""),
                stars=r.get("stars", 0),
                framework=r.get("framework"),
                is_official=r.get("is_official", False)
            ))
        
        return repos
    
    def search_by_task(self, task: str, page: int = 1) -> List[PWCPaper]:
        """Search papers by ML task (e.g., 'object-detection')"""
        params = {"page": page, "items_per_page": 20}
        data = self._request(f"tasks/{task}/papers/", params)
        
        if not data or "results" not in data:
            return []
        
        return [self._parse_paper(p) for p in data["results"]]
    
    def get_methods(self, query: str = None) -> List[Dict]:
        """Get ML methods/architectures"""
        params = {}
        if query:
            params["q"] = query
        
        data = self._request("methods/", params)
        
        if not data or "results" not in data:
            return []
        
        return data["results"]
    
    def _parse_paper(self, data: Dict) -> PWCPaper:
        """Parse paper data from API response"""
        # Get arXiv ID and PDF URL
        arxiv_id = data.get("arxiv_id")
        pdf_url = None
        
        if arxiv_id:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        elif data.get("url_pdf"):
            pdf_url = data["url_pdf"]
        
        return PWCPaper(
            id=data.get("id", ""),
            title=data.get("title", ""),
            abstract=data.get("abstract", ""),
            authors=data.get("authors", []),
            published=data.get("published", ""),
            arxiv_id=arxiv_id,
            pdf_url=pdf_url,
            url_abs=data.get("url_abs", ""),
            repository_url=data.get("repository_url"),
            tasks=data.get("tasks", []),
            methods=data.get("methods", [])
        )


# Convenience function
def search_papers_with_code(query: str, max_results: int = 10) -> List[Dict]:
    """Quick search for papers with code"""
    tool = PapersWithCodeTool()
    results = tool.search(query, items_per_page=max_results)
    return [p.to_dict() for p in results]
