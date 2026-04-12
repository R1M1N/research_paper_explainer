"""
arXiv API Tool - Direct access to arXiv preprints
No authentication required. Rate limit: 1 request per 3 seconds.
API Docs: https://arxiv.org/help/api
"""

import logging
import time
import requests
import feedparser
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# arXiv category mappings
ARXIV_CATEGORIES = {
    "cv": ["cs.CV"],
    "vision": ["cs.CV"],
    "robotics": ["cs.RO", "cs.SY"],
    "security": ["cs.CR", "cs.CY"],
    "crypto": ["cs.CR"],
    "nlp": ["cs.CL"],
    "ml": ["cs.LG", "stat.ML"],
    "ai": ["cs.AI"],
    "genai": ["cs.CV", "cs.CL", "cs.LG"],
    "multimodal": ["cs.CV", "cs.CL", "cs.MM"],
    "rag": ["cs.CL", "cs.IR"],
    "llm": ["cs.CL", "cs.LG"],
}


@dataclass
class ArxivPaper:
    """Paper from arXiv"""
    arxiv_id: str
    title: str
    authors: List[str]
    abstract: str
    published: str
    updated: str
    pdf_url: str
    categories: List[str]
    primary_category: str
    comment: Optional[str] = None
    journal_ref: Optional[str] = None
    doi: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "arxiv_id": self.arxiv_id,
            "title": self.title,
            "authors": self.authors,
            "abstract": self.abstract,
            "published": self.published,
            "updated": self.updated,
            "pdf_url": self.pdf_url,
            "categories": self.categories,
            "primary_category": self.primary_category,
            "comment": self.comment,
            "journal_ref": self.journal_ref,
            "doi": self.doi,
            "source": "arxiv"
        }


class ArxivAPITool:
    """
    Tool for fetching papers from arXiv.
    100% free, no auth required.
    
    Usage:
        tool = ArxivAPITool()
        papers = tool.search("transformer attention", max_results=10)
        papers = tool.get_latest_by_category("cs.CV", days=1)
    """
    
    BASE_URL = "http://export.arxiv.org/api/query"
    
    def __init__(self):
        self.last_request_time = 0
        self.min_interval = 3.0  # arXiv rate limit: 1 req per 3 sec
        logger.info("ArxivAPITool initialized")
    
    def _rate_limit(self):
        """Enforce rate limiting"""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self.last_request_time = time.time()
    
    def search(
        self,
        query: str,
        max_results: int = 20,
        sort_by: str = "relevance",
        sort_order: str = "descending"
    ) -> List[ArxivPaper]:
        """
        Search arXiv papers by query.
        
        Args:
            query: Search query (supports arXiv query syntax)
            max_results: Maximum papers to return (max 100)
            sort_by: 'relevance', 'lastUpdatedDate', or 'submittedDate'
            sort_order: 'ascending' or 'descending'
        """
        self._rate_limit()
        
        params = {
            "search_query": f"all:{query}",
            "max_results": min(max_results, 100),
            "sortBy": sort_by,
            "sortOrder": sort_order
        }
        
        try:
            url = f"{self.BASE_URL}?{'&'.join(f'{k}={v}' for k, v in params.items())}"
            # Sentience mode: no timeouts
            response = requests.get(url, timeout=None)
            response.raise_for_status()
            
            return self._parse_feed(response.content)
        except Exception as e:
            logger.error(f"arXiv search error: {e}")
            return []
    
    def search_by_category(
        self,
        categories: List[str],
        max_results: int = 20,
        days_back: int = 7
    ) -> List[ArxivPaper]:
        """
        Get recent papers from specific categories.
        
        Args:
            categories: List of arXiv categories (e.g., ['cs.CV', 'cs.RO'])
            max_results: Maximum papers to return
            days_back: How many days back to search
        """
        self._rate_limit()
        
        cat_query = " OR ".join([f"cat:{cat}" for cat in categories])
        
        params = {
            "search_query": cat_query,
            "max_results": min(max_results, 100),
            "sortBy": "submittedDate",
            "sortOrder": "descending"
        }
        
        try:
            url = f"{self.BASE_URL}?{'&'.join(f'{k}={v}' for k, v in params.items())}"
            # Sentience mode: no timeouts
            response = requests.get(url, timeout=None)
            response.raise_for_status()
            
            return self._parse_feed(response.content)
        except Exception as e:
            logger.error(f"arXiv category search error: {e}")
            return []
    
    def search_by_topic(self, topic: str, max_results: int = 20) -> List[ArxivPaper]:
        """
        Search by predefined topic (maps to categories).
        
        Args:
            topic: Topic name (cv, robotics, security, nlp, ml, etc.)
        """
        categories = ARXIV_CATEGORIES.get(topic.lower(), [])
        if not categories:
            # Fallback to keyword search
            return self.search(topic, max_results)
        return self.search_by_category(categories, max_results)
    
    def get_paper(self, arxiv_id: str) -> Optional[ArxivPaper]:
        """
        Get a specific paper by arXiv ID.
        
        Args:
            arxiv_id: arXiv ID (e.g., '2301.07041' or 'cs/0601001')
        """
        self._rate_limit()
        
        # Clean the ID
        arxiv_id = arxiv_id.replace("arXiv:", "").strip()
        
        params = {"id_list": arxiv_id}
        
        try:
            url = f"{self.BASE_URL}?{'&'.join(f'{k}={v}' for k, v in params.items())}"
            # Sentience mode: no timeouts
            response = requests.get(url, timeout=None)
            response.raise_for_status()
            
            papers = self._parse_feed(response.content)
            return papers[0] if papers else None
        except Exception as e:
            logger.error(f"arXiv get paper error: {e}")
            return None
    
    def _parse_feed(self, content: bytes) -> List[ArxivPaper]:
        """Parse arXiv API response (Atom feed)"""
        feed = feedparser.parse(content)
        papers = []
        
        for entry in feed.entries:
            try:
                # Extract arXiv ID from URL
                arxiv_id = entry.id.split("/abs/")[-1]
                
                # Find PDF link
                pdf_url = None
                for link in entry.links:
                    if link.get("type") == "application/pdf":
                        pdf_url = link.href
                        break
                
                if not pdf_url:
                    pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
                
                # Extract categories
                categories = [tag.term for tag in entry.tags]
                primary_category = entry.get("arxiv_primary_category", {}).get("term", categories[0] if categories else "")
                
                paper = ArxivPaper(
                    arxiv_id=arxiv_id,
                    title=entry.title.replace("\n", " ").strip(),
                    authors=[author.name for author in entry.authors],
                    abstract=entry.summary.replace("\n", " ").strip(),
                    published=entry.published,
                    updated=entry.updated,
                    pdf_url=pdf_url,
                    categories=categories,
                    primary_category=primary_category,
                    comment=entry.get("arxiv_comment"),
                    journal_ref=entry.get("arxiv_journal_ref"),
                    doi=entry.get("arxiv_doi")
                )
                papers.append(paper)
            except Exception as e:
                logger.warning(f"Error parsing arXiv entry: {e}")
                continue
        
        return papers


# Synchronous convenience function
def search_arxiv(query: str, max_results: int = 10) -> List[Dict]:
    """Quick search for arXiv papers"""
    tool = ArxivAPITool()
    results = tool.search(query, max_results)
    return [p.to_dict() for p in results]
