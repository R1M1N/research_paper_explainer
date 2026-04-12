from __future__ import annotations
import logging
from typing import List, Optional, Dict, Any
from urllib.parse import urlencode, quote
import aiohttp
from .base_client import BaseClient
from .types import Paper, PaperMetadata, Author, SourceType, SearchQuery, PaperStatus
from .config import SourceConfig, get_semantic_scholar_config
from .utils import parse_date, generate_paper_id

logger = logging.getLogger(__name__)

class SemanticScholarClient(BaseClient):
    source_type = SourceType.SEMANTIC_SCHOLAR
    BASE_URL = "https://api.semanticscholar.org/graph/v1"
    
    PAPER_FIELDS = [
        "paperId", "externalIds", "title", "abstract", "venue", "year",
        "referenceCount", "citationCount", "influentialCitationCount",
        "isOpenAccess", "openAccessPdf", "authors", "publicationDate"
    ]
    
    CITATION_FIELDS = [
        "paperId", "title", "year", "citationCount", "isInfluential"
    ]

    def __init__(self, config: Optional[SourceConfig] = None, session: Optional[aiohttp.ClientSession] = None):
        super().__init__(config, session)
        self.base_url = self.config.base_url or self.BASE_URL

    def _get_default_config(self) -> SourceConfig:
        return get_semantic_scholar_config()

    async def search(self, query: SearchQuery) -> List[Paper]:
        params = {
            "query": query.text,
            "limit": min(query.max_results, 100),
            "fields": ",".join(self.PAPER_FIELDS),
        }
        data = await self._make_request("paper/search", params)
        papers = []
        for item in data.get("data", []):
            paper = self._parse_paper(item)
            if paper: papers.append(paper)
        return papers

    async def get_paper(self, paper_id: str) -> Optional[Paper]:
        params = {"fields": ",".join(self.PAPER_FIELDS)}
        data = await self._make_request(f"paper/{quote(paper_id)}", params)
        return self._parse_paper(data) if data else None

    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        await self.rate_limiter.acquire(self.source_type.value)
        session = await self._get_session()
        url = f"{self.base_url}/{endpoint}"
        if params: url = f"{url}?{urlencode(params)}"
        try:
            async with session.get(url) as response:
                if response.status == 429:
                    import asyncio
                    await asyncio.sleep(60)
                    return await self._make_request(endpoint, params)
                response.raise_for_status()
                return await response.json()
        except Exception as e:
            logger.error(f"Semantic Scholar request failed: {e}")
            return {}

    def _parse_paper(self, data: Dict[str, Any]) -> Optional[Paper]:
        s2_id = data.get("paperId")
        if not s2_id: return None
        title = data.get("title", "Untitled")
        authors = [Author(name=a.get("name", "Unknown")) for a in data.get("authors", [])]
        author_names = [a.name for a in authors]
        
        metadata = PaperMetadata(
            arxiv_id=data.get("externalIds", {}).get("ArXiv"),
            doi=data.get("externalIds", {}).get("DOI"),
            semantic_scholar_id=s2_id,
            published_date=parse_date(data.get("publicationDate")) if data.get("publicationDate") else None,
            pdf_url=data.get("openAccessPdf", {}).get("url") if data.get("openAccessPdf") else None,
            source=SourceType.SEMANTIC_SCHOLAR,
            source_url=f"https://www.semanticscholar.org/paper/{s2_id}",
        )
        
        return Paper(
            id=generate_paper_id(title, author_names),
            title=title,
            abstract=data.get("abstract", ""),
            authors=authors,
            metadata=metadata,
            status=PaperStatus.METADATA_FETCHED,
        )

    async def get_paper_citations(self, paper_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        params = {"fields": ",".join(self.CITATION_FIELDS), "limit": limit}
        data = await self._make_request(f"paper/{quote(paper_id)}/citations", params)
        return data.get("data", [])

    async def get_paper_references(self, paper_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        params = {"fields": ",".join(self.CITATION_FIELDS), "limit": limit}
        data = await self._make_request(f"paper/{quote(paper_id)}/references", params)
        return data.get("data", [])
