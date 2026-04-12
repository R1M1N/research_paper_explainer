"""
Unified Research Search Aggregator

Combines ALL available sources:
- arXiv (preprints)
- Semantic Scholar (citations/references)
- CORE API (open access)
- PubMed (biomedical)
- Google Scholar (web discovery)
- Papers With Code (implementations)
- GitHub (code repositories)
- Hugging Face (models/datasets/papers)

Deduplicates results by DOI/arXiv ID and ranks by relevance.
"""

import logging
import asyncio
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set
from concurrent.futures import ThreadPoolExecutor
import hashlib

logger = logging.getLogger(__name__)

# Import all search tools
from .arxiv_api import ArxivAPITool
from .semantic_scholar import SemanticScholarTool
from .core_api import CoreAPITool
from .pubmed import PubMedTool
from .google_scholar import GoogleScholarTool
from .papers_with_code import PapersWithCodeTool
from .github_api import GitHubAPITool
from .huggingface_api import HuggingFaceAPITool


@dataclass
class UnifiedSearchResult:
    """Unified search result across all sources"""
    id: str
    title: str
    authors: List[str]
    abstract: str
    published: str
    pdf_url: Optional[str]
    source: str
    source_ids: Dict[str, str]  # {arxiv: "2301.07041", doi: "10.xxx", etc.}
    citation_count: int = 0
    code_url: Optional[str] = None
    relevance_score: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "authors": self.authors,
            "abstract": self.abstract,
            "published": self.published,
            "pdf_url": self.pdf_url,
            "source": self.source,
            "source_ids": self.source_ids,
            "citation_count": self.citation_count,
            "code_url": self.code_url,
            "relevance_score": self.relevance_score,
            "metadata": self.metadata
        }


