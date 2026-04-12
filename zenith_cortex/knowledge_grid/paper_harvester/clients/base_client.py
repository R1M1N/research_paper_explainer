"""
🔌 Base Client for Paper Sources
=================================

Abstract base class that all source clients inherit from.
Provides common functionality for rate limiting, caching, and error handling.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any

import aiohttp

from ..types import (
    Paper,
    PaperMetadata,
    Author,
    SourceType,
    SearchQuery,
    HarvestResult,
)
from ..config import SourceConfig, RateLimitConfig
from ..utils import RateLimiter, SimpleCache

logger = logging.getLogger(__name__)


class BaseClient(ABC):
    """
    Abstract base class for paper source clients.
    
    All source-specific clients (ArxivClient, HuggingFaceClient, etc.)
    inherit from this class to get common functionality:
    
    - Rate limiting with exponential backoff
    - Response caching
    - Session management
    - Consistent error handling
    - Paper normalization
    """
    
    source_type: SourceType = SourceType.ARXIV
    
    def __init__(
        self,
        config: Optional[SourceConfig] = None,
        session: Optional[aiohttp.ClientSession] = None,
    ):
        """
        Initialize the client.
        
        Args:
            config: Source-specific configuration
            session: Optional aiohttp session (will be created if not provided)
        """
        self.config = config or self._get_default_config()
        self._session = session
        self._owns_session = session is None
        
        # Initialize rate limiter from config
        self.rate_limiter = RateLimiter(
            min_delay=self.config.rate_limit.min_delay_seconds,
            max_concurrent=self.config.rate_limit.max_concurrent,
            backoff_base=self.config.rate_limit.backoff_base,
            backoff_max=self.config.rate_limit.backoff_max_seconds,
            jitter=self.config.rate_limit.jitter_factor,
            daily_budget=self.config.rate_limit.daily_budget,
        )
        
        # Simple response cache
        self._cache = SimpleCache(ttl_seconds=3600)  # 1 hour default
        
        logger.info(f"Initialized {self.__class__.__name__} for {self.source_type.value}")
    
    @abstractmethod
    def _get_default_config(self) -> SourceConfig:
        """Get default configuration for this source."""
        pass
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            headers = {
                "User-Agent": "ZenithOS-PaperHarvester/1.0",
            }
            headers.update(self.config.custom_headers)
            
            self._session = aiohttp.ClientSession(
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=self.config.timeout_seconds),
            )
            self._owns_session = True
        return self._session
    
    async def close(self):
        """Close the client and release resources."""
        if self._owns_session and self._session and not self._session.closed:
            await self._session.close()
            logger.debug(f"Closed session for {self.__class__.__name__}")
    
    async def __aenter__(self):
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()
    
    async def _rate_limited_request(
        self,
        method: str,
        url: str,
        **kwargs,
    ) -> aiohttp.ClientResponse:
        """
        Make a rate-limited HTTP request.
        
        This wraps the request with:
        - Rate limit acquisition
        - Error tracking for backoff
        - Response status handling
        """
        await self.rate_limiter.acquire(self.source_type.value)
        
        session = await self._get_session()
        
        try:
            async with session.request(method, url, **kwargs) as response:
                if response.status == 429:
                    retry_after = int(response.headers.get("Retry-After", 60))
                    self.rate_limiter.record_failure(self.source_type.value)
                    logger.warning(f"Rate limited by {self.source_type.value}, retry after {retry_after}s")
                    raise Exception(f"Rate limited, retry after {retry_after}s")
                
                response.raise_for_status()
                self.rate_limiter.record_success(self.source_type.value)
                return response
                
        except Exception as e:
            self.rate_limiter.record_failure(self.source_type.value)
            raise
    
    @abstractmethod
    async def search(self, query: SearchQuery) -> List[Paper]:
        """
        Search for papers matching a query.
        
        Args:
            query: Structured search query
            
        Returns:
            List of Paper objects
        """
        pass
    
    @abstractmethod
    async def get_paper(self, paper_id: str) -> Optional[Paper]:
        """
        Get a specific paper by its source-specific ID.
        
        Args:
            paper_id: Paper identifier (arXiv ID, DOI, etc.)
            
        Returns:
            Paper object or None if not found
        """
        pass
    
    async def get_papers(self, paper_ids: List[str]) -> List[Paper]:
        """
        Batch get multiple papers by ID.
        
        Default implementation calls get_paper for each ID.
        Subclasses can override for more efficient batch fetching.
        
        Args:
            paper_ids: List of paper identifiers
            
        Returns:
            List of Paper objects (may contain None for not found)
        """
        papers = []
        for paper_id in paper_ids:
            try:
                paper = await self.get_paper(paper_id)
                if paper:
                    papers.append(paper)
            except Exception as e:
                logger.warning(f"Failed to get paper {paper_id}: {e}")
        return papers
    
    @abstractmethod
    async def get_recent_papers(
        self,
        days: int = 7,
        max_results: int = 100,
    ) -> List[Paper]:
        """
        Get papers published in the last N days.
        
        Args:
            days: Number of days to look back
            max_results: Maximum papers to return
            
        Returns:
            List of recent Paper objects
        """
        pass
    
    async def download_pdf(
        self,
        paper: Paper,
        output_path: str,
    ) -> Optional[str]:
        """
        Download PDF for a paper.
        
        Args:
            paper: Paper object with PDF URL
            output_path: Path to save PDF
            
        Returns:
            Path to downloaded PDF or None on failure
        """
        if not paper.metadata.pdf_url:
            logger.warning(f"No PDF URL for paper {paper.id}")
            return None
        
        await self.rate_limiter.acquire(self.source_type.value)
        
        session = await self._get_session()
        
        try:
            async with session.get(paper.metadata.pdf_url) as response:
                response.raise_for_status()
                
                with open(output_path, 'wb') as f:
                    async for chunk in response.content.iter_chunked(8192):
                        f.write(chunk)
                
                self.rate_limiter.record_success(self.source_type.value)
                logger.info(f"Downloaded PDF to {output_path}")
                return output_path
                
        except Exception as e:
            self.rate_limiter.record_failure(self.source_type.value)
            logger.error(f"Failed to download PDF: {e}")
            return None
    
    def _normalize_paper(self, raw_data: Dict[str, Any]) -> Paper:
        """
        Normalize raw API response to Paper object.
        
        This base implementation should be overridden by subclasses
        to handle source-specific data formats.
        """
        raise NotImplementedError("Subclasses must implement _normalize_paper")
    
    def is_enabled(self) -> bool:
        """Check if this client is enabled in config."""
        return self.config.enabled
