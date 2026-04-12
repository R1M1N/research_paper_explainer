"""
🔍 Search Fusion — Sentient Unified Search
============================================

Merges the 3 search implementations into a single pipeline:

    1. SearchAggregator  — sentient reasoning + intent detection + retry + failover
    2. UnifiedSearchAggregator — 7+ source coverage (CORE, PubMed, Google Scholar, GitHub, HF)
    3. ScoutAgent — recursive Breadth×Depth deep research

This module provides:
    - FusedSearchEngine: single entry point combining all 3 approaches
    - Smart routing: simple queries → SearchAggregator, broad discovery → Unified, 
      deep exploration → Scout
    - Gap-driven search: PaperSemanticGraph audit triggers feed back as new queries
    - find_implementations() and find_related_papers() from unified_search ported here

REGISTERED ACTIONS (via ActionBridge):
    - "search_web"      → already registered (SearchAggregator)
    - "deep_scout"      → ScoutAgent recursive BxD research
    - "search_unified"  → UnifiedSearchAggregator with full source coverage
    - "search_with_gap_fill" → Smart search + graph audit gap filling

Usage:
    engine = FusedSearchEngine()
    results = await engine.search("transformer attention mechanism")
    deep = await engine.deep_scout("multi-agent coordination", breadth=3, depth=2)
    gaps = await engine.fill_gaps(paper_graph)
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, TYPE_CHECKING

logger = logging.getLogger(__name__)


# =============================================================================
# LAZY IMPORTS
# =============================================================================

class _LazySearchBackends:
    """Lazy initialization of search backends."""

    def __init__(self):
        self._search_agg = None
        self._unified_agg = None
        self._scout = None
        self._graph = None
        self._init_attempted: Dict[str, bool] = {}

    @property
    def search_aggregator(self):
        if self._search_agg is None and not self._init_attempted.get("agg"):
            self._init_attempted["agg"] = True
            try:
                from backend.tools.search_aggregator import SearchAggregator
                self._search_agg = SearchAggregator()
                logger.info("✅ SearchAggregator loaded for SearchFusion")
            except Exception as e:
                logger.warning(f"⚠️ SearchAggregator unavailable: {e}")
        return self._search_agg

    @property
    def unified_aggregator(self):
        if self._unified_agg is None and not self._init_attempted.get("unified"):
            self._init_attempted["unified"] = True
            try:
                from backend.tools.unified_search import UnifiedSearchAggregator
                self._unified_agg = UnifiedSearchAggregator()
                logger.info("✅ UnifiedSearchAggregator loaded for SearchFusion")
            except Exception as e:
                logger.warning(f"⚠️ UnifiedSearchAggregator unavailable: {e}")
        return self._unified_agg

    @property
    def semantic_graph(self):
        if self._graph is None and not self._init_attempted.get("graph"):
            self._init_attempted["graph"] = True
            try:
                from backend.graph_rag import PaperSemanticGraph
                self._graph = PaperSemanticGraph()
                logger.info("✅ PaperSemanticGraph loaded for SearchFusion")
            except Exception as e:
                logger.warning(f"⚠️ PaperSemanticGraph unavailable: {e}")
        return self._graph


# =============================================================================
# RESULT TYPES
# =============================================================================

@dataclass
class FusedResult:
    """Unified result from any search backend."""
    title: str
    url: str = ""
    snippet: str = ""
    source: str = ""      # Which backend found it
    relevance: float = 0.0
    citation_count: int = 0
    code_url: Optional[str] = None
    pdf_url: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
            "source": self.source,
            "relevance": self.relevance,
            "citation_count": self.citation_count,
            "code_url": self.code_url,
            "pdf_url": self.pdf_url,
        }


# =============================================================================
# FUSED SEARCH ENGINE
# =============================================================================

class FusedSearchEngine:
    """
    Single entry point for all search operations.
    
    Routes queries through the appropriate backend(s) based on intent:
    - Simple fact queries → SearchAggregator (fast, with reasoning)
    - Broad paper discovery → UnifiedSearchAggregator (7+ sources, dedup)
    - Deep exploration → ScoutAgent (recursive BxD)
    - Gap filling → Graph audit → smart_search
    """

    def __init__(self):
        self._backends = _LazySearchBackends()
        self._search_count = 0

    # =========================================================================
    # PRIMARY SEARCH — Uses SearchAggregator (sentient mode)
    # =========================================================================

    async def search(
        self,
        query: str,
        max_results: int = 10,
        smart: bool = False,
        context: str = "general",
    ) -> List[FusedResult]:
        """
        Primary search using SearchAggregator.
        Set smart=True for the sentient reasoning loop.
        """
        self._search_count += 1
        agg = self._backends.search_aggregator
        if agg is None:
            logger.warning("SearchAggregator unavailable, trying unified fallback")
            return await self.search_unified(query, max_results=max_results)

        try:
            if smart:
                raw = await agg.smart_search(query, context=context)
            else:
                loop = asyncio.get_event_loop()
                raw = await loop.run_in_executor(
                    None, lambda: agg.search(query, max_results=max_results)
                )

            return [
                FusedResult(
                    title=r.title,
                    url=r.link,
                    snippet=r.snippet,
                    source=f"search_agg:{r.engine}",
                    relevance=r.score,
                )
                for r in raw
            ]
        except Exception as e:
            logger.error(f"search() failed: {e}")
            return []

    # =========================================================================
    # UNIFIED SEARCH — Uses all 7+ source backends
    # =========================================================================

    async def search_unified(
        self,
        query: str,
        max_results: int = 20,
        sources: Optional[List[str]] = None,
        include_code: bool = True,
    ) -> List[FusedResult]:
        """
        Broad search across all unified sources.
        Includes ArXiv, SemanticScholar, CORE, PubMed, Google Scholar, PwC, HF, GitHub.
        """
        unified = self._backends.unified_aggregator
        if unified is None:
            return []

        try:
            raw = await unified.search(
                query=query,
                sources=sources,
                max_results=max_results,
                include_code=include_code,
            )

            return [
                FusedResult(
                    title=r.title,
                    url=r.source_ids.get("url", ""),
                    snippet=r.abstract[:300] if r.abstract else "",
                    source=f"unified:{r.source}",
                    relevance=r.relevance_score,
                    citation_count=r.citation_count,
                    code_url=r.code_url,
                    pdf_url=r.pdf_url,
                    metadata=r.metadata,
                )
                for r in raw
            ]
        except Exception as e:
            logger.error(f"search_unified() failed: {e}")
            return []

    # =========================================================================
    # FIND IMPLEMENTATIONS — Ported from unified_search
    # =========================================================================

    async def find_implementations(
        self,
        paper_title: str,
        max_results: int = 10,
    ) -> List[FusedResult]:
        """Find code implementations for a paper (GitHub + PwC + HF)."""
        unified = self._backends.unified_aggregator
        if unified is None:
            return []

        try:
            raw = await unified.find_implementations(paper_title, max_results=max_results)
            return [
                FusedResult(
                    title=r.title if hasattr(r, "title") else str(r),
                    url=r.code_url if hasattr(r, "code_url") else "",
                    source="implementations",
                    relevance=r.relevance_score if hasattr(r, "relevance_score") else 0.5,
                )
                for r in raw
            ]
        except Exception as e:
            logger.error(f"find_implementations() failed: {e}")
            return []

    # =========================================================================
    # FIND RELATED — Ported from unified_search
    # =========================================================================

    async def find_related_papers(
        self,
        paper_id: str,
        source: str = "arxiv",
        max_results: int = 10,
    ) -> List[FusedResult]:
        """Find papers related to a given paper."""
        unified = self._backends.unified_aggregator
        if unified is None:
            return []

        try:
            raw = await unified.find_related_papers(paper_id, source=source, max_results=max_results)
            return [
                FusedResult(
                    title=r.title,
                    url=r.source_ids.get("url", ""),
                    snippet=r.abstract[:300] if r.abstract else "",
                    source=f"related:{r.source}",
                    relevance=r.relevance_score,
                    citation_count=r.citation_count,
                )
                for r in raw
            ]
        except Exception as e:
            logger.error(f"find_related_papers() failed: {e}")
            return []

    # =========================================================================
    # GAP-FILLING — Graph audit → smart_search
    # =========================================================================

    async def fill_gaps(
        self,
        graph=None,
        max_gap_queries: int = 5,
    ) -> Dict[str, List[FusedResult]]:
        """
        Use PaperSemanticGraph audit to find knowledge gaps,
        then run smart_search on each gap trigger.
        
        Returns:
            Dict mapping gap query → search results
        """
        g = graph or self._backends.semantic_graph
        if g is None:
            return {}

        try:
            # Run audit to get gap triggers
            if hasattr(g, "get_gap_search_triggers"):
                triggers = g.get_gap_search_triggers()
            elif hasattr(g, "run_audit"):
                audit = g.run_audit()
                triggers = audit.get("search_triggers", [])
            else:
                return {}

            # Limit triggers
            triggers = triggers[:max_gap_queries]

            gap_results: Dict[str, List[FusedResult]] = {}
            for trigger in triggers:
                query = trigger if isinstance(trigger, str) else trigger.get("query", str(trigger))
                logger.info(f"🔍 Gap-fill search: {query}")
                results = await self.search(query, smart=True, context="gap_fill")
                gap_results[query] = results

            logger.info(f"✅ Filled {len(gap_results)} knowledge gaps")
            return gap_results

        except Exception as e:
            logger.error(f"fill_gaps() failed: {e}")
            return {}

    # =========================================================================
    # DIAGNOSTICS
    # =========================================================================

    def get_status(self) -> Dict[str, Any]:
        return {
            "search_aggregator": self._backends.search_aggregator is not None,
            "unified_aggregator": self._backends.unified_aggregator is not None,
            "semantic_graph": self._backends.semantic_graph is not None,
            "total_searches": self._search_count,
        }


# =============================================================================
# ACTION REGISTRATION (called by ActionBridge)
# =============================================================================

def register_search_fusion_actions(bridge, controller) -> List[str]:
    """
    Register search fusion actions into the ActionBridge/MissionController.
    Called from ActionBridge.register_all() or externally.
    """
    import sys, os
    from pathlib import Path
    _ROOT = Path(__file__).resolve().parent.parent.parent
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from zenith_cortex.knowledge_grid.agentic_brain.core_types import ExecutionResult

    engine = FusedSearchEngine()
    actions = []

    def _make(name, success, **kw):
        return ExecutionResult(
            node_id="", action_name=name, success=success,
            result=kw.get("result"), error=kw.get("error"),
            confidence=kw.get("confidence", 0.0),
            quality_score=kw.get("quality_score", 0.0),
            execution_time_seconds=kw.get("execution_time", 0.0),
            reward=1.0 if success else 0.0,
        )

    async def _action_search_unified(name, params):
        start = time.time()
        try:
            query = params.get("query")
            if not query:
                return _make(name, False, error="Missing 'query'")
            results = await engine.search_unified(
                query, max_results=params.get("max_results", 20),
                sources=params.get("sources"), include_code=params.get("include_code", True),
            )
            return _make(name, True, result={
                "results": [r.to_dict() for r in results],
                "count": len(results),
            }, confidence=0.85, quality_score=0.8, execution_time=time.time() - start)
        except Exception as e:
            return _make(name, False, error=str(e), execution_time=time.time() - start)

    async def _action_deep_scout(name, params):
        start = time.time()
        try:
            # Delegate to ScoutAgent via ActionBridge's existing scout_research
            return await bridge._action_scout_research(name, params)
        except Exception as e:
            return _make(name, False, error=str(e), execution_time=time.time() - start)

    async def _action_fill_gaps(name, params):
        start = time.time()
        try:
            gap_results = await engine.fill_gaps(
                max_gap_queries=params.get("max_queries", 5),
            )
            flat = []
            for q, results in gap_results.items():
                for r in results:
                    d = r.to_dict()
                    d["gap_query"] = q
                    flat.append(d)
            return _make(name, True, result={
                "gaps_filled": len(gap_results),
                "total_results": len(flat),
                "results": flat[:50],
            }, confidence=0.75, quality_score=0.7, execution_time=time.time() - start)
        except Exception as e:
            return _make(name, False, error=str(e), execution_time=time.time() - start)

    async def _action_find_implementations(name, params):
        start = time.time()
        try:
            title = params.get("paper_title") or params.get("title")
            if not title:
                return _make(name, False, error="Missing 'paper_title'")
            results = await engine.find_implementations(title, params.get("max_results", 10))
            return _make(name, True, result={
                "implementations": [r.to_dict() for r in results],
                "count": len(results),
            }, confidence=0.7, quality_score=0.7, execution_time=time.time() - start)
        except Exception as e:
            return _make(name, False, error=str(e), execution_time=time.time() - start)

    # Register actions
    controller.register_action(
        name="search_unified",
        action=_action_search_unified,
        description=(
            "Search across 7+ academic sources (ArXiv, SemanticScholar, CORE, PubMed, "
            "GoogleScholar, PwC, HuggingFace, GitHub). Broader than search_web. "
            "Params: query (str), max_results (int, default=20), sources (list, optional)."
        ),
        estimated_time=20.0,
        success_probability=0.85,
    )
    actions.append("search_unified")

    controller.register_action(
        name="deep_scout",
        action=_action_deep_scout,
        description=(
            "Recursive Breadth×Depth research via ScoutAgent. Generates multiple "
            "search angles and goes deeper on promising leads. "
            "Params: query (str), breadth (int, default=3), depth (int, default=2)."
        ),
        estimated_time=120.0,
        success_probability=0.7,
    )
    actions.append("deep_scout")

    controller.register_action(
        name="search_with_gap_fill",
        action=_action_fill_gaps,
        description=(
            "Run PaperSemanticGraph audit to find knowledge gaps, then auto-search "
            "to fill them. Params: max_queries (int, default=5)."
        ),
        estimated_time=60.0,
        success_probability=0.7,
    )
    actions.append("search_with_gap_fill")

    controller.register_action(
        name="find_implementations",
        action=_action_find_implementations,
        description=(
            "Find code implementations for a paper on GitHub/PwC/HuggingFace. "
            "Params: paper_title (str, required), max_results (int, default=10)."
        ),
        estimated_time=15.0,
        success_probability=0.75,
    )
    actions.append("find_implementations")

    logger.info(f"🔍 Registered {len(actions)} search fusion actions")
    return actions
