"""
📡 RSS Feed Client
==================

Client for aggregating papers from RSS feeds.

Features:
- Multi-feed aggregation
- Feed health monitoring
- Incremental updates (ETags)
- Corporate blog support
- arXiv category feeds

Configured feeds from READTHIS.txt:
- arXiv category feeds (cs.CV, cs.LG, cs.AI, etc.)
- HuggingFace Daily Papers
- NVIDIA, Meta, Google, Anthropic blogs
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Set
from pathlib import Path
import json

import aiohttp
import feedparser

from .base_client import BaseClient
from ..types import (
    Paper,
    PaperMetadata,
    Author,
    SourceType,
    SearchQuery,
    RSSFeedConfig,
    PaperStatus,
)
from ..config import SourceConfig, RateLimitConfig, DEFAULT_RSS_FEEDS
from ..utils import parse_date, extract_arxiv_id, generate_paper_id

logger = logging.getLogger(__name__)


class RSSClient(BaseClient):
    """
    Async client for aggregating papers from RSS feeds.
    
    This client monitors multiple RSS feeds for new papers,
    including arXiv category feeds and corporate research blogs.
    
    Usage:
        async with RSSClient() as client:
            # Fetch from all configured feeds
            papers = await client.fetch_all_feeds()
            
            # Fetch from specific feed
            papers = await client.fetch_feed("https://arxiv.org/rss/cs.AI")
            
            # Get papers from last 24 hours
            papers = await client.get_daily_papers()
    """
    
    source_type = SourceType.RSS_FEED
    
    def __init__(
        self,
        feeds: Optional[List[RSSFeedConfig]] = None,
        config: Optional[SourceConfig] = None,
        session: Optional[aiohttp.ClientSession] = None,
        state_file: Optional[Path] = None,
    ):
        """
        Initialize RSS client.
        
        Args:
            feeds: List of RSS feed configurations
            config: Source configuration
            session: Optional aiohttp session
            state_file: Path to save feed state (for incremental updates)
        """
        super().__init__(config, session)
        
        self.feeds = feeds or DEFAULT_RSS_FEEDS.copy()
        self.state_file = state_file
        
        # Feed state for incremental updates
        self._feed_state: Dict[str, Dict[str, Any]] = {}
        self._load_state()
    
    def _get_default_config(self) -> SourceConfig:
        """Get default RSS configuration."""
        return SourceConfig(
            source=SourceType.RSS_FEED,
            enabled=True,
            rate_limit=RateLimitConfig(
                min_delay_seconds=1.0,
                max_concurrent=5,
                max_retries=3,
            ),
            timeout_seconds=30,
        )
    
    def _load_state(self):
        """Load feed state from disk."""
        if self.state_file and self.state_file.exists():
            try:
                with open(self.state_file, "r") as f:
                    self._feed_state = json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load feed state: {e}")
                self._feed_state = {}
    
    def _save_state(self):
        """Save feed state to disk."""
        if self.state_file:
            try:
                self.state_file.parent.mkdir(parents=True, exist_ok=True)
                with open(self.state_file, "w") as f:
                    json.dump(self._feed_state, f, indent=2, default=str)
            except Exception as e:
                logger.warning(f"Failed to save feed state: {e}")
    
    async def fetch_feed(
        self,
        url: str,
        name: Optional[str] = None,
    ) -> List[Paper]:
        """
        Fetch papers from a single RSS feed.
        
        Args:
            url: RSS feed URL
            name: Optional feed name for logging
            
        Returns:
            List of Paper objects from the feed
        """
        await self.rate_limiter.acquire(self.source_type.value)
        
        session = await self._get_session()
        
        # Use ETag for incremental updates
        headers = {}
        feed_state = self._feed_state.get(url, {})
        if feed_state.get("etag"):
            headers["If-None-Match"] = feed_state["etag"]
        if feed_state.get("modified"):
            headers["If-Modified-Since"] = feed_state["modified"]
        
        try:
            async with session.get(url, headers=headers) as response:
                if response.status == 304:
                    # Not modified
                    logger.debug(f"Feed {name or url} not modified")
                    return []
                
                if response.status == 429:
                    self.rate_limiter.record_failure(self.source_type.value)
                    retry_after = int(response.headers.get("Retry-After", 60))
                    await asyncio.sleep(retry_after)
                    return await self.fetch_feed(url, name)
                
                response.raise_for_status()
                content = await response.text()
                self.rate_limiter.record_success(self.source_type.value)
                
                # Update state
                self._feed_state[url] = {
                    "etag": response.headers.get("ETag"),
                    "modified": response.headers.get("Last-Modified"),
                    "last_fetch": datetime.utcnow().isoformat(),
                }
                
        except Exception as e:
            self.rate_limiter.record_failure(self.source_type.value)
            logger.error(f"Failed to fetch feed {name or url}: {e}")
            return []
        
        # Parse feed
        feed = feedparser.parse(content)
        
        papers = []
        for entry in feed.entries:
            try:
                paper = self._parse_entry(entry, url)
                if paper:
                    papers.append(paper)
            except Exception as e:
                logger.debug(f"Failed to parse entry: {e}")
                continue
        
        logger.info(f"Fetched {len(papers)} papers from {name or url}")
        return papers
    
    async def fetch_all_feeds(
        self,
        enabled_only: bool = True,
    ) -> List[Paper]:
        """
        Fetch papers from all configured feeds.
        
        Args:
            enabled_only: Only fetch from enabled feeds
            
        Returns:
            Deduplicated list of papers from all feeds
        """
        all_papers: Dict[str, Paper] = {}
        
        feeds_to_fetch = [
            f for f in self.feeds
            if f.enabled or not enabled_only
        ]
        
        # Fetch all feeds concurrently with semaphore
        semaphore = asyncio.Semaphore(5)  # Max 5 concurrent fetches
        
        async def fetch_with_semaphore(feed: RSSFeedConfig):
            async with semaphore:
                return await self.fetch_feed(feed.url, feed.name)
        
        results = await asyncio.gather(
            *[fetch_with_semaphore(f) for f in feeds_to_fetch],
            return_exceptions=True
        )
        
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Failed to fetch {feeds_to_fetch[i].name}: {result}")
                continue
            
            for paper in result:
                if paper.id not in all_papers:
                    all_papers[paper.id] = paper
        
        self._save_state()
        
        logger.info(f"Fetched {len(all_papers)} unique papers from {len(feeds_to_fetch)} feeds")
        return list(all_papers.values())
    
    async def get_daily_papers(self) -> List[Paper]:
        """
        Get papers published in the last 24 hours.
        
        Returns:
            List of papers from the last day
        """
        all_papers = await self.fetch_all_feeds()
        
        cutoff = datetime.utcnow() - timedelta(hours=24)
        
        daily = [
            p for p in all_papers
            if p.metadata.published_date and p.metadata.published_date >= cutoff
        ]
        
        # Sort by date, newest first
        daily.sort(
            key=lambda p: p.metadata.published_date or datetime.min,
            reverse=True
        )
        
        return daily
    
    async def search(self, query: SearchQuery) -> List[Paper]:
        """
        Search papers from RSS feeds.
        
        Note: This searches cached/fetched papers, not a live search.
        
        Args:
            query: Search query
            
        Returns:
            Matching papers
        """
        all_papers = await self.fetch_all_feeds()
        
        if not query.text:
            return all_papers[:query.max_results]
        
        query_lower = query.text.lower()
        matching = []
        
        for paper in all_papers:
            text = f"{paper.title} {paper.abstract}".lower()
            if query_lower in text:
                matching.append(paper)
        
        return matching[:query.max_results]
    
    async def get_paper(self, paper_id: str) -> Optional[Paper]:
        """
        Get a paper by ID.
        
        Note: RSS client doesn't support direct lookup.
        This searches fetched papers.
        """
        all_papers = await self.fetch_all_feeds()
        
        for paper in all_papers:
            if paper.id == paper_id:
                return paper
            if paper.metadata.arxiv_id and paper_id in paper.metadata.arxiv_id:
                return paper
        
        return None
    
    async def get_recent_papers(
        self,
        days: int = 7,
        max_results: int = 100,
    ) -> List[Paper]:
        """
        Get papers from the last N days.
        
        Args:
            days: Days to look back
            max_results: Maximum results
            
        Returns:
            Recent papers
        """
        all_papers = await self.fetch_all_feeds()
        
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        recent = [
            p for p in all_papers
            if p.metadata.published_date and p.metadata.published_date >= cutoff
        ]
        
        recent.sort(
            key=lambda p: p.metadata.published_date or datetime.min,
            reverse=True
        )
        
        return recent[:max_results]
    
    async def get_category_papers(
        self,
        category: str,
        days: int = 7,
    ) -> List[Paper]:
        """
        Get papers from a specific category.
        
        Args:
            category: arXiv category (e.g., "cs.AI")
            days: Days to look back
            
        Returns:
            Papers from the category
        """
        # Find feed for this category
        feed_url = None
        for feed in self.feeds:
            if feed.category and feed.category.value == category:
                feed_url = feed.url
                break
        
        if not feed_url:
            # Try to construct arXiv RSS URL
            feed_url = f"https://arxiv.org/rss/{category}"
        
        papers = await self.fetch_feed(feed_url, category)
        
        cutoff = datetime.utcnow() - timedelta(days=days)
        return [
            p for p in papers
            if not p.metadata.published_date or p.metadata.published_date >= cutoff
        ]
    
    def add_feed(self, feed: RSSFeedConfig):
        """Add a new RSS feed to monitor."""
        self.feeds.append(feed)
        logger.info(f"Added RSS feed: {feed.name}")
    
    def remove_feed(self, url: str):
        """Remove a feed by URL."""
        self.feeds = [f for f in self.feeds if f.url != url]
        if url in self._feed_state:
            del self._feed_state[url]
    
    def enable_feed(self, url: str, enabled: bool = True):
        """Enable or disable a feed."""
        for feed in self.feeds:
            if feed.url == url:
                feed.enabled = enabled
                break
    
    def get_feed_stats(self) -> Dict[str, Any]:
        """Get statistics about feeds."""
        return {
            "total_feeds": len(self.feeds),
            "enabled_feeds": len([f for f in self.feeds if f.enabled]),
            "feed_state": {
                url: {
                    "last_fetch": state.get("last_fetch"),
                    "has_etag": bool(state.get("etag")),
                }
                for url, state in self._feed_state.items()
            },
        }
    
    def _parse_entry(
        self,
        entry: Dict[str, Any],
        feed_url: str,
    ) -> Optional[Paper]:
        """Parse a single RSS entry into a Paper object."""
        
        title = entry.get("title", "").strip()
        if not title:
            return None
        
        # Clean title (remove newlines, extra spaces)
        title = " ".join(title.split())
        
        # Link
        link = entry.get("link", "")
        
        # Extract arXiv ID if present
        arxiv_id = extract_arxiv_id(link)
        
        # Summary/abstract
        abstract = entry.get("summary", "") or entry.get("description", "")
        abstract = abstract.strip()
        
        # Clean HTML from abstract
        if "<" in abstract:
            try:
                from bs4 import BeautifulSoup
                abstract = BeautifulSoup(abstract, "html.parser").get_text().strip()
            except:
                import re
                abstract = re.sub(r"<[^>]+>", "", abstract)
        
        # Published date
        published_date = None
        if entry.get("published_parsed"):
            try:
                published_date = datetime(*entry.published_parsed[:6])
            except:
                pass
        elif entry.get("published"):
            published_date = parse_date(entry["published"])
        elif entry.get("updated_parsed"):
            try:
                published_date = datetime(*entry.updated_parsed[:6])
            except:
                pass
        
        # Authors
        authors = []
        if entry.get("authors"):
            for author in entry["authors"]:
                name = author.get("name", "").strip()
                if name:
                    authors.append(Author(name=name))
        elif entry.get("author"):
            authors.append(Author(name=entry["author"]))
        elif entry.get("author_detail"):
            name = entry["author_detail"].get("name", "").strip()
            if name:
                authors.append(Author(name=name))
        
        # Categories/tags
        categories = []
        for tag in entry.get("tags", []):
            term = tag.get("term", "")
            if term:
                categories.append(term)
        
        # Determine source
        source = SourceType.RSS_FEED
        if "arxiv.org" in feed_url:
            source = SourceType.ARXIV
        elif "huggingface.co" in feed_url:
            source = SourceType.HUGGINGFACE
        
        # Generate internal ID
        author_names = [a.name for a in authors]
        internal_id = generate_paper_id(title, author_names)
        
        # Build metadata
        metadata = PaperMetadata(
            arxiv_id=arxiv_id,
            published_date=published_date,
            categories=categories,
            source=source,
            source_url=link,
        )
        
        if arxiv_id:
            metadata.pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        
        paper = Paper(
            id=internal_id,
            title=title,
            abstract=abstract,
            authors=authors,
            metadata=metadata,
            status=PaperStatus.DISCOVERED,
            harvested_at=datetime.utcnow(),
        )
        
        return paper
