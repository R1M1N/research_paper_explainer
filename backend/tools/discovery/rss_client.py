"""
📡 RSS Feed Client
==================

Client for aggregating papers from RSS feeds, adapted from ZenithOS for RPE.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
import feedparser

from .base_client import BaseClient
from .types import (
    Paper,
    PaperMetadata,
    Author,
    SourceType,
    SearchQuery,
    RSSFeedConfig,
    PaperStatus,
)
from .config import SourceConfig, DEFAULT_RSS_FEEDS
from .utils import parse_date, extract_arxiv_id, generate_paper_id

logger = logging.getLogger(__name__)

class RSSClient(BaseClient):
    """
    Async client for aggregating papers from RSS feeds.
    """
    
    source_type = SourceType.RSS_FEED
    
    def __init__(
        self,
        feeds: Optional[List[RSSFeedConfig]] = None,
        config: Optional[SourceConfig] = None,
        session: Optional[aiohttp.ClientSession] = None,
    ):
        super().__init__(config, session)
        self.feeds = feeds or DEFAULT_RSS_FEEDS
    
    async def fetch_feed(self, url: str, name: Optional[str] = None) -> List[Paper]:
        await self.rate_limiter.acquire(self.source_type.value)
        session = await self._get_session()
        
        try:
            async with session.get(url) as response:
                response.raise_for_status()
                content = await response.text()
                self.rate_limiter.record_success(self.source_type.value)
        except Exception as e:
            self.rate_limiter.record_failure(self.source_type.value)
            logger.error(f"Failed to fetch feed {name or url}: {e}")
            return []
        
        feed = feedparser.parse(content)
        papers = []
        for entry in feed.entries:
            try:
                paper = self._parse_entry(entry, url)
                if paper:
                    papers.append(paper)
            except Exception:
                continue
        return papers

    async def search(self, query: SearchQuery) -> List[Paper]:
        # Basic implementation: fetch all feeds and filter
        all_papers = []
        for feed in self.feeds:
            if feed.enabled:
                papers = await self.fetch_feed(feed.url, feed.name)
                all_papers.extend(papers)
        
        if not query.text:
            return all_papers[:query.max_results]
            
        q = query.text.lower()
        results = [p for p in all_papers if q in p.title.lower() or q in p.abstract.lower()]
        return results[:query.max_results]

    def _parse_entry(self, entry: Dict[str, Any], feed_url: str) -> Optional[Paper]:
        title = entry.get("title", "").strip()
        if not title: return None
        
        link = entry.get("link", "")
        arxiv_id = extract_arxiv_id(link)
        abstract = entry.get("summary", "") or entry.get("description", "")
        
        authors = []
        if entry.get("authors"):
            authors = [Author(name=a.get("name", "")) for a in entry["authors"] if a.get("name")]
            
        metadata = PaperMetadata(
            arxiv_id=arxiv_id,
            published_date=parse_date(entry.get("published")) if entry.get("published") else None,
            source=SourceType.RSS_FEED,
            source_url=link,
        )
        
        return Paper(
            id=generate_paper_id(title, [a.name for a in authors]),
            title=title,
            abstract=abstract,
            authors=authors,
            metadata=metadata,
            status=PaperStatus.DISCOVERED,
        )
