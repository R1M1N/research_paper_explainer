"""
🔍 Specialized Research Clients
===============================

Unified clients for ArXiv and Semantic Scholar, adapted for RPE.
These clients provide deep metadata extraction and citation tracking.
"""

import asyncio
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from urllib.parse import urlencode, quote

import aiohttp

logger = logging.getLogger(__name__)

class ArXivClient:
    """Async client for ArXiv paper retrieval."""
    
    BASE_URL = "http://export.arxiv.org/api/query"
    NAMESPACES = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom",
    }
    
    def __init__(self, session: Optional[aiohttp.ClientSession] = None):
        self._session = session
        self._owns_session = session is None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
            self._owns_session = True
        return self._session

    async def search(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """Search ArXiv for papers."""
        params = {
            "search_query": f"all:{query}",
            "max_results": max_results,
            "sortBy": "relevance",
            "sortOrder": "descending",
        }
        
        url = f"{self.BASE_URL}?{urlencode(params)}"
        session = await self._get_session()
        
        try:
            async with session.get(url) as response:
                response.raise_for_status()
                xml_text = await response.text()
                return self._parse_xml(xml_text)
        except Exception as e:
            logger.error(f"ArXiv search failed: {e}")
            return []

    def _parse_xml(self, xml_text: str) -> List[Dict[str, Any]]:
        root = ET.fromstring(xml_text)
        papers = []
        for entry in root.findall("atom:entry", self.NAMESPACES):
            id_url = entry.find("atom:id", self.NAMESPACES).text
            # Extract ID from http://arxiv.org/abs/2103.00020v1
            arxiv_id = id_url.split("/")[-1]
            
            title = entry.find("atom:title", self.NAMESPACES).text.strip()
            title = re.sub(r"\s+", " ", title)
            
            summary = entry.find("atom:summary", self.NAMESPACES).text.strip()
            summary = re.sub(r"\s+", " ", summary)
            
            authors = [auth.find("atom:name", self.NAMESPACES).text for auth in entry.findall("atom:author", self.NAMESPACES)]
            
            published = entry.find("atom:published", self.NAMESPACES).text
            
            papers.append({
                "id": arxiv_id,
                "title": title,
                "abstract": summary,
                "authors": authors,
                "published": published,
                "pdf_url": f"https://arxiv.org/pdf/{arxiv_id}.pdf",
                "source": "arxiv"
            })
        return papers

class SemanticScholarClient:
    """Async client for Semantic Scholar Academic Graph API."""
    
    BASE_URL = "https://api.semanticscholar.org/graph/v1"
    
    def __init__(self, api_key: Optional[str] = None, session: Optional[aiohttp.ClientSession] = None):
        self.api_key = api_key
        self._session = session
        self._owns_session = session is None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
            self._owns_session = True
        return self._session

    async def search(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """Search Semantic Scholar for papers."""
        params = {
            "query": query,
            "limit": max_results,
            "fields": "paperId,title,abstract,authors,year,citationCount,externalIds"
        }
        
        headers = {}
        if self.api_key:
            headers["x-api-key"] = self.api_key
            
        url = f"{self.BASE_URL}/paper/search?{urlencode(params)}"
        session = await self._get_session()
        
        try:
            async with session.get(url, headers=headers) as response:
                if response.status == 429:
                    logger.warning("Semantic Scholar rate limited")
                    return []
                response.raise_for_status()
                data = await response.json()
                return self._parse_json(data.get("data", []))
        except Exception as e:
            logger.error(f"Semantic Scholar search failed: {e}")
            return []

    def _parse_json(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        papers = []
        for item in data:
            ext_ids = item.get("externalIds", {})
            arxiv_id = ext_ids.get("ArXiv")
            
            papers.append({
                "id": item.get("paperId"),
                "arxiv_id": arxiv_id,
                "title": item.get("title"),
                "abstract": item.get("abstract"),
                "authors": [a.get("name") for a in item.get("authors", [])],
                "year": item.get("year"),
                "citation_count": item.get("citationCount"),
                "pdf_url": f"https://arxiv.org/pdf/{arxiv_id}.pdf" if arxiv_id else None,
                "source": "semantic_scholar"
            })
        return papers

    async def get_citations(self, paper_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get papers that cite the given paper."""
        url = f"{self.BASE_URL}/paper/{paper_id}/citations?fields=citingPaper.title,citingPaper.paperId,citingPaper.abstract&limit={limit}"
        session = await self._get_session()
        
        try:
            async with session.get(url) as response:
                response.raise_for_status()
                data = await response.json()
                results = []
                for item in data.get("data", []):
                    citing = item.get("citingPaper")
                    if citing:
                        results.append({
                            "id": citing.get("paperId"),
                            "title": citing.get("title"),
                            "abstract": citing.get("abstract")
                        })
                return results
        except Exception as e:
            logger.error(f"Failed to get citations: {e}")
            return []
