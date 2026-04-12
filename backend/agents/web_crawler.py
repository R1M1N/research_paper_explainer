"""
Web Crawler Agent - Multi-Source Academic Paper Discovery

Searches multiple academic sources:
- arXiv
- Semantic Scholar
- Google Scholar
- CORE (300M+ open access papers)
- PubMed/PMC (biomedical research)
- bioRxiv/medRxiv (preprints)

Aggregates, deduplicates, and ranks papers by relevance.
"""

import logging
import asyncio
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import re
import hashlib

from .base import BaseAgent, AgentResponse
from ..tools.paper_fetcher import PaperFetcher
from ..tools.semantic_scholar import SemanticScholarTool, PaperInfo
from ..tools.core_api import CoreAPITool
from ..tools.pubmed import PubMedTool
from ..tools.google_scholar import GoogleScholarTool

logger = logging.getLogger(__name__)


class SourceType(Enum):
    """Academic sources to search"""
    ARXIV = "arxiv"
    SEMANTIC_SCHOLAR = "semantic_scholar"
    GOOGLE_SCHOLAR = "google_scholar"
    CORE = "core"
    PUBMED = "pubmed"
    BIORXIV = "biorxiv"
    WEB = "web"  # General web search

from ..tools.search_aggregator import SearchAggregator


@dataclass
class SearchResult:
    """A paper found during search"""
    source: SourceType
    paper_id: str
    title: str
    authors: List[str]
    abstract: str
    year: Optional[int]
    url: str
    citation_count: int
    relevance_score: float
    download_url: Optional[str] = None
    arxiv_id: Optional[str] = None
    doi: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source.value,
            "paper_id": self.paper_id,
            "title": self.title,
            "authors": self.authors,
            "abstract": self.abstract[:500] if self.abstract else "",
            "year": self.year,
            "url": self.url,
            "citation_count": self.citation_count,
            "relevance_score": self.relevance_score,
            "arxiv_id": self.arxiv_id,
            "doi": self.doi
        }
    
    def get_hash(self) -> str:
        """Generate hash for deduplication based on title"""
        normalized_title = re.sub(r'[^\w\s]', '', self.title.lower())
        return hashlib.md5(normalized_title.encode()).hexdigest()


@dataclass
class SearchSummary:
    """Summary of search across all sources"""
    queries_used: List[str]
    total_results: int
    results_by_source: Dict[str, int]
    papers: List[SearchResult]
    deduplicated: bool
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "queries_used": self.queries_used,
            "total_results": self.total_results,
            "results_by_source": self.results_by_source,
            "papers": [p.to_dict() for p in self.papers],
            "deduplicated": self.deduplicated
        }


