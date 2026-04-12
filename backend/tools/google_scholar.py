"""
Google Scholar Search Tool - Academic Paper Discovery

Uses scholarly package for Google Scholar access.
Note: Google Scholar has no official API, so this uses web scraping which may be rate-limited.

Features:
- Paper search by query
- Author search
- Citation lookup
- Related articles discovery
"""

import logging
import asyncio
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger(__name__)

# Try to import scholarly
try:
    from scholarly import scholarly, ProxyGenerator
    HAS_SCHOLARLY = True
except ImportError:
    HAS_SCHOLARLY = False
    logger.warning("scholarly package not installed. Install with: pip install scholarly")


@dataclass
class ScholarPaper:
    """Paper information from Google Scholar"""
    scholar_id: str
    title: str
    authors: List[str]
    abstract: str
    year: Optional[int]
    citation_count: int
    url: str
    pdf_url: Optional[str] = None
    venue: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scholar_id": self.scholar_id,
            "title": self.title,
            "authors": self.authors,
            "abstract": self.abstract,
            "year": self.year,
            "citation_count": self.citation_count,
            "url": self.url,
            "pdf_url": self.pdf_url,
            "venue": self.venue,
            "source": "google_scholar"
        }


class GoogleScholarTool:
    """
    Tool for searching Google Scholar.
    
    **Important**: Google Scholar actively blocks automated access.
    Consider using:
    - SerpAPI (https://serpapi.com) for reliable access
    - Rate limiting (1 request per 10 seconds recommended)
    - Proxies for high-volume usage
    
    Usage:
        tool = GoogleScholarTool()
        results = await tool.search("transformer neural networks", limit=10)
    """
    
    def __init__(self, use_proxy: bool = False, serpapi_key: Optional[str] = None):
        """
        Initialize Google Scholar tool.
        
        Args:
            use_proxy: Use free proxy rotation (unreliable)
            serpapi_key: SerpAPI key for reliable access
        """
        self.serpapi_key = serpapi_key
        self.use_proxy = use_proxy
        self._executor = ThreadPoolExecutor(max_workers=2)
        
        if HAS_SCHOLARLY and use_proxy:
            try:
                pg = ProxyGenerator()
                pg.FreeProxies()
                scholarly.use_proxy(pg)
                logger.info("Using free proxies for Google Scholar")
            except Exception as e:
                logger.warning(f"Failed to setup proxies: {e}")
    
    async def search(
        self,
        query: str,
        limit: int = 10,
        year_low: Optional[int] = None,
        year_high: Optional[int] = None
    ) -> List[ScholarPaper]:
        """
        Search Google Scholar for papers.
        
        Args:
            query: Search query
            limit: Maximum results
            year_low: Minimum publication year
            year_high: Maximum publication year
            
        Returns:
            List of ScholarPaper objects
        """
        if self.serpapi_key:
            return await self._search_serpapi(query, limit, year_low, year_high)
        elif HAS_SCHOLARLY:
            return await self._search_scholarly(query, limit, year_low, year_high)
        else:
            logger.error("No Google Scholar backend available")
            return []
    
    async def _search_serpapi(
        self,
        query: str,
        limit: int,
        year_low: Optional[int],
        year_high: Optional[int]
    ) -> List[ScholarPaper]:
        """Search using SerpAPI (recommended)"""
        try:
            import aiohttp
        except ImportError:
            logger.error("aiohttp required for SerpAPI")
            return []
        
        url = "https://serpapi.com/search"
        params = {
            "engine": "google_scholar",
            "q": query,
            "api_key": self.serpapi_key,
            "num": min(limit, 20),  # SerpAPI max per page
        }
        
        if year_low:
            params["as_ylo"] = year_low
        if year_high:
            params["as_yhi"] = year_high
        
        papers = []
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        
                        for item in data.get("organic_results", []):
                            paper = ScholarPaper(
                                scholar_id=item.get("result_id", ""),
                                title=item.get("title", "Unknown"),
                                authors=self._parse_serpapi_authors(item.get("publication_info", {})),
                                abstract=item.get("snippet", ""),
                                year=self._extract_year(item.get("publication_info", {}).get("summary", "")),
                                citation_count=item.get("inline_links", {}).get("cited_by", {}).get("total", 0),
                                url=item.get("link", ""),
                                pdf_url=item.get("resources", [{}])[0].get("link") if item.get("resources") else None,
                                venue=item.get("publication_info", {}).get("summary", "")
                            )
                            papers.append(paper)
                    else:
                        logger.error(f"SerpAPI error: {resp.status}")
        except Exception as e:
            logger.error(f"SerpAPI search error: {e}")
        
        return papers[:limit]
    
    def _parse_serpapi_authors(self, pub_info: Dict) -> List[str]:
        """Extract authors from SerpAPI publication info"""
        authors = []
        author_list = pub_info.get("authors", [])
        if isinstance(author_list, list):
            for author in author_list:
                if isinstance(author, dict):
                    authors.append(author.get("name", ""))
                else:
                    authors.append(str(author))
        return authors
    
    def _extract_year(self, text: str) -> Optional[int]:
        """Extract year from publication summary"""
        import re
        match = re.search(r'\b(19|20)\d{2}\b', text or "")
        if match:
            return int(match.group())
        return None
    
    async def _search_scholarly(
        self,
        query: str,
        limit: int,
        year_low: Optional[int],
        year_high: Optional[int]
    ) -> List[ScholarPaper]:
        """Search using scholarly package (may be blocked)"""
        loop = asyncio.get_event_loop()
        
        def _do_search():
            papers = []
            try:
                search_query = scholarly.search_pubs(query)
                
                for i, result in enumerate(search_query):
                    if i >= limit:
                        break
                    
                    # Check year filter
                    year = result.get("bib", {}).get("pub_year")
                    if year:
                        try:
                            year = int(year)
                            if year_low and year < year_low:
                                continue
                            if year_high and year > year_high:
                                continue
                        except ValueError:
                            year = None
                    
                    bib = result.get("bib", {})
                    paper = ScholarPaper(
                        scholar_id=result.get("author_id", [""])[0] if result.get("author_id") else "",
                        title=bib.get("title", "Unknown"),
                        authors=bib.get("author", "").split(" and "),
                        abstract=bib.get("abstract", ""),
                        year=year,
                        citation_count=result.get("num_citations", 0),
                        url=result.get("pub_url", ""),
                        pdf_url=result.get("eprint_url"),
                        venue=bib.get("venue", "")
                    )
                    papers.append(paper)
                    
            except Exception as e:
                logger.error(f"scholarly search error: {e}")
            
            return papers
        
        return await loop.run_in_executor(self._executor, _do_search)
    
    async def search_author(self, author_name: str) -> List[Dict]:
        """
        Search for papers by a specific author.
        
        Args:
            author_name: Author name to search
            
        Returns:
            List of paper dicts
        """
        return await self.search(f'author:"{author_name}"')
    
    async def get_citations(self, paper_title: str, limit: int = 10) -> List[ScholarPaper]:
        """
        Get papers that cite a given paper.
        
        Args:
            paper_title: Title of the paper
            limit: Maximum citing papers to return
            
        Returns:
            List of citing papers
        """
        # Search for the paper first, then get citations
        if not HAS_SCHOLARLY:
            return []
        
        loop = asyncio.get_event_loop()
        
        def _get_citations():
            papers = []
            try:
                search_query = scholarly.search_pubs(paper_title)
                pub = next(search_query, None)
                
                if pub:
                    citations = scholarly.citedby(pub)
                    for i, cite in enumerate(citations):
                        if i >= limit:
                            break
                        bib = cite.get("bib", {})
                        paper = ScholarPaper(
                            scholar_id="",
                            title=bib.get("title", "Unknown"),
                            authors=bib.get("author", "").split(" and "),
                            abstract=bib.get("abstract", ""),
                            year=bib.get("pub_year"),
                            citation_count=cite.get("num_citations", 0),
                            url=cite.get("pub_url", ""),
                            venue=bib.get("venue", "")
                        )
                        papers.append(paper)
            except Exception as e:
                logger.error(f"Citation lookup error: {e}")
            
            return papers
        
        return await loop.run_in_executor(self._executor, _get_citations)


# Synchronous wrapper
def search_scholar_sync(query: str, limit: int = 10) -> List[Dict]:
    """Synchronous wrapper for Google Scholar search"""
    tool = GoogleScholarTool()
    loop = asyncio.new_event_loop()
    try:
        results = loop.run_until_complete(tool.search(query, limit))
        return [p.to_dict() for p in results]
    finally:
        loop.close()
