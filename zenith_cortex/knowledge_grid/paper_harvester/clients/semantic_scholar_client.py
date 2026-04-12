"""
🔬 Semantic Scholar API Client
==============================

Client for the Semantic Scholar Academic Graph API.

Features:
- Paper search with rich filtering
- Citation graph exploration
- Author information
- Batch paper retrieval
- Influential citation tracking

API Reference: https://api.semanticscholar.org/
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Set
from urllib.parse import urlencode, quote

import aiohttp

from .base_client import BaseClient
from ..types import (
    Paper,
    PaperMetadata,
    Author,
    Citation,
    SourceType,
    SearchQuery,
    PaperStatus,
)
from ..config import SourceConfig, get_semantic_scholar_config
from ..utils import parse_date, extract_arxiv_id, generate_paper_id

logger = logging.getLogger(__name__)


class SemanticScholarClient(BaseClient):
    """
    Async client for Semantic Scholar Academic Graph API.
    
    Semantic Scholar provides rich metadata including:
    - Citation counts and influential citations
    - Reference lists
    - Author h-index and paper counts
    - Embeddings and TLDR summaries
    
    Usage:
        async with SemanticScholarClient() as client:
            # Search for papers
            papers = await client.search(SearchQuery(
                text="neural radiance fields",
                max_results=50
            ))
            
            # Get paper with citations
            paper = await client.get_paper_with_citations(
                "649def34f8be52c8b66281af98ae884c09aef38b"
            )
            
            # Get citation graph
            graph = await client.build_citation_graph(
                paper_id="649def34...",
                depth=2
            )
    """
    
    source_type = SourceType.SEMANTIC_SCHOLAR
    
    BASE_URL = "https://api.semanticscholar.org/graph/v1"
    
    # Fields to request for papers
    PAPER_FIELDS = [
        "paperId",
        "externalIds",
        "title",
        "abstract",
        "venue",
        "year",
        "referenceCount",
        "citationCount",
        "influentialCitationCount",
        "isOpenAccess",
        "openAccessPdf",
        "fieldsOfStudy",
        "s2FieldsOfStudy",
        "authors",
        "publicationDate",
        "journal",
    ]
    
    CITATION_FIELDS = [
        "paperId",
        "title",
        "year",
        "citationCount",
        "isInfluential",
        "contexts",
        "intents",
    ]
    
    def __init__(
        self,
        config: Optional[SourceConfig] = None,
        session: Optional[aiohttp.ClientSession] = None,
    ):
        super().__init__(config, session)
        self.base_url = self.config.base_url or self.BASE_URL
    
    def _get_default_config(self) -> SourceConfig:
        """Get default Semantic Scholar configuration."""
        return get_semantic_scholar_config()
    
    async def _make_request(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Make a rate-limited request to the API."""
        
        await self.rate_limiter.acquire(self.source_type.value)
        
        session = await self._get_session()
        
        # Add API key if available
        headers = {}
        if self.config.api_key:
            headers["x-api-key"] = self.config.api_key
        
        url = f"{self.base_url}/{endpoint}"
        if params:
            url = f"{url}?{urlencode(params)}"
        
        try:
            async with session.get(url, headers=headers) as response:
                if response.status == 429:
                    retry_after = int(response.headers.get("Retry-After", 60))
                    self.rate_limiter.record_failure(self.source_type.value)
                    logger.warning(f"Rate limited, waiting {retry_after}s")
                    await asyncio.sleep(retry_after)
                    return await self._make_request(endpoint, params)
                
                if response.status == 404:
                    return {}
                
                response.raise_for_status()
                self.rate_limiter.record_success(self.source_type.value)
                return await response.json()
                
        except Exception as e:
            self.rate_limiter.record_failure(self.source_type.value)
            logger.error(f"Semantic Scholar request failed: {e}")
            raise
    
    async def search(self, query: SearchQuery) -> List[Paper]:
        """
        Search for papers matching the query.
        
        Args:
            query: Structured search query
            
        Returns:
            List of Paper objects
        """
        params = {
            "query": query.text,
            "limit": min(query.max_results, 100),
            "fields": ",".join(self.PAPER_FIELDS),
        }
        
        # Add year filter if dates specified
        if query.date_from:
            params["year"] = f"{query.date_from.year}-"
        if query.date_to:
            if "year" in params:
                params["year"] = f"{query.date_from.year}-{query.date_to.year}"
            else:
                params["year"] = f"-{query.date_to.year}"
        
        # Filter for open access if code is required
        if query.has_code:
            params["openAccessPdf"] = True
        
        data = await self._make_request("paper/search", params)
        
        papers = []
        for item in data.get("data", []):
            try:
                paper = self._parse_paper(item)
                if paper:
                    papers.append(paper)
            except Exception as e:
                logger.debug(f"Failed to parse paper: {e}")
                continue
        
        logger.info(f"Semantic Scholar search found {len(papers)} papers")
        return papers
    
    async def get_paper(self, paper_id: str) -> Optional[Paper]:
        """
        Get a paper by Semantic Scholar ID, arXiv ID, DOI, or other identifier.
        
        Args:
            paper_id: Paper identifier. Supports:
                - Semantic Scholar ID: "649def34f8be52c8b66281af98ae884c09aef38b"
                - arXiv ID: "arXiv:2301.01234"
                - DOI: "10.18653/v1/2020.acl-main.447"
                - ACL: "ACL:2020.acl-main.447"
                
        Returns:
            Paper object or None if not found
        """
        # Normalize identifier
        if "/" in paper_id and not paper_id.startswith("10."):
            # Might be arXiv
            arxiv_id = extract_arxiv_id(paper_id)
            if arxiv_id:
                paper_id = f"arXiv:{arxiv_id}"
        
        params = {
            "fields": ",".join(self.PAPER_FIELDS),
        }
        
        data = await self._make_request(f"paper/{quote(paper_id)}", params)
        
        if not data:
            return None
        
        return self._parse_paper(data)
    
    async def get_papers(self, paper_ids: List[str]) -> List[Paper]:
        """
        Batch get multiple papers.
        
        Uses the batch endpoint for efficiency.
        
        Args:
            paper_ids: List of paper identifiers
            
        Returns:
            List of Paper objects
        """
        if not paper_ids:
            return []
        
        papers = []
        batch_size = min(100, self.config.batch_size)
        
        for i in range(0, len(paper_ids), batch_size):
            batch = paper_ids[i:i + batch_size]
            
            await self.rate_limiter.acquire(self.source_type.value)
            
            session = await self._get_session()
            
            headers = {}
            if self.config.api_key:
                headers["x-api-key"] = self.config.api_key
            
            url = f"{self.base_url}/paper/batch"
            params = {"fields": ",".join(self.PAPER_FIELDS)}
            
            try:
                async with session.post(
                    f"{url}?{urlencode(params)}",
                    json={"ids": batch},
                    headers=headers,
                ) as response:
                    if response.status == 429:
                        retry_after = int(response.headers.get("Retry-After", 60))
                        await asyncio.sleep(retry_after)
                        continue
                    
                    response.raise_for_status()
                    data = await response.json()
                    self.rate_limiter.record_success(self.source_type.value)
                    
                    for item in data:
                        if item:
                            try:
                                paper = self._parse_paper(item)
                                if paper:
                                    papers.append(paper)
                            except Exception as e:
                                logger.debug(f"Failed to parse paper: {e}")
                                
            except Exception as e:
                self.rate_limiter.record_failure(self.source_type.value)
                logger.error(f"Batch fetch failed: {e}")
        
        return papers
    
    async def get_recent_papers(
        self,
        days: int = 7,
        max_results: int = 100,
    ) -> List[Paper]:
        """
        Get recently published papers.
        
        Note: Semantic Scholar doesn't have a "recent papers" endpoint,
        so we search for papers from the current year and filter.
        
        Args:
            days: Days to look back
            max_results: Maximum papers to return
            
        Returns:
            List of recent papers
        """
        current_year = datetime.utcnow().year
        
        query = SearchQuery(
            text="machine learning OR deep learning OR artificial intelligence",
            date_from=datetime(current_year, 1, 1),
            max_results=max_results * 2,  # Fetch extra to filter
        )
        
        papers = await self.search(query)
        
        # Filter by actual publication date
        cutoff = datetime.utcnow() - timedelta(days=days)
        recent = [
            p for p in papers
            if p.metadata.published_date and p.metadata.published_date >= cutoff
        ]
        
        return recent[:max_results]
    
    async def get_paper_citations(
        self,
        paper_id: str,
        limit: int = 100,
        include_influential_only: bool = False,
    ) -> List[Citation]:
        """
        Get citations of a paper (papers that cite this one).
        
        Args:
            paper_id: Paper identifier
            limit: Maximum citations to return
            include_influential_only: Only return influential citations
            
        Returns:
            List of Citation objects
        """
        params = {
            "fields": ",".join(self.CITATION_FIELDS),
            "limit": min(limit, 1000),
        }
        
        data = await self._make_request(f"paper/{quote(paper_id)}/citations", params)
        
        citations = []
        for item in data.get("data", []):
            citing_paper = item.get("citingPaper", {})
            
            if include_influential_only and not item.get("isInfluential", False):
                continue
            
            citation = Citation(
                citing_paper_id=citing_paper.get("paperId", ""),
                cited_paper_id=paper_id,
                is_influential=item.get("isInfluential", False),
                context=item.get("contexts", [""])[0] if item.get("contexts") else None,
                intent=item.get("intents", [""])[0] if item.get("intents") else None,
            )
            citations.append(citation)
        
        return citations
    
    async def get_paper_references(
        self,
        paper_id: str,
        limit: int = 100,
    ) -> List[Citation]:
        """
        Get references from a paper (papers that this one cites).
        
        Args:
            paper_id: Paper identifier
            limit: Maximum references to return
            
        Returns:
            List of Citation objects
        """
        params = {
            "fields": ",".join(self.CITATION_FIELDS),
            "limit": min(limit, 1000),
        }
        
        data = await self._make_request(f"paper/{quote(paper_id)}/references", params)
        
        references = []
        for item in data.get("data", []):
            cited_paper = item.get("citedPaper", {})
            
            reference = Citation(
                citing_paper_id=paper_id,
                cited_paper_id=cited_paper.get("paperId", ""),
                is_influential=item.get("isInfluential", False),
                context=item.get("contexts", [""])[0] if item.get("contexts") else None,
                intent=item.get("intents", [""])[0] if item.get("intents") else None,
            )
            references.append(reference)
        
        return references
    
    async def build_citation_graph(
        self,
        paper_id: str,
        depth: int = 2,
        direction: str = "both",  # "citations", "references", or "both"
        max_papers: int = 500,
    ) -> Dict[str, Any]:
        """
        Build a citation graph around a paper.
        
        Args:
            paper_id: Starting paper ID
            depth: How many levels of citations/references to follow
            direction: "citations", "references", or "both"
            max_papers: Maximum papers to include
            
        Returns:
            Dictionary with "papers" and "edges" for graph construction
        """
        papers: Dict[str, Paper] = {}
        edges: List[Citation] = []
        to_process = [(paper_id, 0)]
        processed: Set[str] = set()
        
        while to_process and len(papers) < max_papers:
            current_id, current_depth = to_process.pop(0)
            
            if current_id in processed:
                continue
            processed.add(current_id)
            
            # Get paper details
            paper = await self.get_paper(current_id)
            if paper:
                papers[current_id] = paper
            
            if current_depth >= depth:
                continue
            
            # Get citations
            if direction in ("citations", "both"):
                citations = await self.get_paper_citations(current_id, limit=20)
                for citation in citations:
                    edges.append(citation)
                    if citation.citing_paper_id not in processed:
                        to_process.append((citation.citing_paper_id, current_depth + 1))
            
            # Get references  
            if direction in ("references", "both"):
                references = await self.get_paper_references(current_id, limit=20)
                for reference in references:
                    edges.append(reference)
                    if reference.cited_paper_id not in processed:
                        to_process.append((reference.cited_paper_id, current_depth + 1))
            
            # Rate limit protection
            await asyncio.sleep(0.2)
        
        logger.info(f"Built citation graph with {len(papers)} papers and {len(edges)} edges")
        
        return {
            "papers": papers,
            "edges": edges,
            "root_id": paper_id,
        }
    
    async def get_author(self, author_id: str) -> Optional[Dict[str, Any]]:
        """
        Get author information.
        
        Args:
            author_id: Semantic Scholar author ID
            
        Returns:
            Author information dictionary
        """
        params = {
            "fields": "authorId,name,affiliations,paperCount,citationCount,hIndex",
        }
        
        data = await self._make_request(f"author/{author_id}", params)
        return data if data else None
    
    async def search_author(self, name: str) -> List[Dict[str, Any]]:
        """
        Search for authors by name.
        
        Args:
            name: Author name to search
            
        Returns:
            List of matching author information
        """
        params = {
            "query": name,
            "fields": "authorId,name,affiliations,paperCount,citationCount,hIndex",
            "limit": 10,
        }
        
        data = await self._make_request("author/search", params)
        return data.get("data", [])
    
    async def get_highly_influential_papers(
        self,
        topic: str,
        min_influential_citations: int = 100,
        limit: int = 50,
    ) -> List[Paper]:
        """
        Find highly influential papers on a topic.
        
        Args:
            topic: Topic to search
            min_influential_citations: Minimum influential citation count
            limit: Maximum papers to return
            
        Returns:
            List of influential papers, sorted by influence
        """
        query = SearchQuery(
            text=topic,
            max_results=limit * 3,
        )
        
        papers = await self.search(query)
        
        # Filter by influential citations
        influential = [
            p for p in papers
            if p.metadata.influential_citation_count >= min_influential_citations
        ]
        
        # Sort by influential citations
        influential.sort(
            key=lambda p: p.metadata.influential_citation_count,
            reverse=True
        )
        
        return influential[:limit]
    
    def _parse_paper(self, data: Dict[str, Any]) -> Optional[Paper]:
        """Parse API response into Paper object."""
        
        paper_id_s2 = data.get("paperId")
        if not paper_id_s2:
            return None
        
        title = data.get("title", "Untitled")
        abstract = data.get("abstract", "")
        
        # External IDs
        external_ids = data.get("externalIds", {})
        arxiv_id = external_ids.get("ArXiv")
        doi = external_ids.get("DOI")
        
        # Authors
        authors = []
        for author_data in data.get("authors", []):
            author = Author(
                name=author_data.get("name", "Unknown"),
                semantic_scholar_id=author_data.get("authorId"),
            )
            authors.append(author)
        
        # Publication date
        published_date = None
        if data.get("publicationDate"):
            published_date = parse_date(data["publicationDate"])
        elif data.get("year"):
            published_date = datetime(data["year"], 1, 1)
        
        # Fields of study as categories
        categories = []
        for field in data.get("fieldsOfStudy", []):
            categories.append(field)
        for field in data.get("s2FieldsOfStudy", []):
            if "category" in field:
                categories.append(field["category"])
        
        # PDF URL
        pdf_url = None
        open_access = data.get("openAccessPdf", {})
        if open_access:
            pdf_url = open_access.get("url")
        elif arxiv_id:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        
        # Generate internal ID
        author_names = [a.name for a in authors]
        internal_id = generate_paper_id(title, author_names)
        
        # Build metadata
        metadata = PaperMetadata(
            arxiv_id=arxiv_id,
            doi=doi,
            semantic_scholar_id=paper_id_s2,
            published_date=published_date,
            venue=data.get("venue"),
            citation_count=data.get("citationCount", 0),
            influential_citation_count=data.get("influentialCitationCount", 0),
            reference_count=data.get("referenceCount", 0),
            categories=list(set(categories)),
            pdf_url=pdf_url,
            source=SourceType.SEMANTIC_SCHOLAR,
            source_url=f"https://www.semanticscholar.org/paper/{paper_id_s2}",
        )
        
        # Journal info
        journal_info = data.get("journal", {})
        if journal_info:
            metadata.journal = journal_info.get("name")
        
        paper = Paper(
            id=internal_id,
            title=title,
            abstract=abstract,
            authors=authors,
            metadata=metadata,
            status=PaperStatus.METADATA_FETCHED,
            harvested_at=datetime.utcnow(),
        )
        
        return paper