class WebCrawlerAgent(BaseAgent):
    """
    Agent for discovering academic papers across multiple sources.
    
    Features:
    - Parallel search across arXiv, Semantic Scholar, CORE, PubMed, Google Scholar
    - Result deduplication
    - Relevance ranking
    - Paper download coordination
    
    Example usage:
        crawler = WebCrawlerAgent()
        results = crawler.search(["transformer architecture"], sources=[SourceType.ARXIV, SourceType.CORE])
    """
    
    def __init__(self, download_dir: str = "data/downloads"):
        super().__init__(name="WebCrawlerAgent")
        self.paper_fetcher = PaperFetcher(download_dir=download_dir)
        self.semantic_scholar = SemanticScholarTool()
        self.core_api = CoreAPITool()
        self.pubmed = PubMedTool()
        self.google_scholar = GoogleScholarTool()
        self._arxiv_client = None
    
    @property
    def arxiv_client(self):
        """Lazy load arxiv client"""
        if self._arxiv_client is None:
            try:
                import arxiv
                self._arxiv_client = arxiv.Client()
            except ImportError:
                logger.warning("arxiv package not installed")
        return self._arxiv_client

    
    def process(
        self,
        queries: List[str],
        max_results_per_query: int = 10,
        max_total: int = 30,
        sources: List[SourceType] = None
    ) -> AgentResponse:
        """
        Search for papers across multiple sources.
        
        Args:
            queries: List of search queries
            max_results_per_query: Max results per query per source
            max_total: Maximum total papers to return
            sources: Which sources to search
            
        Returns:
            AgentResponse with SearchSummary
        """
        if sources is None:
            sources = [SourceType.ARXIV, SourceType.SEMANTIC_SCHOLAR]
        
        logger.info(f"Searching {len(queries)} queries across {len(sources)} sources")
        
        all_results = []
        results_by_source = {}
        
        try:
            # Search each source
            for source in sources:
                source_results = self._search_source(source, queries, max_results_per_query)
                all_results.extend(source_results)
                results_by_source[source.value] = len(source_results)
                logger.info(f"Found {len(source_results)} from {source.value}")
            
            # Deduplicate
            unique_results = self._deduplicate(all_results)
            logger.info(f"After deduplication: {len(unique_results)} papers")
            
            # Rank by relevance
            ranked_results = self._rank_results(unique_results, queries)
            
            # Limit to max_total
            final_results = ranked_results[:max_total]
            
            summary = SearchSummary(
                queries_used=queries,
                total_results=len(final_results),
                results_by_source=results_by_source,
                papers=final_results,
                deduplicated=True
            )
            
            return AgentResponse(
                content=f"Found {len(final_results)} papers across {len(sources)} sources",
                metadata=summary.to_dict(),
                sources=[s.value for s in sources],
                confidence=0.9 if final_results else 0.3
            )
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return AgentResponse(
                content=f"Search failed: {str(e)}",
                metadata={"error": str(e)},
                sources=[],
                confidence=0.0
            )
    
    def _search_source(
        self,
        source: SourceType,
        queries: List[str],
        max_per_query: int
    ) -> List[SearchResult]:
        """Search a single source with multiple queries"""
        results = []
        
        if source == SourceType.ARXIV:
            results = self._search_arxiv(queries, max_per_query)
        elif source == SourceType.SEMANTIC_SCHOLAR:
            results = self._search_semantic_scholar(queries, max_per_query)
        elif source == SourceType.CORE:
            results = self._search_core(queries, max_per_query)
        elif source == SourceType.PUBMED:
            results = self._search_pubmed(queries, max_per_query)
        elif source == SourceType.GOOGLE_SCHOLAR:
            results = self._search_google_scholar(queries, max_per_query)
        elif source == SourceType.BIORXIV:
            results = self._search_biorxiv(queries, max_per_query)
        elif source == SourceType.WEB:
            results = self._search_web(queries, max_per_query)
        
        return results

    def _search_web(
        self,
        queries: List[str],
        max_per_query: int
    ) -> List[SearchResult]:
        """Search the general web using the sentient multi-engine SearchAggregator.
        
        Features: Reflective reasoning, self-correction, and information clustering.
        """
        results = []
        if not hasattr(self, '_search_aggregator'):
            self._search_aggregator = SearchAggregator()

        async def _do_smart_search(q):
            return await self._search_aggregator.smart_search(q, context="research")

        for query in queries:
            try:
                # Run the sentient loop synchronously via new event loop
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                agg_results = loop.run_until_complete(_do_smart_search(query))
                loop.close()
                
                for r in agg_results:
                    results.append(SearchResult(
                        source=SourceType.WEB,
                        paper_id=f"web_{hash(r.link) % 100000}",
                        title=r.title,
                        authors=[],
                        abstract=r.snippet,
                        year=None,
                        url=r.link,
                        citation_count=0,
                        relevance_score=0.6,
                        download_url=None
                    ))
                    
                if agg_results:
                    logger.info(f"Sentient web discovery complete: {len(agg_results)} results for '{query}'")
                else:
                    logger.warning(f"Sentient search returned no results for '{query}'")
                    
            except Exception as e:
                logger.error(f"Sentient web search error for '{query}': {e}")

        logger.info(f"Web discovery complete: {len(results)} total results")
        return results

    
    def _search_arxiv(
        self,
        queries: List[str],
        max_per_query: int
    ) -> List[SearchResult]:
        """Search arXiv for papers"""
        results = []
        
        if not self.arxiv_client:
            logger.warning("arXiv client not available")
            return results
        
        import arxiv
        
        for query in queries:
            try:
                search = arxiv.Search(
                    query=query,
                    max_results=max_per_query,
                    sort_by=arxiv.SortCriterion.Relevance
                )
                
                for paper in self.arxiv_client.results(search):
                    result = SearchResult(
                        source=SourceType.ARXIV,
                        paper_id=paper.entry_id.split('/')[-1],
                        title=paper.title,
                        authors=[a.name for a in paper.authors][:5],
                        abstract=paper.summary or "",
                        year=paper.published.year if paper.published else None,
                        url=paper.entry_id,
                        citation_count=0,  # arXiv doesn't have citation count
                        relevance_score=0.8,  # Will be recalculated
                        download_url=paper.pdf_url,
                        arxiv_id=paper.entry_id.split('/')[-1],
                        doi=paper.doi
                    )
                    results.append(result)
                    
            except Exception as e:
                logger.error(f"arXiv search error for '{query}': {e}")
        
        return results
    
    def _search_semantic_scholar(
        self,
        queries: List[str],
        max_per_query: int
    ) -> List[SearchResult]:
        """Search Semantic Scholar for papers"""
        results = []
        
        for query in queries:
            try:
                papers = self.semantic_scholar.search_papers(query, limit=max_per_query)
                
                for paper in papers:
                    result = SearchResult(
                        source=SourceType.SEMANTIC_SCHOLAR,
                        paper_id=paper.paper_id,
                        title=paper.title,
                        authors=paper.authors[:5],
                        abstract=paper.abstract or "",
                        year=paper.year,
                        url=paper.url or f"https://www.semanticscholar.org/paper/{paper.paper_id}",
                        citation_count=paper.citation_count,
                        relevance_score=0.7,  # Will be recalculated
                        arxiv_id=paper.arxiv_id,
                        doi=paper.doi
                    )
                    results.append(result)
                    
            except Exception as e:
                logger.error(f"Semantic Scholar search error for '{query}': {e}")
        
        return results
    
    def _search_core(
        self,
        queries: List[str],
        max_per_query: int
    ) -> List[SearchResult]:
        """Search CORE for papers (async wrapper)"""
        results = []
        
        async def _do_search():
            search_results = []
            for query in queries:
                try:
                    papers = await self.core_api.search(query, limit=max_per_query)
                    for paper in papers:
                        result = SearchResult(
                            source=SourceType.CORE,
                            paper_id=paper.core_id,
                            title=paper.title,
                            authors=paper.authors[:5],
                            abstract=paper.abstract or "",
                            year=paper.year,
                            url=f"https://core.ac.uk/works/{paper.core_id}",
                            citation_count=paper.citation_count,
                            relevance_score=0.7,
                            download_url=paper.download_url,
                            doi=paper.doi
                        )
                        search_results.append(result)
                except Exception as e:
                    logger.error(f"CORE search error for '{query}': {e}")
            return search_results
        
        try:
            loop = asyncio.new_event_loop()
            results = loop.run_until_complete(_do_search())
            loop.close()
        except Exception as e:
            logger.error(f"CORE search failed: {e}")
        
        return results
    
    def _search_pubmed(
        self,
        queries: List[str],
        max_per_query: int
    ) -> List[SearchResult]:
        """Search PubMed/PMC for papers"""
        results = []
        
        async def _do_search():
            search_results = []
            for query in queries:
                try:
                    papers = await self.pubmed.search(query, limit=max_per_query)
                    for paper in papers:
                        result = SearchResult(
                            source=SourceType.PUBMED,
                            paper_id=paper.pmid,
                            title=paper.title,
                            authors=paper.authors[:5],
                            abstract=paper.abstract or "",
                            year=paper.year,
                            url=f"https://pubmed.ncbi.nlm.nih.gov/{paper.pmid}/",
                            citation_count=0,  # PubMed doesn't return citation count
                            relevance_score=0.7,
                            download_url=paper.download_url,
                            doi=paper.doi
                        )
                        search_results.append(result)
                except Exception as e:
                    logger.error(f"PubMed search error for '{query}': {e}")
            return search_results
        
        try:
            loop = asyncio.new_event_loop()
            results = loop.run_until_complete(_do_search())
            loop.close()
        except Exception as e:
            logger.error(f"PubMed search failed: {e}")
        
        return results
    
    def _search_google_scholar(
        self,
        queries: List[str],
        max_per_query: int
    ) -> List[SearchResult]:
        """Search Google Scholar for papers"""
        results = []
        
        async def _do_search():
            search_results = []
            for query in queries:
                try:
                    papers = await self.google_scholar.search(query, limit=max_per_query)
                    for paper in papers:
                        result = SearchResult(
                            source=SourceType.GOOGLE_SCHOLAR,
                            paper_id=paper.scholar_id,
                            title=paper.title,
                            authors=paper.authors[:5],
                            abstract=paper.abstract or "",
                            year=paper.year,
                            url=paper.url,
                            citation_count=paper.citation_count,
                            relevance_score=0.7,
                            download_url=paper.pdf_url
                        )
                        search_results.append(result)
                except Exception as e:
                    logger.error(f"Google Scholar search error for '{query}': {e}")
            return search_results
        
        try:
            loop = asyncio.new_event_loop()
            results = loop.run_until_complete(_do_search())
            loop.close()
        except Exception as e:
            logger.error(f"Google Scholar search failed: {e}")
        
        return results
    
    def _search_biorxiv(
        self,
        queries: List[str],
        max_per_query: int
    ) -> List[SearchResult]:
        """Search bioRxiv/medRxiv for preprints (via arXiv-style query)"""
        # bioRxiv uses Semantic Scholar or direct search
        # We'll use Semantic Scholar with venue filter for now
        results = []
        
        for query in queries:
            try:
                # Add bioRxiv/medRxiv to query
                biorxiv_query = f"{query} (bioRxiv OR medRxiv)"
                papers = self.semantic_scholar.search_papers(biorxiv_query, limit=max_per_query)
                
                for paper in papers:
                    # Filter to only bioRxiv/medRxiv papers
                    if paper.arxiv_id or "rxiv" not in (paper.url or "").lower():
                        continue
                    
                    result = SearchResult(
                        source=SourceType.BIORXIV,
                        paper_id=paper.paper_id,
                        title=paper.title,
                        authors=paper.authors[:5],
                        abstract=paper.abstract or "",
                        year=paper.year,
                        url=paper.url or "",
                        citation_count=paper.citation_count,
                        relevance_score=0.7,
                        doi=paper.doi
                    )
                    results.append(result)
                    
            except Exception as e:
                logger.error(f"bioRxiv search error for '{query}': {e}")
        
        return results

    
    def _deduplicate(self, results: List[SearchResult]) -> List[SearchResult]:
        """Remove duplicate papers based on title similarity"""
        seen_hashes = set()
        unique_results = []
        
        for result in results:
            paper_hash = result.get_hash()
            if paper_hash not in seen_hashes:
                seen_hashes.add(paper_hash)
                unique_results.append(result)
            else:
                # If duplicate found, keep the one with more citation info
                for i, existing in enumerate(unique_results):
                    if existing.get_hash() == paper_hash:
                        if result.citation_count > existing.citation_count:
                            unique_results[i] = result
                        break
        
        return unique_results
    
    def _rank_results(
        self,
        results: List[SearchResult],
        queries: List[str]
    ) -> List[SearchResult]:
        """Rank results by relevance to queries"""
        query_terms = set()
        for q in queries:
            query_terms.update(q.lower().split())
        
        for result in results:
            score = 0.0
            
            # Title match score
            title_lower = result.title.lower()
            for term in query_terms:
                if term in title_lower:
                    score += 0.3
            
            # Recency score (prefer recent papers)
            if result.year:
                if result.year >= 2024:
                    score += 0.3
                elif result.year >= 2023:
                    score += 0.25
                elif result.year >= 2022:
                    score += 0.2
                elif result.year >= 2020:
                    score += 0.1
            
            # Citation score (normalized)
            if result.citation_count > 100:
                score += 0.3
            elif result.citation_count > 50:
                score += 0.2
            elif result.citation_count > 10:
                score += 0.1
            
            # Abstract match score
            if result.abstract:
                abstract_lower = result.abstract.lower()
                for term in query_terms:
                    if term in abstract_lower:
                        score += 0.05
            
            result.relevance_score = min(score, 1.0)
        
        # Sort by relevance score
        return sorted(results, key=lambda x: x.relevance_score, reverse=True)
    
    def download_papers(
        self,
        results: List[SearchResult],
        max_download: int = 10
    ) -> List[Tuple[SearchResult, Optional[str]]]:
        """
        Download PDFs for top papers.
        
        Args:
            results: Search results to download
            max_download: Maximum papers to download
            
        Returns:
            List of (SearchResult, filepath) tuples
        """
        downloads = []
        
        for result in results[:max_download]:
            filepath = None
            
            # Try arXiv download first (most reliable)
            if result.arxiv_id:
                try:
                    filepath, _ = self.paper_fetcher.fetch(result.arxiv_id)
                    logger.info(f"Downloaded: {result.title[:50]}...")
                except Exception as e:
                    logger.error(f"Download failed for {result.arxiv_id}: {e}")
            
            # Try download URL if available
            elif result.download_url:
                try:
                    filepath, _ = self.paper_fetcher.fetch(result.download_url)
                except Exception as e:
                    logger.error(f"Download failed for {result.download_url}: {e}")
            
            downloads.append((result, filepath))
        
        logger.info(f"Downloaded {sum(1 for _, f in downloads if f)} / {len(downloads)} papers")
        return downloads
    
    def get_paper_details(self, paper_id: str, source: SourceType) -> Optional[PaperInfo]:
        """Get detailed info for a specific paper"""
        if source == SourceType.SEMANTIC_SCHOLAR:
            return self.semantic_scholar.get_paper(paper_id)
        return None
    
    def get_related_papers(
        self,
        paper_id: str,
        limit: int = 5
    ) -> List[SearchResult]:
        """Get papers related to a specific paper"""
        recommendations = self.semantic_scholar.get_recommendations(paper_id, limit)
        
        results = []
        for paper in recommendations:
            result = SearchResult(
                source=SourceType.SEMANTIC_SCHOLAR,
                paper_id=paper.paper_id,
                title=paper.title,
                authors=paper.authors[:5],
                abstract=paper.abstract or "",
                year=paper.year,
                url=paper.url or "",
                citation_count=paper.citation_count,
                relevance_score=0.7,
                arxiv_id=paper.arxiv_id,
                doi=paper.doi
            )
            results.append(result)
        
        return results
