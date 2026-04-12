from __future__ import annotations
import logging
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
import aiohttp
from .types import Paper, SearchQuery, SourceType
from .config import SourceConfig
from .utils import RateLimiter, SimpleCache

logger = logging.getLogger(__name__)

class BaseClient(ABC):
    source_type: SourceType = SourceType.ARXIV
    
    def __init__(self, config: Optional[SourceConfig] = None, session: Optional[aiohttp.ClientSession] = None):
        self.config = config or self._get_default_config()
        self._session = session
        self._owns_session = session is None
        self.rate_limiter = RateLimiter(
            min_delay=self.config.rate_limit.min_delay_seconds,
            max_concurrent=self.config.rate_limit.max_concurrent
        )
        self._cache = SimpleCache()
        logger.info(f"Initialized {self.__class__.__name__} for {self.source_type.value}")

    @abstractmethod
    def _get_default_config(self) -> SourceConfig: pass

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={"User-Agent": "RPE-Discovery/1.0"},
                timeout=aiohttp.ClientTimeout(total=self.config.timeout_seconds)
            )
            self._owns_session = True
        return self._session

    async def close(self):
        if self._owns_session and self._session and not self._session.closed:
            await self._session.close()

    async def __aenter__(self): return self
    async def __aexit__(self, exc_type, exc_val, exc_tb): await self.close()

    @abstractmethod
    async def search(self, query: SearchQuery) -> List[Paper]: pass

    @abstractmethod
    async def get_paper(self, paper_id: str) -> Optional[Paper]: pass

    async def download_pdf(self, paper: Paper, output_path: str) -> Optional[str]:
        if not paper.metadata.pdf_url: return None
        await self.rate_limiter.acquire(self.source_type.value)
        session = await self._get_session()
        try:
            async with session.get(paper.metadata.pdf_url) as resp:
                resp.raise_for_status()
                with open(output_path, 'wb') as f:
                    async for chunk in resp.content.iter_chunked(8192):
                        f.write(chunk)
                return output_path
        except Exception as e:
            logger.error(f"Failed to download PDF: {e}")
            return None