class UnifiedSearchAggregator:
    """
    Unified search across all research sources.
    
    Usage:
        aggregator = UnifiedSearchAggregator()
        results = await aggregator.search("transformer attention mechanism")
        results = await aggregator.search_with_code("YOLO object detection")
    """
    
    def __init__(
        self,
        core_api_key: Optional[str] = None,
        github_token: Optional[str] = None,
        hf_token: Optional[str] = None
    ):
        # Initialize all tools
        self.arxiv = ArxivAPITool()
        self.semantic_scholar = SemanticScholarTool()
        self.core_api = CoreAPITool(api_key=core_api_key)
        self.pubmed = PubMedTool()
        self.google_scholar = GoogleScholarTool()
        self.papers_with_code = PapersWithCodeTool()
        self.github = GitHubAPITool(token=github_token)
        self.huggingface = HuggingFaceAPITool(token=hf_token)
        
        # Source priority (higher = more reliable)
        self.source_priority = {
            "arxiv": 10,
            "semantic_scholar": 9,
            "papers_with_code": 8,
            "huggingface_papers": 8,
            "core": 7,
            "pubmed": 7,
            "google_scholar": 6,
        }
        
        logger.info("UnifiedSearchAggregator initialized with all sources")
    
    async def search(
        self,
        query: str,
        sources: List[str] = None,
        max_results: int = 20,
        include_code: bool = True
    ) -> List[UnifiedSearchResult]:
        """
        Search across all sources.
        
        Args:
            query: Search query
            sources: List of sources to search (None = all)
            max_results: Maximum results to return
            include_code: Whether to also search for code implementations
            
        Returns:
            Deduplicated, ranked list of results
        """
        if sources is None:
            sources = ["arxiv", "semantic_scholar", "papers_with_code", "huggingface", "core", "pubmed"]
        
        all_results = []
        
        # Execute searches in parallel
        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = {}
            
            if "arxiv" in sources:
                futures["arxiv"] = executor.submit(self._search_arxiv, query, max_results)
            if "semantic_scholar" in sources:
                futures["semantic_scholar"] = executor.submit(self._search_semantic_scholar, query, max_results)
            if "papers_with_code" in sources:
                futures["papers_with_code"] = executor.submit(self._search_pwc, query, max_results)
            if "huggingface" in sources:
                futures["huggingface"] = executor.submit(self._search_huggingface, query, max_results)
            if "core" in sources:
                futures["core"] = executor.submit(self._search_core, query, max_results)
            if "pubmed" in sources:
                futures["pubmed"] = executor.submit(self._search_pubmed, query, max_results)
            if "google_scholar" in sources:
                futures["google_scholar"] = executor.submit(self._search_google_scholar, query, max_results)
            
            for source, future in futures.items():
                try:
                    results = future.result(timeout=30)
                    all_results.extend(results)
                    logger.info(f"Got {len(results)} results from {source}")
                except Exception as e:
                    logger.warning(f"Search failed for {source}: {e}")
        
        # Deduplicate results
        deduplicated = self._deduplicate(all_results)
        
        # Add code links if requested
        if include_code:
            deduplicated = await self._enrich_with_code(deduplicated, query)
        
        # Sort by relevance score
        deduplicated.sort(key=lambda x: x.relevance_score, reverse=True)
        
        return deduplicated[:max_results]
    
    async def search_with_code(
        self,
        query: str,
        max_results: int = 20
    ) -> List[UnifiedSearchResult]:
        """
        Search papers AND find code implementations.
        """
        results = await self.search(query, max_results=max_results, include_code=True)
        
        # Also search GitHub directly
        github_repos = self.github.search_repos(query, per_page=10)
        
        # Attach GitHub repos to matching papers or add as standalone
        for repo in github_repos:
            # Try to match to existing paper by title similarity
            matched = False
            for result in results:
                if self._title_similarity(result.title, repo.name) > 0.5:
                    result.code_url = repo.url
                    result.metadata["github"] = repo.to_dict()
                    matched = True
                    break
            
            if not matched:
                # Add as standalone result
                results.append(UnifiedSearchResult(
                    id=f"github_{repo.full_name}",
                    title=repo.name,
                    authors=[repo.owner],
                    abstract=repo.description,
                    published=repo.updated_at,
                    pdf_url=None,
                    source="github",
                    source_ids={"github": repo.full_name},
                    citation_count=repo.stars,
                    code_url=repo.url,
                    relevance_score=repo.stars / 1000,  # Normalize stars
                    metadata={"github": repo.to_dict()}
                ))
        
        return results[:max_results]
    
    async def find_related_papers(
        self,
        paper_id: str,
        source: str = "arxiv",
        max_results: int = 10
    ) -> List[UnifiedSearchResult]:
        """
        Find papers related to a given paper.
        """
        results = []
        
        if source == "arxiv":
            # Get the paper first
            paper = self.arxiv.get_paper(paper_id)
            if paper:
                # Search for similar papers using title keywords
                keywords = " ".join(paper.title.split()[:5])
                results = await self.search(keywords, max_results=max_results)
        
        elif source == "semantic_scholar":
            # Use Semantic Scholar recommendations
            try:
                recs = self.semantic_scholar.get_recommendations(paper_id, max_results)
                for p in recs:
                    results.append(self._convert_s2_paper(p))
            except Exception as e:
                logger.warning(f"S2 recommendations failed: {e}")
                # Fallback to search
                paper = self.semantic_scholar.get_paper(paper_id)
                if paper:
                    results = await self.search(paper.title, max_results=max_results)
        
        return results
    
    async def find_implementations(
        self,
        paper_title: str,
        max_results: int = 10
    ) -> List[Dict]:
        """
        Find code implementations for a paper.
        """
        implementations = []
        
        # Search Papers With Code
        pwc_results = self.papers_with_code.search(paper_title, items_per_page=5)
        for pwc in pwc_results:
            if pwc.repository_url:
                implementations.append({
                    "source": "papers_with_code",
                    "url": pwc.repository_url,
                    "paper_url": pwc.url_abs,
                    "arxiv_id": pwc.arxiv_id
                })
            # Also get repos from PWC
            if pwc.id:
                repos = self.papers_with_code.get_paper_repos(pwc.id)
                for r in repos[:3]:
                    implementations.append({
                        "source": "papers_with_code_repo",
                        "url": r.url,
                        "stars": r.stars,
                        "is_official": r.is_official,
                        "framework": r.framework
                    })
        
        # Search GitHub directly
        github_repos = self.github.search_ml_implementations(paper_title)
        for repo in github_repos:
            implementations.append({
                "source": "github",
                "url": repo.url,
                "stars": repo.stars,
                "language": repo.language,
                "description": repo.description
            })
        
        # Search Hugging Face
        hf_models = self.huggingface.search_models(paper_title, limit=5)
        for model in hf_models:
            implementations.append({
                "source": "huggingface",
                "url": f"https://huggingface.co/{model.model_id}",
                "model_id": model.model_id,
                "downloads": model.downloads,
                "pipeline_tag": model.pipeline_tag
            })
        
        return implementations[:max_results]
    
    # ===== Source-specific search methods =====
    
    def _search_arxiv(self, query: str, max_results: int) -> List[UnifiedSearchResult]:
        papers = self.arxiv.search(query, max_results=max_results)
        return [self._convert_arxiv_paper(p) for p in papers]
    
    def _search_semantic_scholar(self, query: str, max_results: int) -> List[UnifiedSearchResult]:
        papers = self.semantic_scholar.search_papers(query, limit=max_results)
        return [self._convert_s2_paper(p) for p in papers]
    
    def _search_pwc(self, query: str, max_results: int) -> List[UnifiedSearchResult]:
        papers = self.papers_with_code.search(query, items_per_page=max_results)
        return [self._convert_pwc_paper(p) for p in papers]
    
    def _search_huggingface(self, query: str, max_results: int) -> List[UnifiedSearchResult]:
        papers = self.huggingface.get_daily_papers(limit=max_results)
        # Filter by query relevance
        filtered = [p for p in papers if query.lower() in p.title.lower() or query.lower() in p.summary.lower()]
        if not filtered:
            filtered = papers[:max_results // 2]  # Return some results anyway
        return [self._convert_hf_paper(p) for p in filtered]
    
    def _search_core(self, query: str, max_results: int) -> List[UnifiedSearchResult]:
        loop = asyncio.new_event_loop()
        try:
            papers = loop.run_until_complete(self.core_api.search(query, limit=max_results))
            return [self._convert_core_paper(p) for p in papers]
        finally:
            loop.close()
    
    def _search_pubmed(self, query: str, max_results: int) -> List[UnifiedSearchResult]:
        loop = asyncio.new_event_loop()
        try:
            papers = loop.run_until_complete(self.pubmed.search(query, max_results=max_results))
            return [self._convert_pubmed_paper(p) for p in papers]
        finally:
            loop.close()
    
    def _search_google_scholar(self, query: str, max_results: int) -> List[UnifiedSearchResult]:
        try:
            papers = self.google_scholar.search(query, num_results=max_results)
            return [self._convert_gs_paper(p) for p in papers]
        except Exception as e:
            logger.warning(f"Google Scholar search failed: {e}")
            return []
    
    # ===== Conversion methods =====
    
    def _convert_arxiv_paper(self, p) -> UnifiedSearchResult:
        return UnifiedSearchResult(
            id=f"arxiv_{p.arxiv_id}",
            title=p.title,
            authors=p.authors,
            abstract=p.abstract,
            published=p.published,
            pdf_url=p.pdf_url,
            source="arxiv",
            source_ids={"arxiv": p.arxiv_id, "doi": p.doi} if p.doi else {"arxiv": p.arxiv_id},
            relevance_score=self.source_priority["arxiv"]
        )
    
    def _convert_s2_paper(self, p) -> UnifiedSearchResult:
        source_ids = {"semantic_scholar": p.paper_id}
        if p.arxiv_id:
            source_ids["arxiv"] = p.arxiv_id
        if p.doi:
            source_ids["doi"] = p.doi
        
        pdf_url = None
        if p.arxiv_id:
            pdf_url = f"https://arxiv.org/pdf/{p.arxiv_id}.pdf"
        
        return UnifiedSearchResult(
            id=f"s2_{p.paper_id}",
            title=p.title,
            authors=p.authors,
            abstract=p.abstract or "",
            published=str(p.year) if p.year else "",
            pdf_url=pdf_url,
            source="semantic_scholar",
            source_ids=source_ids,
            citation_count=p.citation_count,
            relevance_score=self.source_priority["semantic_scholar"] + (p.citation_count / 1000)
        )
    
    def _convert_pwc_paper(self, p) -> UnifiedSearchResult:
        source_ids = {"papers_with_code": p.id}
        if p.arxiv_id:
            source_ids["arxiv"] = p.arxiv_id
        
        return UnifiedSearchResult(
            id=f"pwc_{p.id}",
            title=p.title,
            authors=p.authors,
            abstract=p.abstract,
            published=p.published,
            pdf_url=p.pdf_url,
            source="papers_with_code",
            source_ids=source_ids,
            code_url=p.repository_url,
            relevance_score=self.source_priority["papers_with_code"],
            metadata={"tasks": p.tasks, "methods": p.methods}
        )
    
    def _convert_hf_paper(self, p) -> UnifiedSearchResult:
        source_ids = {"huggingface": p.paper_id}
        if p.arxiv_id:
            source_ids["arxiv"] = p.arxiv_id
        
        return UnifiedSearchResult(
            id=f"hf_{p.paper_id}",
            title=p.title,
            authors=p.authors,
            abstract=p.summary,
            published=p.published_at,
            pdf_url=p.to_dict().get("pdf_url"),
            source="huggingface_papers",
            source_ids=source_ids,
            relevance_score=self.source_priority["huggingface_papers"] + (p.upvotes / 100),
            metadata={"upvotes": p.upvotes}
        )
    
    def _convert_core_paper(self, p) -> UnifiedSearchResult:
        source_ids = {"core": p.core_id}
        if p.doi:
            source_ids["doi"] = p.doi
        
        return UnifiedSearchResult(
            id=f"core_{p.core_id}",
            title=p.title,
            authors=p.authors,
            abstract=p.abstract,
            published=str(p.year) if p.year else "",
            pdf_url=p.download_url,
            source="core",
            source_ids=source_ids,
            citation_count=p.citation_count,
            relevance_score=self.source_priority["core"]
        )
    
    def _convert_pubmed_paper(self, p) -> UnifiedSearchResult:
        source_ids = {"pubmed": p.pmid}
        if hasattr(p, 'doi') and p.doi:
            source_ids["doi"] = p.doi
        
        return UnifiedSearchResult(
            id=f"pubmed_{p.pmid}",
            title=p.title,
            authors=p.authors,
            abstract=p.abstract,
            published=p.pub_date,
            pdf_url=p.pmc_url if hasattr(p, 'pmc_url') else None,
            source="pubmed",
            source_ids=source_ids,
            relevance_score=self.source_priority["pubmed"]
        )
    
    def _convert_gs_paper(self, p) -> UnifiedSearchResult:
        return UnifiedSearchResult(
            id=f"gs_{hashlib.md5(p.title.encode()).hexdigest()[:10]}",
            title=p.title,
            authors=p.authors if hasattr(p, 'authors') else [],
            abstract=p.snippet if hasattr(p, 'snippet') else "",
            published=str(p.year) if hasattr(p, 'year') and p.year else "",
            pdf_url=p.pdf_url if hasattr(p, 'pdf_url') else None,
            source="google_scholar",
            source_ids={},
            citation_count=p.citations if hasattr(p, 'citations') else 0,
            relevance_score=self.source_priority["google_scholar"]
        )
    
    # ===== Helper methods =====
    
    def _deduplicate(self, results: List[UnifiedSearchResult]) -> List[UnifiedSearchResult]:
        """Deduplicate results by arXiv ID, DOI, or title similarity"""
        seen_arxiv = set()
        seen_doi = set()
        seen_titles = set()
        unique = []
        
        for result in results:
            # Check arXiv ID
            arxiv_id = result.source_ids.get("arxiv")
            if arxiv_id:
                if arxiv_id in seen_arxiv:
                    continue
                seen_arxiv.add(arxiv_id)
            
            # Check DOI
            doi = result.source_ids.get("doi")
            if doi:
                if doi in seen_doi:
                    continue
                seen_doi.add(doi)
            
            # Check title similarity
            title_key = self._normalize_title(result.title)
            if title_key in seen_titles:
                continue
            seen_titles.add(title_key)
            
            unique.append(result)
        
        return unique
    
    def _normalize_title(self, title: str) -> str:
        """Normalize title for deduplication"""
        import re
        # Remove punctuation, lowercase, take first 50 chars
        normalized = re.sub(r'[^\w\s]', '', title.lower())
        return normalized[:50]
    
    def _title_similarity(self, title1: str, title2: str) -> float:
        """Simple title similarity score"""
        words1 = set(self._normalize_title(title1).split())
        words2 = set(self._normalize_title(title2).split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1 & words2
        union = words1 | words2
        
        return len(intersection) / len(union)
    
    async def _enrich_with_code(
        self,
        results: List[UnifiedSearchResult],
        query: str
    ) -> List[UnifiedSearchResult]:
        """Add code links to results"""
        for result in results:
            if result.code_url:
                continue  # Already has code
            
            # Check Papers With Code
            if result.source_ids.get("arxiv"):
                pwc_results = self.papers_with_code.search(result.title, items_per_page=1)
                for pwc in pwc_results:
                    if pwc.repository_url and self._title_similarity(result.title, pwc.title) > 0.7:
                        result.code_url = pwc.repository_url
                        break
        
        return results


# Convenience function
async def unified_search(query: str, max_results: int = 20) -> List[Dict]:
    """Quick unified search across all sources"""
    aggregator = UnifiedSearchAggregator()
    results = await aggregator.search(query, max_results=max_results)
    return [r.to_dict() for r in results]
