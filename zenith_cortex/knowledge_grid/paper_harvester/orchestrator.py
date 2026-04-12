"""
🎯 Paper Harvester Orchestrator
================================

Main orchestration layer for the Paper Harvester.

This is the primary entry point for all paper harvesting operations.
It coordinates multiple source clients, manages queues, handles
downloads, and maintains the paper store.

Usage:
    from paper_harvester import PaperHarvester
    
    harvester = PaperHarvester()
    
    # Harvest from multiple sources
    result = await harvester.harvest(
        query="agentic browsing LLM agents",
        sources=["arxiv", "huggingface", "semantic_scholar"],
        max_papers=100,
        download_pdfs=True
    )
    
    # Daily paper collection
    daily_papers = await harvester.get_daily_papers()
    
    # Process a specific paper
    paper = await harvester.process_paper(
        arxiv_id="2301.01234",
        extract_text=True,
        build_citations=True
    )
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set, Any, Union

import aiohttp

from .types import (
    Paper,
    PaperMetadata,
    Author,
    Citation,
    HarvestResult,
    SourceType,
    PaperStatus,
    CategoryFilter,
    SearchQuery,
    DownloadTask,
)

from .config import (
    HarvesterConfig,
    SourceConfig,
    get_default_config,
)

from .clients import (
    ArxivClient,
    HuggingFaceClient,
    SemanticScholarClient,
    PapersWithCodeClient,
    OpenReviewClient,
    RSSClient,
    BaseClient,
)

from .extractors import (
    PDFExtractor,
    MetadataExtractor,
)

from .storage import (
    PaperStore,
    CitationGraph,
)

from .utils import (
    RateLimiter,
    batch_process,
    sanitize_filename,
    download_file,
)

logger = logging.getLogger(__name__)


class PaperHarvester:
    """
    Main orchestrator for paper harvesting operations.
    
    Coordinates multiple source clients, manages downloads,
    extracts content, and maintains the paper store.
    
    Features:
    - Multi-source paper discovery
    - Concurrent PDF downloading with rate limiting
    - PDF text extraction
    - Citation graph construction
    - Deduplication across sources
    - Scheduled daily harvesting
    
    Usage:
        # Basic usage
        harvester = PaperHarvester()
        
        # Search and harvest
        result = await harvester.harvest(
            query="vision language models",
            sources=["arxiv", "semantic_scholar"],
            max_papers=50
        )
        
        print(f"Found {result.total_found} papers")
        print(f"Downloaded {result.total_downloaded} PDFs")
        
        # Get daily papers from RSS
        daily = await harvester.get_daily_papers()
        
        # Process with full enrichment
        paper = await harvester.get_and_process(
            arxiv_id="2301.01234",
            download_pdf=True,
            extract_text=True,
            enrich_metadata=True
        )
    """
    
    def __init__(
        self,
        config: Optional[HarvesterConfig] = None,
        store_path: Optional[str | Path] = None,
    ):
        """
        Initialize the Paper Harvester.
        
        Args:
            config: Harvester configuration
            store_path: Path for paper storage (default: ~/.zenith/papers)
        """
        self.config = config or get_default_config()
        
        # Initialize storage
        store_path = store_path or self.config.storage.base_dir
        self.store = PaperStore(store_path)
        self.citation_graph = CitationGraph(
            Path(store_path) / "citation_graph"
        )
        
        # Initialize extractors
        self.pdf_extractor = PDFExtractor(
            use_ocr_fallback=self.config.use_ocr_fallback,
            max_pages=self.config.max_pdf_pages,
        )
        
        # Clients will be initialized lazily
        self._clients: Dict[SourceType, BaseClient] = {}
        self._session: Optional[aiohttp.ClientSession] = None
        
        # Download queue
        self._download_queue: asyncio.Queue[DownloadTask] = asyncio.Queue()
        self._active_downloads: Set[str] = set()
        
        logger.info("Paper Harvester initialized")
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create shared aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={"User-Agent": self.config.user_agent},
            )
        return self._session
    
    async def _get_client(self, source: SourceType) -> BaseClient:
        """Get or create client for a source."""
        if source not in self._clients:
            session = await self._get_session()
            config = self.config.get_source_config(source)
            
            if source == SourceType.ARXIV:
                self._clients[source] = ArxivClient(config, session)
            elif source == SourceType.HUGGINGFACE:
                self._clients[source] = HuggingFaceClient(config, session)
            elif source == SourceType.SEMANTIC_SCHOLAR:
                self._clients[source] = SemanticScholarClient(config, session)
            elif source == SourceType.PAPERS_WITH_CODE:
                self._clients[source] = PapersWithCodeClient(config, session)
            elif source == SourceType.OPENREVIEW:
                self._clients[source] = OpenReviewClient(config, session)
            elif source == SourceType.RSS_FEED:
                self._clients[source] = RSSClient(
                    feeds=self.config.rss_feeds,
                    config=config,
                    session=session,
                )
            else:
                raise ValueError(f"Unknown source: {source}")
        
        return self._clients[source]
    
    async def close(self):
        """Close all clients and connections."""
        for client in self._clients.values():
            await client.close()
        self._clients.clear()
        
        if self._session and not self._session.closed:
            await self._session.close()
        
        logger.info("Paper Harvester closed")
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *args):
        await self.close()
    
    # =========================================================================
    # Main Harvesting Methods
    # =========================================================================
    
    async def harvest(
        self,
        query: str,
        sources: Optional[List[str]] = None,
        categories: Optional[List[CategoryFilter]] = None,
        max_papers: int = 100,
        download_pdfs: bool = False,
        extract_text: bool = False,
        enrich_metadata: bool = True,
        days_back: Optional[int] = None,
    ) -> HarvestResult:
        """
        Harvest papers from multiple sources.
        
        Args:
            query: Search query
            sources: List of source names (default: all enabled)
            categories: Category filters
            max_papers: Maximum papers to harvest
            download_pdfs: Whether to download PDFs
            extract_text: Whether to extract text from PDFs
            enrich_metadata: Whether to enrich with citations, etc.
            days_back: Only get papers from last N days
            
        Returns:
            HarvestResult with papers and statistics
        """
        start_time = time.time()
        result = HarvestResult(query=query)
        
        # Determine sources to query
        source_types = []
        if sources:
            for s in sources:
                try:
                    source_types.append(SourceType(s.lower()))
                except ValueError:
                    logger.warning(f"Unknown source: {s}")
        else:
            source_types = [
                s for s in SourceType
                if s in self.config.sources and self.config.sources[s].enabled
            ]
        
        result.sources_queried = set(source_types)
        
        # Build search query
        search_query = SearchQuery(
            text=query,
            categories=categories or [],
            max_results=max_papers,
            date_from=datetime.utcnow() - timedelta(days=days_back) if days_back else None,
        )
        
        # Collect papers from all sources concurrently
        all_papers: Dict[str, Paper] = {}
        
        async def fetch_from_source(source: SourceType):
            try:
                client = await self._get_client(source)
                papers = await client.search(search_query)
                return papers
            except Exception as e:
                result.errors.append(f"{source.value}: {str(e)}")
                logger.error(f"Error fetching from {source.value}: {e}")
                return []
        
        # Fetch concurrently
        source_results = await asyncio.gather(
            *[fetch_from_source(s) for s in source_types],
            return_exceptions=True
        )
        
        for papers in source_results:
            if isinstance(papers, Exception):
                continue
            for paper in papers:
                # Deduplicate by paper ID
                if paper.id not in all_papers:
                    all_papers[paper.id] = paper
        
        result.total_found = len(all_papers)
        result.papers = list(all_papers.values())[:max_papers]
        
        logger.info(f"Found {result.total_found} unique papers from {len(source_types)} sources")
        
        # Enrich metadata
        if enrich_metadata and result.papers:
            await self._enrich_papers(result.papers)
        
        # Download PDFs
        if download_pdfs and result.papers:
            downloaded = await self._download_pdfs(result.papers)
            result.total_downloaded = downloaded
        
        # Extract text
        if extract_text and download_pdfs:
            await self._extract_text(result.papers)
        
        # Save to store
        self.store.add_papers(result.papers)
        
        result.duration_seconds = time.time() - start_time
        
        logger.info(
            f"Harvest complete: {result.total_found} found, "
            f"{result.total_downloaded} downloaded in {result.duration_seconds:.1f}s"
        )
        
        return result
    
    async def get_daily_papers(
        self,
        categories: Optional[List[CategoryFilter]] = None,
        download_pdfs: bool = False,
    ) -> List[Paper]:
        """
        Get papers from the last 24 hours via RSS feeds.
        
        Args:
            categories: Category filters
            download_pdfs: Whether to download PDFs
            
        Returns:
            List of papers from the last day
        """
        rss_client: RSSClient = await self._get_client(SourceType.RSS_FEED)
        
        papers = await rss_client.get_daily_papers()
        
        # Filter by categories if specified
        if categories:
            cat_values = {c.value for c in categories}
            papers = [
                p for p in papers
                if any(c in cat_values for c in p.metadata.categories)
            ]
        
        # Enrich and save
        await self._enrich_papers(papers)
        
        if download_pdfs:
            await self._download_pdfs(papers)
        
        self.store.add_papers(papers)
        
        logger.info(f"Got {len(papers)} daily papers")
        return papers
    
    async def get_and_process(
        self,
        arxiv_id: Optional[str] = None,
        doi: Optional[str] = None,
        title: Optional[str] = None,
        download_pdf: bool = True,
        extract_text: bool = True,
        enrich_metadata: bool = True,
        build_citations: bool = True,
        citation_depth: int = 1,
    ) -> Optional[Paper]:
        """
        Get and fully process a single paper.
        
        Args:
            arxiv_id: arXiv ID
            doi: DOI
            title: Paper title (used for search)
            download_pdf: Download the PDF
            extract_text: Extract text from PDF
            enrich_metadata: Enrich with citations, code links
            build_citations: Build citation graph
            citation_depth: Depth of citation graph
            
        Returns:
            Fully processed Paper or None if not found
        """
        paper = None
        
        # Try to get from store first
        if arxiv_id:
            paper = self.store.get_paper_by_arxiv(arxiv_id)
        
        if not paper:
            # Fetch from source
            if arxiv_id:
                client = await self._get_client(SourceType.ARXIV)
                paper = await client.get_paper(arxiv_id)
            elif doi:
                client = await self._get_client(SourceType.SEMANTIC_SCHOLAR)
                paper = await client.get_paper(doi)
            elif title:
                result = await self.harvest(
                    query=title,
                    sources=["arxiv"],
                    max_papers=5,
                    download_pdfs=False,
                )
                if result.papers:
                    paper = result.papers[0]
        
        if not paper:
            return None
        
        # Enrich metadata
        if enrich_metadata:
            async with MetadataExtractor() as extractor:
                await extractor.enrich_paper(paper)
        
        # Download PDF
        if download_pdf and paper.metadata.pdf_url:
            pdf_path = await self._download_single_pdf(paper)
            if pdf_path:
                paper.pdf_path = pdf_path
                paper.status = PaperStatus.PDF_DOWNLOADED
        
        # Extract text
        if extract_text and paper.pdf_path:
            result = self.pdf_extractor.extract(paper.pdf_path)
            paper.full_text = result.full_text
            paper.sections = result.sections
            paper.status = PaperStatus.TEXT_EXTRACTED
        
        # Build citation graph
        if build_citations:
            await self._build_paper_citations(paper, depth=citation_depth)
            paper.status = PaperStatus.CITATIONS_MAPPED
        
        # Save
        self.store.add_paper(paper)
        
        return paper
    
    async def harvest_by_category(
        self,
        categories: List[CategoryFilter],
        days_back: int = 7,
        max_per_category: int = 50,
    ) -> HarvestResult:
        """
        Harvest papers from specific categories.
        
        Args:
            categories: Categories to harvest
            days_back: Days to look back
            max_per_category: Maximum papers per category
            
        Returns:
            HarvestResult
        """
        arxiv_client: ArxivClient = await self._get_client(SourceType.ARXIV)
        
        papers = await arxiv_client.search_by_category(
            categories=categories,
            max_results=max_per_category,
            days_back=days_back,
        )
        
        result = HarvestResult(
            papers=papers,
            total_found=len(papers),
            query=f"Categories: {[c.value for c in categories]}",
            sources_queried={SourceType.ARXIV},
        )
        
        self.store.add_papers(papers)
        
        return result
    
    async def harvest_trending(
        self,
        source: SourceType = SourceType.PAPERS_WITH_CODE,
        limit: int = 50,
    ) -> HarvestResult:
        """
        Get trending papers from a source.
        
        Args:
            source: Source to get trending from
            limit: Maximum papers
            
        Returns:
            HarvestResult
        """
        client = await self._get_client(source)
        
        papers = []
        
        if source == SourceType.PAPERS_WITH_CODE:
            pwc_client: PapersWithCodeClient = client
            papers = await pwc_client.get_trending(limit=limit)
        elif source == SourceType.HUGGINGFACE:
            hf_client: HuggingFaceClient = client
            papers = await hf_client.get_trending_papers(days=7)
        
        result = HarvestResult(
            papers=papers,
            total_found=len(papers),
            query="trending",
            sources_queried={source},
        )
        
        self.store.add_papers(papers)
        
        return result
    
    # =========================================================================
    # Helper Methods
    # =========================================================================
    
    async def _enrich_papers(self, papers: List[Paper]):
        """Enrich papers with additional metadata."""
        async with MetadataExtractor() as extractor:
            for paper in papers:
                try:
                    await extractor.enrich_paper(
                        paper,
                        fetch_citations=True,
                        fetch_code=True,
                    )
                except Exception as e:
                    logger.debug(f"Failed to enrich {paper.id}: {e}")
    
    async def _download_pdfs(self, papers: List[Paper]) -> int:
        """Download PDFs for papers."""
        downloaded = 0
        
        semaphore = asyncio.Semaphore(self.config.max_concurrent_downloads)
        
        async def download_one(paper: Paper):
            nonlocal downloaded
            async with semaphore:
                path = await self._download_single_pdf(paper)
                if path:
                    paper.pdf_path = path
                    paper.status = PaperStatus.PDF_DOWNLOADED
                    downloaded += 1
        
        await asyncio.gather(
            *[download_one(p) for p in papers if p.metadata.pdf_url],
            return_exceptions=True
        )
        
        return downloaded
    
    async def _download_single_pdf(self, paper: Paper) -> Optional[Path]:
        """Download a single PDF."""
        if not paper.metadata.pdf_url:
            return None
        
        pdf_path = self.store.get_pdf_path(paper.id)
        
        if pdf_path.exists():
            return pdf_path
        
        try:
            session = await self._get_session()
            await download_file(
                session,
                paper.metadata.pdf_url,
                pdf_path,
                timeout=120,
            )
            logger.debug(f"Downloaded PDF: {pdf_path}")
            return pdf_path
        except Exception as e:
            logger.warning(f"Failed to download PDF for {paper.id}: {e}")
            return None
    
    async def _extract_text(self, papers: List[Paper]):
        """Extract text from downloaded PDFs."""
        for paper in papers:
            if not paper.pdf_path or not paper.pdf_path.exists():
                continue
            
            try:
                result = self.pdf_extractor.extract(paper.pdf_path)
                paper.full_text = result.full_text
                paper.sections = result.sections
                paper.status = PaperStatus.TEXT_EXTRACTED
            except Exception as e:
                logger.warning(f"Failed to extract text from {paper.id}: {e}")
    
    async def _build_paper_citations(
        self,
        paper: Paper,
        depth: int = 1,
    ):
        """Build citation graph for a paper."""
        s2_client: SemanticScholarClient = await self._get_client(SourceType.SEMANTIC_SCHOLAR)
        
        # Add paper to graph
        self.citation_graph.add_paper(
            paper.id,
            title=paper.title,
            year=paper.metadata.published_date.year if paper.metadata.published_date else None,
            citation_count=paper.metadata.citation_count,
            categories=paper.metadata.categories,
        )
        
        processed = {paper.id}
        to_process = [(paper, 0)]
        
        while to_process:
            current_paper, current_depth = to_process.pop(0)
            
            if current_depth >= depth:
                continue
            
            # Get paper ID for Semantic Scholar
            s2_id = None
            if current_paper.metadata.arxiv_id:
                s2_id = f"arXiv:{current_paper.metadata.arxiv_id}"
            elif current_paper.metadata.semantic_scholar_id:
                s2_id = current_paper.metadata.semantic_scholar_id
            
            if not s2_id:
                continue
            
            try:
                # Get citations
                citations = await s2_client.get_paper_citations(s2_id, limit=20)
                
                for citation in citations:
                    if citation.citing_paper_id not in processed:
                        self.citation_graph.add_citation(
                            citation.citing_paper_id,
                            current_paper.id,
                            is_influential=citation.is_influential,
                        )
                        current_paper.cited_by.append(citation.citing_paper_id)
                
                # Get references
                references = await s2_client.get_paper_references(s2_id, limit=20)
                
                for ref in references:
                    if ref.cited_paper_id not in processed:
                        self.citation_graph.add_citation(
                            current_paper.id,
                            ref.cited_paper_id,
                            is_influential=ref.is_influential,
                        )
                        current_paper.references.append(ref.cited_paper_id)
                
            except Exception as e:
                logger.debug(f"Failed to get citations for {current_paper.id}: {e}")
    
    # =========================================================================
    # Search and Retrieval
    # =========================================================================
    
    def search_local(
        self,
        query: str,
        limit: int = 50,
    ) -> List[Paper]:
        """
        Search papers in local store.
        
        Args:
            query: Search query
            limit: Maximum results
            
        Returns:
            List of matching papers
        """
        return self.store.search(query, limit=limit)
    
    def get_paper(self, paper_id: str) -> Optional[Paper]:
        """Get paper from local store by ID."""
        return self.store.get_paper(paper_id)
    
    def get_recent_local(
        self,
        days: int = 7,
        limit: int = 100,
    ) -> List[Paper]:
        """Get recently harvested papers from local store."""
        return self.store.list_recent(days=days, limit=limit)
    
    # =========================================================================
    # Statistics and Reporting
    # =========================================================================
    
    def get_stats(self) -> Dict[str, Any]:
        """Get harvester statistics."""
        store_stats = self.store.get_stats()
        graph_stats = self.citation_graph.get_stats()
        
        return {
            "store": store_stats,
            "citation_graph": graph_stats,
            "config": {
                "enabled_sources": [
                    s.value for s, c in self.config.sources.items()
                    if c.enabled
                ],
                "focus_categories": [c.value for c in self.config.focus_categories],
                "rss_feeds": len(self.config.rss_feeds),
            },
        }
    
    def get_influential_papers(
        self,
        top_k: int = 10,
    ) -> List[tuple[str, float]]:
        """Get most influential papers from citation graph."""
        return self.citation_graph.get_most_influential(top_k=top_k)
