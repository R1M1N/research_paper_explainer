"""
CORE API Tool - Access 300M+ Open Access Research Papers

CORE (core.ac.uk) provides access to millions of open access research papers.
API Documentation: https://api.core.ac.uk/docs/v3

Features:
- Full-text paper search
- Metadata retrieval
- PDF download links
- Bulk operations support
"""

import logging
import asyncio
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
import aiohttp
import os

logger = logging.getLogger(__name__)

# CORE API base URL
CORE_API_BASE = "https://api.core.ac.uk/v3"


@dataclass
class CorePaper:
    """Paper information from CORE"""
    core_id: str
    title: str
    authors: List[str]
    abstract: str
    year: Optional[int]
    doi: Optional[str]
    download_url: Optional[str]
    publisher: Optional[str]
    journal: Optional[str]
    subjects: List[str] = field(default_factory=list)
    citation_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "core_id": self.core_id,
            "title": self.title,
            "authors": self.authors,
            "abstract": self.abstract,
            "year": self.year,
            "doi": self.doi,
            "download_url": self.download_url,
            "publisher": self.publisher,
            "journal": self.journal,
            "subjects": self.subjects,
            "citation_count": self.citation_count,
            "source": "core"
        }


class CoreAPITool:
    """
    Tool for searching and retrieving papers from CORE.
    
    CORE aggregates open access research papers from repositories worldwide.
    Free API key available at: https://core.ac.uk/api-keys
    
    Usage:
        tool = CoreAPITool(api_key="your-api-key")
        results = await tool.search("transformer attention mechanism", limit=10)
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize CORE API tool.
        
        Args:
            api_key: CORE API key. If not provided, looks for CORE_API_KEY env var.
        """
        self.api_key = api_key or os.getenv("CORE_API_KEY")
        if not self.api_key:
            logger.warning("No CORE API key provided. Some features may be limited.")
        
        self.headers = {}
        if self.api_key:
            self.headers["Authorization"] = f"Bearer {self.api_key}"
    
    async def search(
        self,
        query: str,
        limit: int = 10,
        offset: int = 0,
        year_from: Optional[int] = None,
        year_to: Optional[int] = None,
        sort: str = "relevance"
    ) -> List[CorePaper]:
        """
        Search for papers in CORE.
        
        Args:
            query: Search query string
            limit: Maximum results to return (max 100)
            offset: Results offset for pagination
            year_from: Filter papers from this year
            year_to: Filter papers up to this year
            sort: Sort order - 'relevance' or 'recency'
            
        Returns:
            List of CorePaper objects
        """
        if not self.api_key:
            logger.error("CORE API key required for search")
            return []
        
        url = f"{CORE_API_BASE}/search/works"
        
        params = {
            "q": query,
            "limit": min(limit, 100),
            "offset": offset,
        }
        
        # Add year filters if specified
        if year_from or year_to:
            year_filter = ""
            if year_from:
                year_filter += f"yearPublished>={year_from}"
            if year_to:
                if year_filter:
                    year_filter += " AND "
                year_filter += f"yearPublished<={year_to}"
            params["q"] = f"({query}) AND ({year_filter})"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, headers=self.headers) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return self._parse_search_results(data)
                    elif resp.status == 401:
                        logger.error("CORE API authentication failed. Check your API key.")
                    elif resp.status == 429:
                        logger.warning("CORE API rate limit reached. Please wait.")
                    else:
                        logger.error(f"CORE API error: {resp.status}")
                    return []
        except Exception as e:
            logger.error(f"CORE search error: {e}")
            return []
    
    def _parse_search_results(self, data: Dict[str, Any]) -> List[CorePaper]:
        """Parse CORE API search response"""
        papers = []
        results = data.get("results", [])
        
        for item in results:
            try:
                # Extract authors
                authors = []
                for author in item.get("authors", []):
                    if isinstance(author, dict):
                        name = author.get("name", "")
                    else:
                        name = str(author)
                    if name:
                        authors.append(name)
                
                # Get download URL
                download_url = None
                if item.get("downloadUrl"):
                    download_url = item["downloadUrl"]
                elif item.get("links"):
                    for link in item["links"]:
                        if link.get("type") == "download":
                            download_url = link.get("url")
                            break
                
                paper = CorePaper(
                    core_id=str(item.get("id", "")),
                    title=item.get("title", "Unknown Title"),
                    authors=authors,
                    abstract=item.get("abstract", ""),
                    year=item.get("yearPublished"),
                    doi=item.get("doi"),
                    download_url=download_url,
                    publisher=item.get("publisher"),
                    journal=item.get("journals", [{}])[0].get("title") if item.get("journals") else None,
                    subjects=item.get("subjects", []),
                    citation_count=item.get("citationCount", 0)
                )
                papers.append(paper)
            except Exception as e:
                logger.warning(f"Error parsing CORE paper: {e}")
                continue
        
        return papers
    
    async def get_paper(self, core_id: str) -> Optional[CorePaper]:
        """
        Get detailed information about a specific paper.
        
        Args:
            core_id: CORE paper ID
            
        Returns:
            CorePaper object or None
        """
        if not self.api_key:
            logger.error("CORE API key required")
            return None
        
        url = f"{CORE_API_BASE}/works/{core_id}"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self.headers) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        results = self._parse_search_results({"results": [data]})
                        return results[0] if results else None
                    return None
        except Exception as e:
            logger.error(f"Error getting CORE paper {core_id}: {e}")
            return None
    
    async def search_by_doi(self, doi: str) -> Optional[CorePaper]:
        """
        Find a paper by DOI.
        
        Args:
            doi: Paper DOI
            
        Returns:
            CorePaper object or None
        """
        results = await self.search(f'doi:"{doi}"', limit=1)
        return results[0] if results else None
    
    async def get_similar_papers(
        self,
        core_id: str,
        limit: int = 5
    ) -> List[CorePaper]:
        """
        Get papers similar to a given paper.
        
        Args:
            core_id: CORE paper ID
            limit: Maximum similar papers to return
            
        Returns:
            List of similar CorePaper objects
        """
        if not self.api_key:
            return []
        
        url = f"{CORE_API_BASE}/works/{core_id}/similar"
        params = {"limit": limit}
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, headers=self.headers) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return self._parse_search_results(data)
                    return []
        except Exception as e:
            logger.error(f"Error getting similar papers: {e}")
            return []


# Synchronous wrapper for non-async contexts
def search_core_sync(query: str, limit: int = 10, api_key: Optional[str] = None) -> List[Dict]:
    """Synchronous wrapper for CORE search"""
    tool = CoreAPITool(api_key)
    loop = asyncio.new_event_loop()
    try:
        results = loop.run_until_complete(tool.search(query, limit))
        return [p.to_dict() for p in results]
    finally:
        loop.close()
