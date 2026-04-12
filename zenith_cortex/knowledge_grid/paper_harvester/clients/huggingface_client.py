"""
🤗 HuggingFace Papers Client
============================

Client for fetching papers from HuggingFace Daily Papers.

Features:
- Daily papers feed via RSS
- Direct web scraping for additional metadata
- Model/dataset linking
- Integration with arXiv for full paper details

Note: HuggingFace curates papers daily from arXiv and adds HF-specific
metadata like linked models and datasets.
"""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from urllib.parse import urljoin

import aiohttp
from bs4 import BeautifulSoup
import feedparser

from .base_client import BaseClient
from ..types import (
    Paper,
    PaperMetadata,
    Author,
    SourceType,
    SearchQuery,
    PaperStatus,
)
from ..config import SourceConfig, get_huggingface_config
from ..utils import parse_date, extract_arxiv_id, generate_paper_id

logger = logging.getLogger(__name__)


class HuggingFaceClient(BaseClient):
    """
    Client for HuggingFace Daily Papers.
    
    HuggingFace maintains a curated daily feed of notable ML papers,
    often with linked models and datasets. This client fetches papers
    from both the RSS feed and web scraping.
    
    Usage:
        async with HuggingFaceClient() as client:
            # Get daily papers
            papers = await client.get_daily_papers()
            
            # Search for papers
            papers = await client.search(SearchQuery(text="vision transformer"))
            
            # Get trending papers
            trending = await client.get_trending_papers(days=7)
    """
    
    source_type = SourceType.HUGGINGFACE
    
    RSS_URL = "https://huggingface.co/papers/rss"
    BASE_URL = "https://huggingface.co"
    PAPERS_URL = "https://huggingface.co/papers"
    
    def __init__(
        self,
        config: Optional[SourceConfig] = None,
        session: Optional[aiohttp.ClientSession] = None,
    ):
        super().__init__(config, session)
    
    def _get_default_config(self) -> SourceConfig:
        """Get default HuggingFace configuration."""
        return get_huggingface_config()
    
    async def get_daily_papers(
        self,
        date: Optional[datetime] = None,
    ) -> List[Paper]:
        """
        Get papers from HuggingFace Daily Papers for a specific date.
        
        Args:
            date: Date to fetch papers for (default: today)
            
        Returns:
            List of Paper objects
        """
        if date is None:
            date = datetime.utcnow()
        
        date_str = date.strftime("%Y-%m-%d")
        url = f"{self.PAPERS_URL}?date={date_str}"
        
        await self.rate_limiter.acquire(self.source_type.value)
        
        session = await self._get_session()
        
        try:
            async with session.get(url) as response:
                response.raise_for_status()
                html = await response.text()
                self.rate_limiter.record_success(self.source_type.value)
                
        except Exception as e:
            self.rate_limiter.record_failure(self.source_type.value)
            logger.error(f"Failed to fetch HuggingFace daily papers: {e}")
            return []
        
        return self._parse_papers_page(html, date)
    
    async def get_papers_from_rss(self) -> List[Paper]:
        """
        Fetch papers from HuggingFace RSS feed.
        
        This is a lightweight way to get the latest papers.
        
        Returns:
            List of Paper objects from RSS feed
        """
        await self.rate_limiter.acquire(self.source_type.value)
        
        session = await self._get_session()
        
        try:
            async with session.get(self.RSS_URL) as response:
                response.raise_for_status()
                xml_text = await response.text()
                self.rate_limiter.record_success(self.source_type.value)
                
        except Exception as e:
            self.rate_limiter.record_failure(self.source_type.value)
            logger.error(f"Failed to fetch HuggingFace RSS: {e}")
            return []
        
        # Parse RSS feed
        feed = feedparser.parse(xml_text)
        papers = []
        
        for entry in feed.entries:
            try:
                paper = self._parse_rss_entry(entry)
                if paper:
                    papers.append(paper)
            except Exception as e:
                logger.warning(f"Failed to parse RSS entry: {e}")
                continue
        
        logger.info(f"Fetched {len(papers)} papers from HuggingFace RSS")
        return papers
    
    async def search(self, query: SearchQuery) -> List[Paper]:
        """
        Search HuggingFace papers.
        
        Note: HuggingFace doesn't have a public search API,
        so we search through cached daily papers.
        
        For more comprehensive search, use arXiv client directly.
        
        Args:
            query: Search query
            
        Returns:
            List of matching Paper objects
        """
        # Fetch recent papers from RSS
        papers = await self.get_papers_from_rss()
        
        if not query.text:
            return papers[:query.max_results]
        
        # Filter by query text
        query_lower = query.text.lower()
        matching = []
        
        for paper in papers:
            # Search in title and abstract
            if (query_lower in paper.title.lower() or 
                query_lower in paper.abstract.lower()):
                matching.append(paper)
        
        return matching[:query.max_results]
    
    async def get_paper(self, paper_id: str) -> Optional[Paper]:
        """
        Get a specific paper by ID or arXiv ID.
        
        Args:
            paper_id: Paper identifier or arXiv ID
            
        Returns:
            Paper object or None if not found
        """
        arxiv_id = extract_arxiv_id(paper_id) or paper_id
        
        # Try to get from HuggingFace papers page
        url = f"{self.PAPERS_URL}/{arxiv_id}"
        
        await self.rate_limiter.acquire(self.source_type.value)
        
        session = await self._get_session()
        
        try:
            async with session.get(url) as response:
                if response.status == 404:
                    return None
                response.raise_for_status()
                html = await response.text()
                self.rate_limiter.record_success(self.source_type.value)
                
        except Exception as e:
            self.rate_limiter.record_failure(self.source_type.value)
            logger.error(f"Failed to fetch paper {paper_id}: {e}")
            return None
        
        return self._parse_paper_page(html, arxiv_id)
    
    async def get_recent_papers(
        self,
        days: int = 7,
        max_results: int = 100,
    ) -> List[Paper]:
        """
        Get papers from the last N days.
        
        Args:
            days: Number of days to look back
            max_results: Maximum papers to return
            
        Returns:
            List of recent Paper objects
        """
        all_papers = []
        
        for i in range(days):
            date = datetime.utcnow() - timedelta(days=i)
            papers = await self.get_daily_papers(date)
            all_papers.extend(papers)
            
            if len(all_papers) >= max_results:
                break
            
            # Small delay between requests
            await asyncio.sleep(0.5)
        
        # Deduplicate by ID
        seen = set()
        unique_papers = []
        for paper in all_papers:
            if paper.id not in seen:
                seen.add(paper.id)
                unique_papers.append(paper)
        
        return unique_papers[:max_results]
    
    async def get_trending_papers(
        self,
        days: int = 7,
        min_upvotes: int = 10,
    ) -> List[Paper]:
        """
        Get trending papers based on HuggingFace upvotes.
        
        Args:
            days: Days to look back
            min_upvotes: Minimum upvotes threshold
            
        Returns:
            List of trending papers sorted by popularity
        """
        papers = await self.get_recent_papers(days=days, max_results=500)
        
        # Filter by upvotes and sort
        # Note: Upvotes are extracted during parsing if available
        trending = [p for p in papers if getattr(p, '_upvotes', 0) >= min_upvotes]
        trending.sort(key=lambda p: getattr(p, '_upvotes', 0), reverse=True)
        
        return trending
    
    async def get_papers_with_code(
        self,
        days: int = 7,
    ) -> List[Paper]:
        """
        Get recent papers that have associated code repositories.
        
        Args:
            days: Days to look back
            
        Returns:
            List of papers with code
        """
        papers = await self.get_recent_papers(days=days, max_results=500)
        return [p for p in papers if p.metadata.has_code]
    
    async def get_papers_with_models(
        self,
        days: int = 7,
    ) -> List[Paper]:
        """
        Get recent papers that have associated HuggingFace models.
        
        Args:
            days: Days to look back
            
        Returns:
            List of papers with HF models
        """
        papers = await self.get_recent_papers(days=days, max_results=500)
        return [p for p in papers if p.metadata.model_urls]
    
    def _parse_rss_entry(self, entry: Dict[str, Any]) -> Optional[Paper]:
        """Parse a single RSS feed entry into a Paper object."""
        
        title = entry.get("title", "").strip()
        if not title:
            return None
        
        # Link is typically to HuggingFace which links to arXiv
        link = entry.get("link", "")
        arxiv_id = extract_arxiv_id(link)
        
        # Summary/abstract
        abstract = entry.get("summary", "").strip()
        # Clean HTML if present
        if "<" in abstract:
            soup = BeautifulSoup(abstract, "html.parser")
            abstract = soup.get_text().strip()
        
        # Published date
        published = None
        if "published_parsed" in entry:
            try:
                published = datetime(*entry.published_parsed[:6])
            except:
                pass
        elif "published" in entry:
            published = parse_date(entry["published"])
        
        # Authors
        authors = []
        if "authors" in entry:
            for author in entry.authors:
                name = author.get("name", "").strip()
                if name:
                    authors.append(Author(name=name))
        elif "author" in entry:
            authors.append(Author(name=entry["author"]))
        
        # Generate paper ID
        author_names = [a.name for a in authors]
        paper_id = generate_paper_id(title, author_names)
        
        # Build metadata
        metadata = PaperMetadata(
            arxiv_id=arxiv_id,
            published_date=published,
            source=SourceType.HUGGINGFACE,
            source_url=link,
        )
        
        if arxiv_id:
            metadata.pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        
        paper = Paper(
            id=paper_id,
            title=title,
            abstract=abstract,
            authors=authors,
            metadata=metadata,
            status=PaperStatus.DISCOVERED,
            harvested_at=datetime.utcnow(),
        )
        
        return paper
    
    def _parse_papers_page(
        self,
        html: str,
        date: datetime,
    ) -> List[Paper]:
        """Parse the HuggingFace papers page HTML."""
        
        soup = BeautifulSoup(html, "html.parser")
        papers = []
        
        # Find paper cards/entries
        # HuggingFace uses Next.js, structure may vary
        article_elements = soup.find_all("article") or soup.find_all(class_="paper-card")
        
        for article in article_elements:
            try:
                paper = self._parse_paper_element(article, date)
                if paper:
                    papers.append(paper)
            except Exception as e:
                logger.debug(f"Failed to parse paper element: {e}")
                continue
        
        return papers
    
    def _parse_paper_element(
        self,
        element,
        date: datetime,
    ) -> Optional[Paper]:
        """Parse a single paper element from the page."""
        
        # Try to find title
        title_elem = (
            element.find("h3") or 
            element.find(class_="paper-title") or
            element.find("a", class_="paper-link")
        )
        
        if not title_elem:
            return None
        
        title = title_elem.get_text().strip()
        
        # Try to find link
        link = None
        link_elem = element.find("a", href=True)
        if link_elem:
            link = urljoin(self.BASE_URL, link_elem["href"])
        
        # Extract arXiv ID from link
        arxiv_id = None
        if link:
            arxiv_id = extract_arxiv_id(link)
        
        # Abstract might be in a summary element
        abstract = ""
        abstract_elem = element.find(class_="paper-abstract") or element.find("p")
        if abstract_elem:
            abstract = abstract_elem.get_text().strip()
        
        # Try to find upvotes
        upvotes = 0
        upvote_elem = element.find(class_="upvotes") or element.find(class_="votes")
        if upvote_elem:
            try:
                upvotes = int(re.search(r"\d+", upvote_elem.get_text()).group())
            except:
                pass
        
        # Authors
        authors = []
        author_elems = element.find_all(class_="author") or element.find_all("span", class_="author-name")
        for elem in author_elems:
            name = elem.get_text().strip()
            if name:
                authors.append(Author(name=name))
        
        # Check for code/model links
        has_code = False
        code_urls = []
        model_urls = []
        
        for a_tag in element.find_all("a", href=True):
            href = a_tag["href"]
            if "github.com" in href or "/code" in href:
                has_code = True
                code_urls.append(href)
            elif "/models/" in href or "huggingface.co/models" in href:
                model_urls.append(href)
        
        # Generate paper ID
        author_names = [a.name for a in authors]
        paper_id = generate_paper_id(title, author_names)
        
        # Build metadata
        metadata = PaperMetadata(
            arxiv_id=arxiv_id,
            published_date=date,
            source=SourceType.HUGGINGFACE,
            source_url=link,
            has_code=has_code,
            code_urls=code_urls,
            model_urls=model_urls,
        )
        
        if arxiv_id:
            metadata.pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        
        paper = Paper(
            id=paper_id,
            title=title,
            abstract=abstract,
            authors=authors,
            metadata=metadata,
            status=PaperStatus.DISCOVERED,
            harvested_at=datetime.utcnow(),
        )
        
        # Store upvotes as a private attribute for trending sort
        paper._upvotes = upvotes
        
        return paper
    
    def _parse_paper_page(
        self,
        html: str,
        arxiv_id: str,
    ) -> Optional[Paper]:
        """Parse a single paper page for detailed info."""
        
        soup = BeautifulSoup(html, "html.parser")
        
        # Find title
        title_elem = soup.find("h1") or soup.find(class_="paper-title")
        if not title_elem:
            return None
        
        title = title_elem.get_text().strip()
        
        # Abstract
        abstract = ""
        abstract_elem = soup.find(class_="paper-abstract") or soup.find("div", class_="abstract")
        if abstract_elem:
            abstract = abstract_elem.get_text().strip()
        
        # Authors
        authors = []
        author_container = soup.find(class_="authors") or soup.find(class_="paper-authors")
        if author_container:
            for elem in author_container.find_all("a"):
                name = elem.get_text().strip()
                if name:
                    authors.append(Author(name=name))
        
        # Code and model links
        has_code = False
        code_urls = []
        model_urls = []
        dataset_urls = []
        
        for section in soup.find_all("section"):
            heading = section.find(["h2", "h3"])
            if heading:
                heading_text = heading.get_text().lower()
                for a_tag in section.find_all("a", href=True):
                    href = a_tag["href"]
                    if "github.com" in href:
                        has_code = True
                        code_urls.append(href)
                    elif "/models/" in href:
                        model_urls.append(urljoin(self.BASE_URL, href))
                    elif "/datasets/" in href:
                        dataset_urls.append(urljoin(self.BASE_URL, href))
        
        author_names = [a.name for a in authors]
        paper_id = generate_paper_id(title, author_names)
        
        metadata = PaperMetadata(
            arxiv_id=arxiv_id,
            source=SourceType.HUGGINGFACE,
            source_url=f"{self.PAPERS_URL}/{arxiv_id}",
            pdf_url=f"https://arxiv.org/pdf/{arxiv_id}.pdf" if arxiv_id else None,
            has_code=has_code,
            code_urls=code_urls,
            model_urls=model_urls,
            dataset_urls=dataset_urls,
        )
        
        return Paper(
            id=paper_id,
            title=title,
            abstract=abstract,
            authors=authors,
            metadata=metadata,
            status=PaperStatus.METADATA_FETCHED,
            harvested_at=datetime.utcnow(),
        )
