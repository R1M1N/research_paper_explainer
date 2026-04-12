"""
📄 Papers With Code Client
==========================

Client for the Papers With Code API, adapted from ZenithOS for RPE.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from urllib.parse import urlencode

import aiohttp

from .base_client import BaseClient
from .types import (
    Paper,
    PaperMetadata,
    Author,
    SourceType,
    SearchQuery,
    PaperStatus,
)
from .config import SourceConfig, get_papers_with_code_config
from .utils import parse_date, extract_arxiv_id, generate_paper_id

logger = logging.getLogger(__name__)

class PapersWithCodeClient(BaseClient):
    """
    Async client for Papers With Code API.
    """
    
    source_type = SourceType.PAPERS_WITH_CODE
    BASE_URL = "https://paperswithcode.com/api/v1"
    
    def __init__(
        self,
        config: Optional[SourceConfig] = None,
        session: Optional[aiohttp.ClientSession] = None,
    ):
        super().__init__(config, session)
        self.base_url = self.config.base_url or self.BASE_URL
    
    def _get_default_config(self) -> SourceConfig:
        return get_papers_with_code_config()
    
    async def _make_request(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        await self.rate_limiter.acquire(self.source_type.value)
        session = await self._get_session()
        
        url = f"{self.base_url}/{endpoint}"
        if params:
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
            logger.error(f"Papers With Code request failed: {e}")
            raise
    
    async def search(self, query: SearchQuery) -> List[Paper]:
        params = {
            "q": query.text,
            "page": 1,
            "items_per_page": min(query.max_results, 50),
        }
        
        data = await self._make_request("papers/", params)
        papers = []
        for item in data.get("results", []):
            try:
                paper = self._parse_paper(item)
                if paper:
                    papers.append(paper)
            except Exception:
                continue
        
        return papers[:query.max_results]

    def _parse_paper(self, data: Dict[str, Any]) -> Optional[Paper]:
        title = data.get("title", "")
        if not title: return None
        
        authors = [Author(name=n.strip()) for n in data.get("authors", "").split(",") if n.strip()]
        author_names = [a.name for a in authors]
        
        pwc_id = data.get("id")
        arxiv_id = extract_arxiv_id(data.get("url_abs", ""))
        
        metadata = PaperMetadata(
            arxiv_id=arxiv_id,
            pwc_id=str(pwc_id) if pwc_id else None,
            published_date=parse_date(data.get("published")) if data.get("published") else None,
            has_code=bool(data.get("repository_count", 0) > 0),
            source=SourceType.PAPERS_WITH_CODE,
            source_url=data.get("paper_url") or f"https://paperswithcode.com/paper/{pwc_id}",
        )
        
        return Paper(
            id=generate_paper_id(title, author_names),
            title=title,
            abstract=data.get("abstract", ""),
            authors=authors,
            metadata=metadata,
            status=PaperStatus.METADATA_FETCHED,
        )
