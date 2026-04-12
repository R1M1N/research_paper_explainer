from __future__ import annotations
import logging
import xml.etree.ElementTree as ET
from typing import List, Optional, Dict, Any
from urllib.parse import urlencode
import aiohttp
from .base_client import BaseClient
from .types import Paper, PaperMetadata, Author, SourceType, SearchQuery, PaperStatus
from .config import SourceConfig, get_arxiv_config
from .utils import (
    parse_date,
    extract_arxiv_id,
    get_pdf_url_from_arxiv,
    generate_paper_id,
)

logger = logging.getLogger(__name__)

NAMESPACES = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}

class ArxivClient(BaseClient):
    source_type = SourceType.ARXIV
    
    def __init__(self, config: Optional[SourceConfig] = None, session: Optional[aiohttp.ClientSession] = None):
        super().__init__(config, session)
        self.base_url = self.config.base_url or "http://export.arxiv.org/api/query"

    def _get_default_config(self) -> SourceConfig:
        return get_arxiv_config()

    async def search(self, query: SearchQuery) -> List[Paper]:
        params = {
            "search_query": f'all:"{query.text}"',
            "max_results": query.max_results,
            "sortBy": "relevance",
            "sortOrder": "descending",
        }
        url = f"{self.base_url}?{urlencode(params)}"
        await self.rate_limiter.acquire(self.source_type.value)
        session = await self._get_session()
        try:
            async with session.get(url) as response:
                response.raise_for_status()
                xml_text = await response.text()
                return self._parse_atom_response(xml_text)
        except Exception as e:
            logger.error(f"ArXiv search failed: {e}")
            return []

    async def get_paper(self, arxiv_id: str) -> Optional[Paper]:
        arxiv_id = extract_arxiv_id(arxiv_id) or arxiv_id
        params = {"id_list": arxiv_id, "max_results": 1}
        url = f"{self.base_url}?{urlencode(params)}"
        await self.rate_limiter.acquire(self.source_type.value)
        session = await self._get_session()
        try:
            async with session.get(url) as response:
                response.raise_for_status()
                xml_text = await response.text()
                papers = self._parse_atom_response(xml_text)
                return papers[0] if papers else None
        except Exception as e:
            logger.error(f"Failed to get paper {arxiv_id}: {e}")
            return None

    def _parse_atom_response(self, xml_text: str) -> List[Paper]:
        papers = []
        try:
            root = ET.fromstring(xml_text)
            for entry in root.findall("atom:entry", NAMESPACES):
                paper = self._parse_entry(entry)
                if paper: papers.append(paper)
        except Exception as e:
            logger.error(f"Failed to parse arXiv XML: {e}")
        return papers

    def _parse_entry(self, entry: ET.Element) -> Optional[Paper]:
        id_elem = entry.find("atom:id", NAMESPACES)
        if id_elem is None or not id_elem.text: return None
        arxiv_id = extract_arxiv_id(id_elem.text) or id_elem.text.split('/')[-1]
        
        title_elem = entry.find("atom:title", NAMESPACES)
        title = title_elem.text.strip() if title_elem is not None else "Untitled"
        
        summary_elem = entry.find("atom:summary", NAMESPACES)
        abstract = summary_elem.text.strip() if summary_elem is not None else ""
        
        authors = []
        author_names = []
        for author_elem in entry.findall("atom:author", NAMESPACES):
            name_elem = author_elem.find("atom:name", NAMESPACES)
            if name_elem is not None and name_elem.text:
                name = name_elem.text.strip()
                authors.append(Author(name=name))
                author_names.append(name)
        
        published_elem = entry.find("atom:published", NAMESPACES)
        published_date = parse_date(published_elem.text) if published_elem is not None else None
        
        pdf_url = get_pdf_url_from_arxiv(arxiv_id)
        
        metadata = PaperMetadata(
            arxiv_id=arxiv_id,
            published_date=published_date,
            pdf_url=pdf_url,
            source_url=f"https://arxiv.org/abs/{arxiv_id}",
            source=SourceType.ARXIV,
        )
        
        return Paper(
            id=generate_paper_id(title, author_names),
            title=title,
            abstract=abstract,
            authors=authors,
            metadata=metadata,
            status=PaperStatus.METADATA_FETCHED,
        )
