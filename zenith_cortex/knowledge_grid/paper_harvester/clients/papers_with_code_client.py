"""
📄 Papers With Code Client
==========================

Client for the Papers With Code API.

Features:
- Paper search with code repository linking
- SOTA benchmark and leaderboard access
- Task and method discovery
- GitHub repo metadata

API Reference: https://paperswithcode.com/api/
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from urllib.parse import urlencode

import aiohttp

from .base_client import BaseClient
from ..types import (
    Paper,
    PaperMetadata,
    Author,
    SourceType,
    SearchQuery,
    PaperStatus,
)
from ..config import SourceConfig, get_papers_with_code_config
from ..utils import parse_date, extract_arxiv_id, generate_paper_id

logger = logging.getLogger(__name__)


class PapersWithCodeClient(BaseClient):
    """
    Async client for Papers With Code API.
    
    Papers With Code tracks research papers with associated code,
    SOTA benchmarks, and reproducibility information.
    
    Usage:
        async with PapersWithCodeClient() as client:
            # Search for papers
            papers = await client.search(SearchQuery(
                text="image segmentation",
                max_results=50
            ))
            
            # Get papers with code for a task
            papers = await client.get_papers_for_task("object-detection")
            
            # Get trending papers
            trending = await client.get_trending()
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
        """Get default Papers With Code configuration."""
        return get_papers_with_code_config()
    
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
        """
        Search for papers.
        
        Args:
            query: Search query
            
        Returns:
            List of Paper objects
        """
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
            except Exception as e:
                logger.debug(f"Failed to parse paper: {e}")
                continue
        
        # Fetch additional pages if needed
        total_results = data.get("count", 0)
        pages_needed = min(
            (query.max_results + 49) // 50,
            (total_results + 49) // 50
        )
        
        for page in range(2, pages_needed + 1):
            if len(papers) >= query.max_results:
                break
            
            params["page"] = page
            data = await self._make_request("papers/", params)
            
            for item in data.get("results", []):
                try:
                    paper = self._parse_paper(item)
                    if paper:
                        papers.append(paper)
                except Exception as e:
                    continue
        
        logger.info(f"Papers With Code search found {len(papers)} papers")
        return papers[:query.max_results]
    
    async def get_paper(self, paper_id: str) -> Optional[Paper]:
        """
        Get a paper by its PWC ID or arXiv ID.
        
        Args:
            paper_id: Paper identifier
            
        Returns:
            Paper object or None
        """
        # Try as PWC ID first
        data = await self._make_request(f"papers/{paper_id}/")
        
        if not data:
            # Try searching by arXiv ID
            arxiv_id = extract_arxiv_id(paper_id)
            if arxiv_id:
                search_results = await self.search(SearchQuery(
                    text=arxiv_id,
                    max_results=5
                ))
                for paper in search_results:
                    if paper.metadata.arxiv_id == arxiv_id:
                        return paper
            return None
        
        return self._parse_paper(data)
    
    async def get_recent_papers(
        self,
        days: int = 7,
        max_results: int = 100,
    ) -> List[Paper]:
        """
        Get recently added papers.
        
        Args:
            days: Days to look back
            max_results: Maximum results
            
        Returns:
            List of recent papers
        """
        # PWC API doesn't have date filtering, so we fetch recent and filter
        papers = []
        page = 1
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        while len(papers) < max_results:
            params = {
                "page": page,
                "items_per_page": 50,
                "ordering": "-published",  # Most recent first
            }
            
            data = await self._make_request("papers/", params)
            results = data.get("results", [])
            
            if not results:
                break
            
            for item in results:
                try:
                    paper = self._parse_paper(item)
                    if paper and paper.metadata.published_date:
                        if paper.metadata.published_date >= cutoff:
                            papers.append(paper)
                        else:
                            # Papers are ordered by date, so we can stop
                            return papers[:max_results]
                except Exception:
                    continue
            
            page += 1
            
            # Safety limit
            if page > 10:
                break
        
        return papers[:max_results]
    
    async def get_trending(self, limit: int = 50) -> List[Paper]:
        """
        Get trending papers (most stars/implementations recently).
        
        Args:
            limit: Maximum papers to return
            
        Returns:
            List of trending papers
        """
        params = {
            "page": 1,
            "items_per_page": min(limit, 50),
            "ordering": "-github_stars",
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
        
        return papers[:limit]
    
    async def get_papers_for_task(
        self,
        task_slug: str,
        limit: int = 50,
    ) -> List[Paper]:
        """
        Get papers for a specific task (e.g., "object-detection").
        
        Args:
            task_slug: Task identifier slug
            limit: Maximum papers
            
        Returns:
            List of papers for the task
        """
        params = {
            "page": 1,
            "items_per_page": min(limit, 50),
        }
        
        data = await self._make_request(f"tasks/{task_slug}/papers/", params)
        
        papers = []
        for item in data.get("results", []):
            try:
                paper = self._parse_paper(item)
                if paper:
                    papers.append(paper)
            except Exception:
                continue
        
        return papers[:limit]
    
    async def get_paper_repos(self, paper_id: str) -> List[Dict[str, Any]]:
        """
        Get code repositories for a paper.
        
        Args:
            paper_id: PWC paper ID
            
        Returns:
            List of repository information
        """
        data = await self._make_request(f"papers/{paper_id}/repositories/")
        return data.get("results", [])
    
    async def get_paper_results(self, paper_id: str) -> List[Dict[str, Any]]:
        """
        Get benchmark results for a paper.
        
        Args:
            paper_id: PWC paper ID
            
        Returns:
            List of benchmark results
        """
        data = await self._make_request(f"papers/{paper_id}/results/")
        return data.get("results", [])
    
    async def search_tasks(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for tasks/problems.
        
        Args:
            query: Search query
            
        Returns:
            List of matching tasks
        """
        params = {
            "q": query,
            "page": 1,
            "items_per_page": 20,
        }
        
        data = await self._make_request("tasks/", params)
        return data.get("results", [])
    
    async def get_sota_for_task(
        self,
        task_slug: str,
        dataset_slug: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get SOTA results for a task.
        
        Args:
            task_slug: Task identifier
            dataset_slug: Optional dataset filter
            
        Returns:
            List of SOTA entries
        """
        endpoint = f"sota/{task_slug}/"
        if dataset_slug:
            endpoint = f"sota/{task_slug}/{dataset_slug}/"
        
        data = await self._make_request(endpoint)
        return data.get("results", []) if isinstance(data, dict) else []
    
    async def get_methods(self, area: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get machine learning methods.
        
        Args:
            area: Optional area filter (e.g., "computer-vision")
            
        Returns:
            List of methods
        """
        params = {
            "page": 1,
            "items_per_page": 100,
        }
        
        if area:
            params["area"] = area
        
        data = await self._make_request("methods/", params)
        return data.get("results", [])
    
    async def get_datasets(self, task_slug: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get datasets, optionally filtered by task.
        
        Args:
            task_slug: Optional task filter
            
        Returns:
            List of datasets
        """
        params = {
            "page": 1,
            "items_per_page": 100,
        }
        
        if task_slug:
            params["task"] = task_slug
        
        data = await self._make_request("datasets/", params)
        return data.get("results", [])
    
    def _parse_paper(self, data: Dict[str, Any]) -> Optional[Paper]:
        """Parse API response into Paper object."""
        
        title = data.get("title", "")
        if not title:
            return None
        
        pwc_id = data.get("id") or data.get("paper_id")
        arxiv_id = data.get("arxiv_id") or data.get("url_abs", "").split("/")[-1] if "arxiv" in data.get("url_abs", "") else None
        abstract = data.get("abstract", "")
        
        # Authors (PWC stores as string)
        authors = []
        author_str = data.get("authors", "")
        if author_str:
            for name in author_str.split(","):
                name = name.strip()
                if name:
                    authors.append(Author(name=name))
        
        # Published date
        published_date = None
        if data.get("published"):
            published_date = parse_date(data["published"])
        
        # Code repositories
        has_code = data.get("github", False) or data.get("repository_count", 0) > 0
        code_urls = []
        if data.get("github"):
            code_urls.append(data["github"])
        
        # GitHub stars
        stars = data.get("github_stars", 0)
        
        # Tasks
        tasks = data.get("tasks", [])
        categories = [t.get("name", "") for t in tasks if isinstance(t, dict)]
        
        # Generate internal ID
        author_names = [a.name for a in authors]
        internal_id = generate_paper_id(title, author_names)
        
        # Build metadata
        metadata = PaperMetadata(
            arxiv_id=arxiv_id,
            pwc_id=str(pwc_id) if pwc_id else None,
            published_date=published_date,
            categories=categories,
            has_code=has_code,
            code_urls=code_urls,
            source=SourceType.PAPERS_WITH_CODE,
            source_url=data.get("paper_url") or f"https://paperswithcode.com/paper/{pwc_id}",
        )
        
        if arxiv_id:
            metadata.pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        
        paper = Paper(
            id=internal_id,
            title=title,
            abstract=abstract,
            authors=authors,
            metadata=metadata,
            status=PaperStatus.METADATA_FETCHED,
            harvested_at=datetime.utcnow(),
        )
        
        # Store stars for sorting
        paper._github_stars = stars
        
        return paper
