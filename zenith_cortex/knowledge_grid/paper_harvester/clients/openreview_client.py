"""
🏛️ OpenReview Client
=====================

Client for the OpenReview API.

Features:
- Conference paper access (NeurIPS, ICLR, ICML)
- Paper reviews and decisions
- Venue-specific filtering
- Batch download support

API Reference: https://api.openreview.net/
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any
from urllib.parse import urlencode, quote

import aiohttp

from .base_client import BaseClient
from ..types import (
    Paper,
    PaperMetadata,
    Author,
    SourceType,
    SearchQuery,
    ConferenceType,
    PaperStatus,
)
from ..config import SourceConfig, get_openreview_config
from ..utils import parse_date, extract_arxiv_id, generate_paper_id

logger = logging.getLogger(__name__)


# Venue IDs for major conferences
VENUE_IDS = {
    ConferenceType.NEURIPS: {
        2024: "NeurIPS.cc/2024/Conference",
        2025: "NeurIPS.cc/2025/Conference",
    },
    ConferenceType.ICLR: {
        2024: "ICLR.cc/2024/Conference",
        2025: "ICLR.cc/2025/Conference",
    },
    ConferenceType.ICML: {
        2024: "ICML.cc/2024/Conference",
        2025: "ICML.cc/2025/Conference",
    },
}


class OpenReviewClient(BaseClient):
    """
    Async client for OpenReview API.
    
    OpenReview hosts papers from major ML conferences with
    full reviews and decision information.
    
    Usage:
        async with OpenReviewClient() as client:
            # Get accepted papers from a conference
            papers = await client.get_conference_papers(
                ConferenceType.ICLR,
                year=2025,
                decision="accept"
            )
            
            # Search papers
            papers = await client.search(SearchQuery(text="transformer"))
            
            # Get paper with reviews
            paper, reviews = await client.get_paper_with_reviews(paper_id)
    """
    
    source_type = SourceType.OPENREVIEW
    
    BASE_URL = "https://api2.openreview.net"
    
    def __init__(
        self,
        config: Optional[SourceConfig] = None,
        session: Optional[aiohttp.ClientSession] = None,
    ):
        super().__init__(config, session)
        self.base_url = self.config.base_url or self.BASE_URL
    
    def _get_default_config(self) -> SourceConfig:
        """Get default OpenReview configuration."""
        return get_openreview_config()
    
    async def _make_request(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Make a rate-limited request to the API."""
        
        await self.rate_limiter.acquire(self.source_type.value)
        
        session = await self._get_session()
        
        url = f"{self.base_url}/{endpoint}"
        if params:
            # Filter out None values
            params = {k: v for k, v in params.items() if v is not None}
            url = f"{url}?{urlencode(params)}"
        
        try:
            async with session.get(url) as response:
                if response.status == 429:
                    retry_after = int(response.headers.get("Retry-After", 60))
                    self.rate_limiter.record_failure(self.source_type.value)
                    await asyncio.sleep(retry_after)
                    return await self._make_request(endpoint, params)
                
                if response.status == 404:
                    return {}
                
                response.raise_for_status()
                self.rate_limiter.record_success(self.source_type.value)
                return await response.json()
                
        except Exception as e:
            self.rate_limiter.record_failure(self.source_type.value)
            logger.error(f"OpenReview request failed: {e}")
            raise
    
    def _get_venue_id(
        self,
        conference: ConferenceType,
        year: int,
    ) -> Optional[str]:
        """Get OpenReview venue ID for a conference and year."""
        if conference in VENUE_IDS:
            return VENUE_IDS[conference].get(year)
        return None
    
    async def search(self, query: SearchQuery) -> List[Paper]:
        """
        Search for papers across OpenReview.
        
        Args:
            query: Search query
            
        Returns:
            List of Paper objects
        """
        params = {
            "term": query.text,
            "limit": min(query.max_results, 200),
            "offset": 0,
            "type": "notes",  # Papers are "notes" in OpenReview
        }
        
        data = await self._make_request("notes/search", params)
        
        papers = []
        for item in data.get("notes", []):
            try:
                paper = self._parse_note(item)
                if paper:
                    papers.append(paper)
            except Exception as e:
                logger.debug(f"Failed to parse note: {e}")
                continue
        
        return papers[:query.max_results]
    
    async def get_paper(self, paper_id: str) -> Optional[Paper]:
        """
        Get a paper by OpenReview ID.
        
        Args:
            paper_id: OpenReview note ID
            
        Returns:
            Paper object or None
        """
        data = await self._make_request(f"notes/{quote(paper_id)}")
        
        if not data:
            return None
        
        return self._parse_note(data)
    
    async def get_recent_papers(
        self,
        days: int = 7,
        max_results: int = 100,
    ) -> List[Paper]:
        """
        Get recently submitted papers.
        
        Args:
            days: Days to look back
            max_results: Maximum results
            
        Returns:
            List of recent papers
        """
        # OpenReview doesn't have great date filtering
        # We'll get recent submissions from current conferences
        current_year = datetime.utcnow().year
        
        all_papers = []
        
        for conference in [ConferenceType.NEURIPS, ConferenceType.ICLR, ConferenceType.ICML]:
            try:
                papers = await self.get_conference_papers(
                    conference,
                    year=current_year,
                    max_results=max_results // 3,
                )
                all_papers.extend(papers)
            except Exception as e:
                logger.debug(f"Failed to get {conference} papers: {e}")
                continue
        
        # Deduplicate
        seen = set()
        unique = []
        for paper in all_papers:
            if paper.id not in seen:
                seen.add(paper.id)
                unique.append(paper)
        
        return unique[:max_results]
    
    async def get_conference_papers(
        self,
        conference: ConferenceType,
        year: int,
        decision: Optional[str] = None,
        max_results: int = 200,
    ) -> List[Paper]:
        """
        Get papers from a specific conference.
        
        Args:
            conference: Conference type
            year: Conference year
            decision: Filter by decision ("accept", "oral", "spotlight", "poster", "reject")
            max_results: Maximum papers to return
            
        Returns:
            List of Paper objects
        """
        venue_id = self._get_venue_id(conference, year)
        if not venue_id:
            logger.warning(f"No venue ID for {conference} {year}")
            return []
        
        params = {
            "invitation": f"{venue_id}/-/Submission",
            "limit": min(max_results, 200),
            "offset": 0,
        }
        
        # Add decision filter if specified
        if decision:
            # Decision-based filtering is venue-specific
            params["content.venue"] = f"{venue_id}/{decision.capitalize()}"
        
        all_papers = []
        
        while len(all_papers) < max_results:
            data = await self._make_request("notes", params)
            notes = data.get("notes", [])
            
            if not notes:
                break
            
            for note in notes:
                try:
                    paper = self._parse_note(note)
                    if paper:
                        paper.metadata.conference = f"{conference.value} {year}"
                        all_papers.append(paper)
                except Exception as e:
                    logger.debug(f"Failed to parse note: {e}")
                    continue
            
            params["offset"] = params.get("offset", 0) + len(notes)
            
            # Safety limit
            if params["offset"] >= 1000:
                break
        
        return all_papers[:max_results]
    
    async def get_paper_reviews(
        self,
        paper_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Get reviews for a paper.
        
        Args:
            paper_id: OpenReview note ID
            
        Returns:
            List of review dictionaries
        """
        params = {
            "forum": paper_id,
            "type": "review",
        }
        
        data = await self._make_request("notes", params)
        return data.get("notes", [])
    
    async def get_paper_with_reviews(
        self,
        paper_id: str,
    ) -> tuple[Optional[Paper], List[Dict[str, Any]]]:
        """
        Get a paper along with its reviews.
        
        Args:
            paper_id: OpenReview note ID
            
        Returns:
            Tuple of (Paper, reviews list)
        """
        paper = await self.get_paper(paper_id)
        reviews = await self.get_paper_reviews(paper_id) if paper else []
        return paper, reviews
    
    async def get_accepted_papers(
        self,
        conference: ConferenceType,
        year: int,
        tier: Optional[str] = None,
        max_results: int = 500,
    ) -> List[Paper]:
        """
        Get accepted papers from a conference.
        
        Args:
            conference: Conference type
            year: Conference year
            tier: Acceptance tier ("oral", "spotlight", "poster")
            max_results: Maximum papers
            
        Returns:
            List of accepted papers
        """
        return await self.get_conference_papers(
            conference,
            year,
            decision=tier or "accept",
            max_results=max_results,
        )
    
    async def get_oral_papers(
        self,
        conference: ConferenceType,
        year: int,
    ) -> List[Paper]:
        """
        Get oral presentation papers from a conference.
        
        Args:
            conference: Conference type
            year: Conference year
            
        Returns:
            List of oral papers
        """
        return await self.get_conference_papers(
            conference,
            year,
            decision="oral",
            max_results=100,
        )
    
    async def get_spotlight_papers(
        self,
        conference: ConferenceType,
        year: int,
    ) -> List[Paper]:
        """
        Get spotlight papers from a conference.
        
        Args:
            conference: Conference type
            year: Conference year
            
        Returns:
            List of spotlight papers
        """
        return await self.get_conference_papers(
            conference,
            year,
            decision="spotlight",
            max_results=200,
        )
    
    async def search_by_keyword(
        self,
        keywords: List[str],
        conference: Optional[ConferenceType] = None,
        year: Optional[int] = None,
        max_results: int = 100,
    ) -> List[Paper]:
        """
        Search papers by keywords.
        
        Args:
            keywords: List of keywords to search
            conference: Optional conference filter
            year: Optional year filter
            max_results: Maximum results
            
        Returns:
            List of matching papers
        """
        # Build query from keywords
        query_text = " ".join(keywords)
        
        if conference and year:
            # Search within conference
            papers = await self.get_conference_papers(
                conference,
                year,
                max_results=max_results * 2,
            )
            
            # Filter by keywords
            matching = []
            for paper in papers:
                text = f"{paper.title} {paper.abstract}".lower()
                if any(kw.lower() in text for kw in keywords):
                    matching.append(paper)
            
            return matching[:max_results]
        else:
            # General search
            return await self.search(SearchQuery(
                text=query_text,
                max_results=max_results,
            ))
    
    def _parse_note(self, data: Dict[str, Any]) -> Optional[Paper]:
        """Parse OpenReview note into Paper object."""
        
        note_id = data.get("id")
        if not note_id:
            return None
        
        content = data.get("content", {})
        
        # Title - can be nested dict or string
        title = content.get("title")
        if isinstance(title, dict):
            title = title.get("value", "")
        if not title:
            return None
        
        # Abstract
        abstract = content.get("abstract")
        if isinstance(abstract, dict):
            abstract = abstract.get("value", "")
        abstract = abstract or ""
        
        # Authors
        authors = []
        author_data = content.get("authors")
        if isinstance(author_data, dict):
            author_data = author_data.get("value", [])
        if author_data:
            for name in author_data:
                if isinstance(name, str):
                    authors.append(Author(name=name))
        
        # PDF URL
        pdf_url = None
        pdf_data = content.get("pdf")
        if isinstance(pdf_data, dict):
            pdf_url = pdf_data.get("value")
        elif isinstance(pdf_data, str):
            pdf_url = pdf_data
        
        if pdf_url and not pdf_url.startswith("http"):
            pdf_url = f"https://openreview.net{pdf_url}"
        
        # Keywords
        keywords = content.get("keywords")
        if isinstance(keywords, dict):
            keywords = keywords.get("value", [])
        keywords = keywords or []
        
        # Venue/Conference
        venue = content.get("venue")
        if isinstance(venue, dict):
            venue = venue.get("value")
        
        # Decision
        decision = content.get("decision")
        if isinstance(decision, dict):
            decision = decision.get("value")
        
        # Creation date
        created_date = None
        if data.get("cdate"):
            # cdate is in milliseconds
            created_date = datetime.fromtimestamp(data["cdate"] / 1000)
        
        # Generate internal ID
        author_names = [a.name for a in authors]
        internal_id = generate_paper_id(title, author_names)
        
        # Build metadata
        metadata = PaperMetadata(
            openreview_id=note_id,
            published_date=created_date,
            venue=venue,
            keywords=keywords if isinstance(keywords, list) else [],
            pdf_url=pdf_url,
            source=SourceType.OPENREVIEW,
            source_url=f"https://openreview.net/forum?id={note_id}",
        )
        
        paper = Paper(
            id=internal_id,
            title=title,
            abstract=abstract,
            authors=authors,
            metadata=metadata,
            status=PaperStatus.METADATA_FETCHED,
            harvested_at=datetime.utcnow(),
        )
        
        # Store decision as private attribute
        if decision:
            paper._decision = decision
        
        return paper
