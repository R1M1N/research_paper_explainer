"""
📚 ArXiv API Client
===================

Production-grade async client for the arXiv API.

Features:
- Full arXiv API support (search, fetch, bulk retrieval)
- Polite rate limiting (3s between requests as recommended)
- Automatic pagination for large result sets
- XML parsing with namespace handling
- Support for all arXiv categories

API Reference: https://arxiv.org/help/api/
"""

from __future__ import annotations

import asyncio
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Set
from urllib.parse import urlencode

import aiohttp

from .base_client import BaseClient
from ..types import (
    Paper,
    PaperMetadata,
    Author,
    SourceType,
    SearchQuery,
    CategoryFilter,
    PaperStatus,
)
from ..config import SourceConfig, get_arxiv_config
from ..utils import (
    parse_date,
    extract_arxiv_id,
    get_pdf_url_from_arxiv,
    normalize_title,
    generate_paper_id,
)

logger = logging.getLogger(__name__)

# ArXiv API XML namespaces
NAMESPACES = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
    "opensearch": "http://a9.com/-/spec/opensearch/1.1/",
}


class ArxivClient(BaseClient):
    """
    Async client for arXiv paper retrieval.
    
    Usage:
        async with ArxivClient() as client:
            # Search for papers
            papers = await client.search(SearchQuery(
                text="transformer attention mechanism",
                categories=[CategoryFilter.CS_LG],
                max_results=50
            ))
            
            # Get specific paper
            paper = await client.get_paper("2301.01234")
            
            # Get recent papers in category
            recent = await client.get_recent_papers(
                days=7,
                categories=[CategoryFilter.CS_AI]
            )
    """
    
    source_type = SourceType.ARXIV
    
    def __init__(
        self,
        config: Optional[SourceConfig] = None,
        session: Optional[aiohttp.ClientSession] = None,
    ):
        super().__init__(config, session)
        self.base_url = self.config.base_url or "http://export.arxiv.org/api/query"
    
    def _get_default_config(self) -> SourceConfig:
        """Get default arXiv configuration."""
        return get_arxiv_config()
    
    def _build_query(
        self,
        search_text: Optional[str] = None,
        arxiv_ids: Optional[List[str]] = None,
        categories: Optional[List[str]] = None,
        author: Optional[str] = None,
        title: Optional[str] = None,
    ) -> str:
        """
        Build arXiv query string.
        
        ArXiv query syntax:
        - all:term - search all fields
        - ti:term - search title
        - au:term - search author
        - abs:term - search abstract
        - cat:cs.LG - filter by category
        - AND, OR, ANDNOT for boolean ops
        """
        query_parts = []
        
        if arxiv_ids:
            # Direct ID lookup
            id_query = " OR ".join([f"id:{aid}" for aid in arxiv_ids])
            return id_query
        
        if search_text:
            # Search in all fields
            # Escape special characters
            clean_text = re.sub(r'[+\-&|!(){}[\]^"~*?:\\]', " ", search_text)
            query_parts.append(f'all:"{clean_text}"')
        
        if title:
            clean_title = re.sub(r'[+\-&|!(){}[\]^"~*?:\\]', " ", title)
            query_parts.append(f'ti:"{clean_title}"')
        
        if author:
            clean_author = re.sub(r'[+\-&|!(){}[\]^"~*?:\\]', " ", author)
            query_parts.append(f'au:"{clean_author}"')
        
        if categories:
            cat_query = " OR ".join([f"cat:{cat}" for cat in categories])
            query_parts.append(f"({cat_query})")
        
        return " AND ".join(query_parts) if query_parts else "all:*"
    
    async def search(
        self,
        query: SearchQuery,
        start: int = 0,
    ) -> List[Paper]:
        """
        Search arXiv for papers matching the query.
        
        Args:
            query: Structured search query
            start: Starting index for pagination
            
        Returns:
            List of Paper objects matching the query
        """
        # Convert category filters to arXiv categories
        categories = None
        if query.categories:
            categories = [cat.value for cat in query.categories]
        
        # Build query string
        query_str = self._build_query(
            search_text=query.text,
            categories=categories,
            author=query.authors[0] if query.authors else None,
        )
        
        # Build API parameters
        params = {
            "search_query": query_str,
            "start": start,
            "max_results": min(query.max_results, self.config.max_results_per_query),
            "sortBy": "submittedDate" if query.sort_by == "date" else "relevance",
            "sortOrder": "descending",
        }
        
        url = f"{self.base_url}?{urlencode(params)}"
        logger.debug(f"ArXiv search URL: {url}")
        
        # Make rate-limited request
        await self.rate_limiter.acquire(self.source_type.value)
        
        session = await self._get_session()
        
        try:
            async with session.get(url) as response:
                if response.status == 429:
                    self.rate_limiter.record_failure(self.source_type.value)
                    retry_after = int(response.headers.get("Retry-After", 60))
                    logger.warning(f"Rate limited, waiting {retry_after}s")
                    await asyncio.sleep(retry_after)
                    return await self.search(query, start)
                
                response.raise_for_status()
                xml_text = await response.text()
                self.rate_limiter.record_success(self.source_type.value)
                
        except Exception as e:
            self.rate_limiter.record_failure(self.source_type.value)
            logger.error(f"ArXiv search failed: {e}")
            raise
        
        # Parse XML response
        papers = self._parse_atom_response(xml_text)
        
        # Apply date filters if specified
        if query.date_from:
            papers = [p for p in papers 
                      if p.metadata.published_date and p.metadata.published_date >= query.date_from]
        if query.date_to:
            papers = [p for p in papers 
                      if p.metadata.published_date and p.metadata.published_date <= query.date_to]
        
        logger.info(f"ArXiv search found {len(papers)} papers for query: {query.text[:50]}...")
        return papers
    
    async def get_paper(self, arxiv_id: str) -> Optional[Paper]:
        """
        Get a specific paper by arXiv ID.
        
        Args:
            arxiv_id: ArXiv identifier (e.g., "2301.01234" or "2301.01234v1")
            
        Returns:
            Paper object or None if not found
        """
        # Normalize ID
        arxiv_id = extract_arxiv_id(arxiv_id) or arxiv_id
        
        params = {
            "id_list": arxiv_id,
            "max_results": 1,
        }
        
        url = f"{self.base_url}?{urlencode(params)}"
        
        await self.rate_limiter.acquire(self.source_type.value)
        
        session = await self._get_session()
        
        try:
            async with session.get(url) as response:
                response.raise_for_status()
                xml_text = await response.text()
                self.rate_limiter.record_success(self.source_type.value)
                
        except Exception as e:
            self.rate_limiter.record_failure(self.source_type.value)
            logger.error(f"Failed to get paper {arxiv_id}: {e}")
            return None
        
        papers = self._parse_atom_response(xml_text)
        return papers[0] if papers else None
    
    async def get_papers(self, arxiv_ids: List[str]) -> List[Paper]:
        """
        Batch get multiple papers by arXiv ID.
        
        Uses a single API call for efficiency (up to 2000 IDs per call).
        
        Args:
            arxiv_ids: List of arXiv identifiers
            
        Returns:
            List of Paper objects
        """
        if not arxiv_ids:
            return []
        
        papers = []
        batch_size = min(200, self.config.batch_size)
        
        for i in range(0, len(arxiv_ids), batch_size):
            batch = arxiv_ids[i:i + batch_size]
            
            params = {
                "id_list": ",".join(batch),
                "max_results": len(batch),
            }
            
            url = f"{self.base_url}?{urlencode(params)}"
            
            await self.rate_limiter.acquire(self.source_type.value)
            
            session = await self._get_session()
            
            try:
                async with session.get(url) as response:
                    response.raise_for_status()
                    xml_text = await response.text()
                    self.rate_limiter.record_success(self.source_type.value)
                    
                batch_papers = self._parse_atom_response(xml_text)
                papers.extend(batch_papers)
                
            except Exception as e:
                self.rate_limiter.record_failure(self.source_type.value)
                logger.error(f"Failed to get paper batch: {e}")
        
        return papers
    
    async def get_recent_papers(
        self,
        days: int = 7,
        max_results: int = 100,
        categories: Optional[List[CategoryFilter]] = None,
    ) -> List[Paper]:
        """
        Get papers published in the last N days.
        
        Args:
            days: Number of days to look back
            max_results: Maximum papers to return
            categories: Optional category filter
            
        Returns:
            List of recent Paper objects
        """
        query = SearchQuery(
            text="",  # Empty for all papers
            categories=categories or [],
            date_from=datetime.utcnow() - timedelta(days=days),
            max_results=max_results,
            sort_by="date",
        )
        
        return await self.search(query)
    
    async def get_category_feed(
        self,
        category: CategoryFilter,
        max_results: int = 100,
    ) -> List[Paper]:
        """
        Get latest papers from a specific arXiv category.
        
        Args:
            category: ArXiv category to fetch
            max_results: Maximum papers to return
            
        Returns:
            List of Paper objects from the category
        """
        query = SearchQuery(
            text="",
            categories=[category],
            max_results=max_results,
            sort_by="date",
        )
        
        return await self.search(query)
    
    def _parse_atom_response(self, xml_text: str) -> List[Paper]:
        """
        Parse arXiv Atom XML response into Paper objects.
        
        The arXiv API returns Atom 1.0 XML with custom arxiv namespace.
        """
        papers = []
        
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as e:
            logger.error(f"Failed to parse arXiv XML: {e}")
            return []
        
        # Find all entry elements
        for entry in root.findall("atom:entry", NAMESPACES):
            try:
                paper = self._parse_entry(entry)
                if paper:
                    papers.append(paper)
            except Exception as e:
                logger.warning(f"Failed to parse entry: {e}")
                continue
        
        return papers
    
    def _parse_entry(self, entry: ET.Element) -> Optional[Paper]:
        """Parse a single Atom entry into a Paper object."""
        
        # Get arxiv ID from id element
        id_elem = entry.find("atom:id", NAMESPACES)
        if id_elem is None or id_elem.text is None:
            return None
        
        arxiv_id = extract_arxiv_id(id_elem.text)
        if not arxiv_id:
            return None
        
        # Title
        title_elem = entry.find("atom:title", NAMESPACES)
        title = title_elem.text.strip() if title_elem is not None and title_elem.text else "Untitled"
        # Clean up title (remove newlines)
        title = re.sub(r"\s+", " ", title)
        
        # Abstract
        summary_elem = entry.find("atom:summary", NAMESPACES)
        abstract = summary_elem.text.strip() if summary_elem is not None and summary_elem.text else ""
        abstract = re.sub(r"\s+", " ", abstract)
        
        # Authors
        authors = []
        for author_elem in entry.findall("atom:author", NAMESPACES):
            name_elem = author_elem.find("atom:name", NAMESPACES)
            if name_elem is not None and name_elem.text:
                affiliation_elem = author_elem.find("arxiv:affiliation", NAMESPACES)
                affiliation = affiliation_elem.text if affiliation_elem is not None else None
                authors.append(Author(
                    name=name_elem.text.strip(),
                    affiliation=affiliation,
                ))
        
        # Published date
        published_elem = entry.find("atom:published", NAMESPACES)
        published_date = None
        if published_elem is not None and published_elem.text:
            published_date = parse_date(published_elem.text)
        
        # Updated date
        updated_elem = entry.find("atom:updated", NAMESPACES)
        updated_date = None
        if updated_elem is not None and updated_elem.text:
            updated_date = parse_date(updated_elem.text)
        
        # Categories
        categories = []
        primary_category = None
        
        # Primary category
        primary_cat_elem = entry.find("arxiv:primary_category", NAMESPACES)
        if primary_cat_elem is not None:
            primary_category = primary_cat_elem.get("term")
            if primary_category:
                categories.append(primary_category)
        
        # All categories
        for cat_elem in entry.findall("atom:category", NAMESPACES):
            term = cat_elem.get("term")
            if term and term not in categories:
                categories.append(term)
        
        # Links (PDF, abstract page)
        pdf_url = None
        source_url = None
        
        for link_elem in entry.findall("atom:link", NAMESPACES):
            href = link_elem.get("href")
            link_type = link_elem.get("type", "")
            title = link_elem.get("title", "")
            
            if "pdf" in link_type or title == "pdf":
                pdf_url = href
            elif title == "abstract" or not pdf_url:
                source_url = href
        
        # If no PDF link found, construct it
        if not pdf_url:
            pdf_url = get_pdf_url_from_arxiv(arxiv_id)
        
        # DOI if present
        doi_elem = entry.find("arxiv:doi", NAMESPACES)
        doi = doi_elem.text if doi_elem is not None and doi_elem.text else None
        
        # Journal reference
        journal_elem = entry.find("arxiv:journal_ref", NAMESPACES)
        journal = journal_elem.text if journal_elem is not None and journal_elem.text else None
        
        # Comment (often contains page count)
        comment_elem = entry.find("arxiv:comment", NAMESPACES)
        comment = comment_elem.text if comment_elem is not None and comment_elem.text else None
        
        # Extract page count from comment if present
        page_count = None
        if comment:
            page_match = re.search(r"(\d+)\s*pages?", comment, re.IGNORECASE)
            if page_match:
                page_count = int(page_match.group(1))
        
        # Generate unique paper ID
        author_names = [a.name for a in authors]
        paper_id = generate_paper_id(title, author_names)
        
        # Build metadata
        metadata = PaperMetadata(
            arxiv_id=arxiv_id,
            doi=doi,
            published_date=published_date,
            updated_date=updated_date,
            categories=categories,
            primary_category=primary_category,
            journal=journal,
            pdf_url=pdf_url,
            source_url=source_url or f"https://arxiv.org/abs/{arxiv_id}",
            page_count=page_count,
            source=SourceType.ARXIV,
        )
        
        # Build paper
        paper = Paper(
            id=paper_id,
            title=title,
            abstract=abstract,
            authors=authors,
            metadata=metadata,
            status=PaperStatus.METADATA_FETCHED,
            harvested_at=datetime.utcnow(),
        )
        
        return paper
    
    async def search_by_category(
        self,
        categories: List[CategoryFilter],
        max_results: int = 100,
        days_back: int = 7,
    ) -> List[Paper]:
        """
        Search for papers in specific categories within a date range.
        
        This is optimized for daily paper monitoring.
        
        Args:
            categories: Categories to search
            max_results: Maximum papers per category
            days_back: Days to look back
            
        Returns:
            Deduplicated list of papers from all categories
        """
        all_papers: Dict[str, Paper] = {}
        
        for category in categories:
            try:
                papers = await self.get_category_feed(category, max_results)
                
                # Filter by date
                cutoff = datetime.utcnow() - timedelta(days=days_back)
                for paper in papers:
                    if paper.metadata.published_date and paper.metadata.published_date >= cutoff:
                        # Use paper ID for deduplication
                        if paper.id not in all_papers:
                            all_papers[paper.id] = paper
                
            except Exception as e:
                logger.error(f"Failed to fetch category {category}: {e}")
                continue
        
        logger.info(f"Found {len(all_papers)} unique papers across {len(categories)} categories")
        return list(all_papers.values())
