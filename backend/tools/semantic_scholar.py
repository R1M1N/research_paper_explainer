"""
Semantic Scholar API Tool

Interface to Semantic Scholar API for:
- Paper lookup by DOI, arXiv ID, or title
- Finding cited papers
- Finding citing papers
- Discovering related papers
"""

import logging
import urllib.request
import urllib.parse
import json
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
import time

logger = logging.getLogger(__name__)


@dataclass
class PaperInfo:
    """Information about a paper from Semantic Scholar"""
    paper_id: str
    title: str
    authors: List[str] = field(default_factory=list)
    abstract: Optional[str] = None
    year: Optional[int] = None
    venue: Optional[str] = None
    citation_count: int = 0
    reference_count: int = 0
    doi: Optional[str] = None
    arxiv_id: Optional[str] = None
    url: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "title": self.title,
            "authors": self.authors,
            "abstract": self.abstract,
            "year": self.year,
            "venue": self.venue,
            "citation_count": self.citation_count,
            "reference_count": self.reference_count,
            "doi": self.doi,
            "arxiv_id": self.arxiv_id,
            "url": self.url
        }


class SemanticScholarTool:
    """
    Tool for interacting with Semantic Scholar API.
    
    API Docs: https://api.semanticscholar.org/graph/v1
    Rate Limit: 100 requests per 5 minutes (free tier)
    
    Features:
    - Search papers by title/keywords
    - Get paper details by ID/DOI/arXiv
    - Get references of a paper
    - Get papers that cite a paper
    - Find related papers
    """
    
    BASE_URL = "https://api.semanticscholar.org/graph/v1"
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self.last_request_time = 0
        self.min_request_interval = 0.5  # Rate limiting
        logger.info("SemanticScholarTool initialized")
    
    def _make_request(self, endpoint: str, params: Dict[str, str] = None) -> Optional[Dict]:
        """Make a rate-limited request to the API"""
        # Rate limiting
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_request_interval:
            time.sleep(self.min_request_interval - elapsed)
        
        url = f"{self.BASE_URL}/{endpoint}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        
        headers = {}
        if self.api_key:
            headers["x-api-key"] = self.api_key
        
        try:
            request = urllib.request.Request(url, headers=headers)
            # Sentience mode: no timeouts
            with urllib.request.urlopen(request, timeout=None) as response:
                self.last_request_time = time.time()
                return json.loads(response.read().decode())
        except urllib.error.HTTPError as e:
            logger.error(f"HTTP error {e.code}: {e.reason}")
            return None
        except Exception as e:
            logger.error(f"Request failed: {e}")
            return None
    
    def search_papers(
        self,
        query: str,
        limit: int = 10,
        fields: List[str] = None
    ) -> List[PaperInfo]:
        """
        Search for papers by title or keywords.
        
        Args:
            query: Search query
            limit: Max results (up to 100)
            fields: Fields to include
            
        Returns:
            List of matching papers
        """
        if fields is None:
            fields = ["title", "authors", "abstract", "year", "venue", 
                      "citationCount", "referenceCount", "externalIds", "url"]
        
        params = {
            "query": query,
            "limit": str(min(limit, 100)),
            "fields": ",".join(fields)
        }
        
        data = self._make_request("paper/search", params)
        
        if not data or "data" not in data:
            return []
        
        return [self._parse_paper_data(p) for p in data["data"]]
    
    def get_paper(
        self,
        paper_id: str,
        fields: List[str] = None
    ) -> Optional[PaperInfo]:
        """
        Get paper details by ID.
        
        Args:
            paper_id: Semantic Scholar ID, DOI (DOI:xxx), or arXiv ID (arXiv:xxx)
            fields: Fields to include
            
        Returns:
            Paper info or None
        """
        if fields is None:
            fields = ["title", "authors", "abstract", "year", "venue",
                      "citationCount", "referenceCount", "externalIds", "url"]
        
        params = {"fields": ",".join(fields)}
        
        # Handle different ID formats
        if paper_id.startswith("10."):  # DOI
            paper_id = f"DOI:{paper_id}"
        elif paper_id.replace(".", "").isdigit():  # arXiv format
            paper_id = f"arXiv:{paper_id}"
        
        data = self._make_request(f"paper/{urllib.parse.quote(paper_id)}", params)
        
        if not data:
            return None
        
        return self._parse_paper_data(data)
    
    def get_references(
        self,
        paper_id: str,
        limit: int = 50
    ) -> List[PaperInfo]:
        """
        Get papers that this paper references.
        
        Args:
            paper_id: Paper ID
            limit: Max results
            
        Returns:
            List of referenced papers
        """
        params = {
            "fields": "title,authors,year,venue,citationCount",
            "limit": str(min(limit, 100))
        }
        
        data = self._make_request(f"paper/{urllib.parse.quote(paper_id)}/references", params)
        
        if not data or "data" not in data:
            return []
        
        results = []
        for item in data["data"]:
            if "citedPaper" in item and item["citedPaper"]:
                results.append(self._parse_paper_data(item["citedPaper"]))
        
        return results
    
    def get_citations(
        self,
        paper_id: str,
        limit: int = 50
    ) -> List[PaperInfo]:
        """
        Get papers that cite this paper.
        
        Args:
            paper_id: Paper ID
            limit: Max results
            
        Returns:
            List of citing papers
        """
        params = {
            "fields": "title,authors,year,venue,citationCount",
            "limit": str(min(limit, 100))
        }
        
        data = self._make_request(f"paper/{urllib.parse.quote(paper_id)}/citations", params)
        
        if not data or "data" not in data:
            return []
        
        results = []
        for item in data["data"]:
            if "citingPaper" in item and item["citingPaper"]:
                results.append(self._parse_paper_data(item["citingPaper"]))
        
        return results
    
    def get_recommendations(
        self,
        paper_id: str,
        limit: int = 10
    ) -> List[PaperInfo]:
        """
        Get recommended related papers.
        
        Args:
            paper_id: Paper ID
            limit: Max results
            
        Returns:
            List of recommended papers
        """
        params = {
            "fields": "title,authors,year,venue,citationCount,abstract",
            "limit": str(min(limit, 100))
        }
        
        data = self._make_request(f"recommendations/v1/papers/forpaper/{urllib.parse.quote(paper_id)}", params)
        
        if not data or "recommendedPapers" not in data:
            return []
        
        return [self._parse_paper_data(p) for p in data["recommendedPapers"]]
    
    def _parse_paper_data(self, data: Dict) -> PaperInfo:
        """Parse API response into PaperInfo"""
        authors = []
        if "authors" in data and data["authors"]:
            authors = [a.get("name", "") for a in data["authors"] if a]
        
        external_ids = data.get("externalIds", {}) or {}
        
        return PaperInfo(
            paper_id=data.get("paperId", ""),
            title=data.get("title", ""),
            authors=authors,
            abstract=data.get("abstract"),
            year=data.get("year"),
            venue=data.get("venue"),
            citation_count=data.get("citationCount", 0) or 0,
            reference_count=data.get("referenceCount", 0) or 0,
            doi=external_ids.get("DOI"),
            arxiv_id=external_ids.get("ArXiv"),
            url=data.get("url")
        )
    
    def find_paper_by_title(self, title: str) -> Optional[PaperInfo]:
        """Find a paper by its exact title"""
        results = self.search_papers(f'"{title}"', limit=5)
        
        # Find best match
        title_lower = title.lower()
        for paper in results:
            if paper.title.lower() == title_lower:
                return paper
        
        # Return first result if no exact match
        return results[0] if results else None
