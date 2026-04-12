"""
🔄 Graph Audit Loop — Autonomous Gap-Filling Feedback Cycle
=============================================================

Batch 4.3: Graph Audit Loop (Phase 4: Deep Understanding)

Closes the feedback loop between citation graph analysis and search:

    Audit → Gaps → Search → New Papers → Re-Audit

The loop runs automatically after each research batch and feeds
discovered gaps back into the search pipeline via SearchAggregator.

FLOW:
    1. run_audit()      → Analyze citation graph for structural gaps
    2. get_gap_triggers() → Generate search queries from gaps
    3. fill_gaps()        → Run searches and collect new papers
    4. Re-audit           → Repeat (bounded by max_iterations)

GUARD:
    - max_audit_iterations prevents infinite loops
    - diminishing-returns detector halts early if gap count stabilizes

REGISTERED ACTIONS:
    - graph_audit          → Run a full citation graph audit
    - gap_fill_search      → Search for papers to fill identified gaps
    - audit_loop           → Full autonomous audit → gap → search → re-audit loop
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, TYPE_CHECKING

import sys
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from zenith_cortex.knowledge_grid.agentic_brain.core_types import (
    ExecutionResult,
)

if TYPE_CHECKING:
    from zenith_cortex.knowledge_grid.agentic_brain.mission_controller import (
        MissionController,
    )

logger = logging.getLogger(__name__)


# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass
class AuditGap:
    """A gap identified during citation graph audit."""
    gap_type: str               # "missing_references" / "isolated_cluster" / "citation_hole" / "temporal_gap"
    description: str
    severity: float             # 0.0 - 1.0
    affected_papers: List[str]  # Paper IDs impacted
    suggested_queries: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "gap_type": self.gap_type,
            "description": self.description,
            "severity": round(self.severity, 3),
            "affected_papers": self.affected_papers,
            "suggested_queries": self.suggested_queries,
            "metadata": self.metadata,
        }


@dataclass
class AuditResult:
    """Result of a full citation graph audit."""
    timestamp: datetime
    total_papers: int
    total_citations: int
    gaps: List[AuditGap]
    graph_stats: Dict[str, Any]
    health_score: float         # 0-100 overall graph health
    iteration: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "total_papers": self.total_papers,
            "total_citations": self.total_citations,
            "gaps_found": len(self.gaps),
            "gaps": [g.to_dict() for g in self.gaps],
            "graph_stats": self.graph_stats,
            "health_score": round(self.health_score, 1),
            "iteration": self.iteration,
        }


@dataclass
class GapFillResult:
    """Result of gap-filling search."""
    query: str
    gap: AuditGap
    results_found: int
    new_papers: List[Dict[str, Any]]
    search_engine: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "gap_type": self.gap.gap_type,
            "gap_severity": self.gap.severity,
            "results_found": self.results_found,
            "new_papers_count": len(self.new_papers),
            "search_engine": self.search_engine,
        }


@dataclass
class AuditLoopResult:
    """Result of the full audit → gap → search → re-audit loop."""
    iterations_run: int
    max_iterations: int
    audits: List[AuditResult]
    gap_fills: List[GapFillResult]
    total_new_papers: int
    final_health_score: float
    early_stop_reason: Optional[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "iterations_run": self.iterations_run,
            "max_iterations": self.max_iterations,
            "audits": [a.to_dict() for a in self.audits],
            "gap_fills_count": len(self.gap_fills),
            "gap_fills": [g.to_dict() for g in self.gap_fills],
            "total_new_papers": self.total_new_papers,
            "final_health_score": round(self.final_health_score, 1),
            "early_stop_reason": self.early_stop_reason,
        }


# =============================================================================
# GRAPH AUDITOR
# =============================================================================

class GraphAuditor:
    """
    Audits a citation graph for structural gaps and generates
    search queries to fill them.

    Gap types detected:
        - missing_references: Papers with many citations but no reference data
        - isolated_cluster: Disconnected subgraphs with no cross-links
        - citation_hole: Well-cited papers missing from the graph
        - temporal_gap: Missing coverage for specific time periods
        - methodological_gap: Topics mentioned but no papers covering them
    """

    def __init__(self):
        self._citation_graph = None
        self._search_aggregator = None
        self._thought_memory = None

    @property
    def citation_graph(self):
        """Lazy-load CitationGraph."""
        if self._citation_graph is None:
            try:
                from zenith_cortex.knowledge_grid.paper_harvester.storage.citation_graph import (
                    CitationGraph,
                )
                self._citation_graph = CitationGraph()
                logger.info("✅ CitationGraph loaded for GraphAuditor")
            except Exception as e:
                logger.warning(f"⚠️ CitationGraph unavailable: {e}")
        return self._citation_graph

    @property
    def search_aggregator(self):
        """Lazy-load SearchAggregator."""
        if self._search_aggregator is None:
            try:
                from backend.tools.search_aggregator import SearchAggregator
                self._search_aggregator = SearchAggregator()
                logger.info("✅ SearchAggregator loaded for GraphAuditor")
            except Exception as e:
                logger.warning(f"⚠️ SearchAggregator unavailable: {e}")
        return self._search_aggregator

    @property
    def thought_memory(self):
        """Lazy-load ThoughtMemory."""
        if self._thought_memory is None:
            try:
                from backend.thought_memory import ThoughtMemory
                self._thought_memory = ThoughtMemory()
                logger.info("✅ ThoughtMemory loaded for GraphAuditor")
            except Exception as e:
                logger.warning(f"⚠️ ThoughtMemory unavailable: {e}")
        return self._thought_memory

    # =========================================================================
    # CORE AUDIT
    # =========================================================================

    def run_audit(
        self,
        papers: Optional[List[Dict[str, Any]]] = None,
        topic: str = "",
        iteration: int = 0,
    ) -> AuditResult:
        """
        Run a full citation graph audit.

        If papers are provided, they'll be added to the graph first.
        """
        graph = self.citation_graph

        # Add papers to graph if provided
        if papers and graph:
            for paper in papers:
                pid = paper.get("id") or paper.get("paper_id", "")
                if pid:
                    graph.add_paper(
                        paper_id=pid,
                        title=paper.get("title"),
                        year=paper.get("year"),
                        citation_count=paper.get("citation_count", 0),
                        categories=paper.get("domains", []),
                    )

        # Collect gaps
        gaps = []

        # 1. Detect missing references
        gaps.extend(self._detect_missing_references(papers or []))

        # 2. Detect isolated clusters
        if graph:
            gaps.extend(self._detect_isolated_clusters())

        # 3. Detect temporal gaps
        gaps.extend(self._detect_temporal_gaps(papers or [], topic))

        # 4. Detect citation holes
        gaps.extend(self._detect_citation_holes(papers or []))

        # 5. Detect methodological gaps
        if topic:
            gaps.extend(self._detect_methodological_gaps(papers or [], topic))

        # Sort by severity
        gaps.sort(key=lambda g: g.severity, reverse=True)

        # Graph stats
        stats = {}
        if graph:
            try:
                stats = graph.get_stats()
            except Exception:
                stats = {"error": "Could not retrieve graph stats"}

        total_papers = len(papers) if papers else stats.get("total_papers", 0)
        total_citations = stats.get("total_edges", 0)

        # Health score
        health = self._compute_health_score(total_papers, gaps)

        result = AuditResult(
            timestamp=datetime.utcnow(),
            total_papers=total_papers,
            total_citations=total_citations,
            gaps=gaps,
            graph_stats=stats,
            health_score=health,
            iteration=iteration,
        )

        # Store in ThoughtMemory
        self._store_audit_result(result, topic)

        return result

    def get_gap_triggers(
        self, audit: AuditResult, max_queries: int = 10
    ) -> List[str]:
        """
        Generate search queries from audit gaps.

        Returns up to max_queries unique search queries,
        prioritized by gap severity.
        """
        queries = []
        seen = set()

        for gap in audit.gaps:
            for query in gap.suggested_queries:
                normalized = query.strip().lower()
                if normalized not in seen:
                    seen.add(normalized)
                    queries.append(query)
                    if len(queries) >= max_queries:
                        return queries

        return queries

    async def fill_gaps(
        self,
        audit: AuditResult,
        max_queries: int = 5,
        max_results_per_query: int = 5,
    ) -> List[GapFillResult]:
        """
        Search for papers to fill identified gaps.

        Uses SearchAggregator.smart_search() for intelligent query expansion.
        """
        agg = self.search_aggregator
        if not agg:
            logger.warning("SearchAggregator unavailable — cannot fill gaps")
            return []

        results = []
        queries_seen: Set[str] = set()

        for gap in sorted(audit.gaps, key=lambda g: g.severity, reverse=True):
            for query in gap.suggested_queries[:2]:  # Max 2 queries per gap
                norm = query.strip().lower()
                if norm in queries_seen:
                    continue
                queries_seen.add(norm)

                if len(queries_seen) > max_queries:
                    break

                try:
                    # Use smart_search for reasoning-enhanced queries
                    search_results = agg.smart_search(
                        query=query,
                        context="academic research gap filling",
                    )

                    new_papers = []
                    engine_used = "smart_search"

                    if hasattr(search_results, "__iter__"):
                        for sr in search_results[:max_results_per_query]:
                            new_papers.append({
                                "title": getattr(sr, "title", str(sr)),
                                "link": getattr(sr, "link", ""),
                                "snippet": getattr(sr, "snippet", ""),
                                "engine": getattr(sr, "engine", "unknown"),
                                "source": "gap_fill",
                                "gap_type": gap.gap_type,
                            })
                            engine_used = getattr(sr, "engine", engine_used)

                    results.append(GapFillResult(
                        query=query,
                        gap=gap,
                        results_found=len(new_papers),
                        new_papers=new_papers,
                        search_engine=engine_used,
                    ))

                except Exception as e:
                    logger.warning(f"Gap fill search failed for '{query}': {e}")
                    results.append(GapFillResult(
                        query=query,
                        gap=gap,
                        results_found=0,
                        new_papers=[],
                        search_engine="failed",
                    ))

        return results

    async def audit_loop(
        self,
        papers: List[Dict[str, Any]],
        topic: str = "",
        max_iterations: int = 3,
        min_gap_improvement: float = 0.15,
    ) -> AuditLoopResult:
        """
        Full autonomous audit → gap → search → re-audit loop.

        Runs until:
            - max_iterations reached
            - No new gaps found
            - Gap count improvement falls below min_gap_improvement
        """
        audits = []
        all_gap_fills = []
        total_new_papers = 0
        early_stop = None
        current_papers = list(papers)
        prev_gap_count = float("inf")

        for iteration in range(max_iterations):
            logger.info(
                f"🔄 Audit loop iteration {iteration + 1}/{max_iterations} "
                f"({len(current_papers)} papers)"
            )

            # --- Step 1: Run audit ---
            audit = self.run_audit(
                papers=current_papers, topic=topic, iteration=iteration
            )
            audits.append(audit)

            gap_count = len(audit.gaps)
            logger.info(
                f"📊 Audit #{iteration + 1}: "
                f"{gap_count} gaps, health={audit.health_score:.1f}"
            )

            # --- Check termination ---
            if gap_count == 0:
                early_stop = "No gaps found — graph is healthy"
                break

            if iteration > 0:
                improvement = (prev_gap_count - gap_count) / max(prev_gap_count, 1)
                if improvement < min_gap_improvement:
                    early_stop = (
                        f"Diminishing returns: gap improvement "
                        f"({improvement:.1%}) below threshold "
                        f"({min_gap_improvement:.1%})"
                    )
                    break

            prev_gap_count = gap_count

            # --- Step 2: Fill gaps ---
            gap_fills = await self.fill_gaps(
                audit,
                max_queries=min(5, gap_count),
                max_results_per_query=3,
            )
            all_gap_fills.extend(gap_fills)

            # --- Step 3: Collect new papers ---
            new_papers_this_round = []
            for gf in gap_fills:
                new_papers_this_round.extend(gf.new_papers)

            total_new_papers += len(new_papers_this_round)

            if not new_papers_this_round:
                early_stop = "No new papers found in gap fill searches"
                break

            # Add new papers to the working set for re-audit
            current_papers.extend(new_papers_this_round)
            logger.info(
                f"📥 Added {len(new_papers_this_round)} new papers from gap fills"
            )

        final_health = audits[-1].health_score if audits else 0.0

        return AuditLoopResult(
            iterations_run=len(audits),
            max_iterations=max_iterations,
            audits=audits,
            gap_fills=all_gap_fills,
            total_new_papers=total_new_papers,
            final_health_score=final_health,
            early_stop_reason=early_stop,
        )

    # =========================================================================
    # GAP DETECTION METHODS
    # =========================================================================

    def _detect_missing_references(
        self, papers: List[Dict[str, Any]]
    ) -> List[AuditGap]:
        """Detect papers with many citations but no downloaded references."""
        gaps = []
        for paper in papers:
            pid = paper.get("id") or paper.get("paper_id", "")
            citations = paper.get("citation_count", 0)
            refs = paper.get("references", [])

            if citations > 50 and len(refs) == 0:
                title = paper.get("title", "Untitled")
                gaps.append(AuditGap(
                    gap_type="missing_references",
                    description=(
                        f"Paper '{title[:60]}' has {citations} citations "
                        f"but no reference data downloaded."
                    ),
                    severity=min(citations / 500.0, 1.0),
                    affected_papers=[pid],
                    suggested_queries=[
                        f'"{title[:60]}" references',
                        f'{title[:40]} related work bibliography',
                    ],
                ))

        return gaps[:5]  # Limit

    def _detect_isolated_clusters(self) -> List[AuditGap]:
        """Detect disconnected subgraphs in the citation network."""
        graph = self.citation_graph
        if not graph:
            return []

        try:
            clusters = graph.get_clusters(min_size=2)
            if len(clusters) > 1:
                gap = AuditGap(
                    gap_type="isolated_cluster",
                    description=(
                        f"Citation graph has {len(clusters)} disconnected "
                        f"clusters. Cross-linking papers may be missing."
                    ),
                    severity=min(len(clusters) / 10.0, 1.0),
                    affected_papers=[],
                    suggested_queries=[
                        "survey connecting research clusters",
                        "interdisciplinary review bridging methodologies",
                    ],
                )
                return [gap]
        except Exception as e:
            logger.debug(f"Cluster detection skipped: {e}")

        return []

    def _detect_temporal_gaps(
        self, papers: List[Dict[str, Any]], topic: str
    ) -> List[AuditGap]:
        """Detect missing time period coverage."""
        years = []
        for p in papers:
            try:
                y = int(p.get("year", 0))
                if 2000 <= y <= 2030:
                    years.append(y)
            except (ValueError, TypeError):
                pass

        if len(years) < 3:
            return []

        year_counts = Counter(years)
        min_year, max_year = min(years), max(years)

        gaps = []
        for y in range(min_year, max_year):
            if year_counts.get(y, 0) == 0 and year_counts.get(y + 1, 0) > 0:
                query_topic = topic if topic else "research"
                gaps.append(AuditGap(
                    gap_type="temporal_gap",
                    description=(
                        f"No papers from {y}. Gap between "
                        f"{y - 1} and {y + 1} coverage."
                    ),
                    severity=0.4,
                    affected_papers=[],
                    suggested_queries=[
                        f"{query_topic} {y} survey",
                        f"{query_topic} advances {y}",
                    ],
                ))

        return gaps[:3]

    def _detect_citation_holes(
        self, papers: List[Dict[str, Any]]
    ) -> List[AuditGap]:
        """Find highly cited papers that seem important but aren't in our set."""
        gaps = []

        # Check if we have highly cited papers referencing unknown works
        known_ids = {
            p.get("id") or p.get("paper_id", "") for p in papers
        }

        for paper in papers:
            refs = paper.get("references", [])
            for ref in refs:
                ref_id = ref if isinstance(ref, str) else ref.get("id", "")
                if ref_id and ref_id not in known_ids:
                    # We have a citation to an unknown paper
                    ref_title = ref.get("title", "") if isinstance(ref, dict) else ""
                    if ref_title:
                        gaps.append(AuditGap(
                            gap_type="citation_hole",
                            description=(
                                f"Referenced paper '{ref_title[:60]}' "
                                f"not in our collection."
                            ),
                            severity=0.6,
                            affected_papers=[
                                paper.get("id") or paper.get("paper_id", "")
                            ],
                            suggested_queries=[
                                f'"{ref_title[:60]}"',
                            ],
                        ))

                        if len(gaps) >= 5:
                            return gaps

        return gaps

    def _detect_methodological_gaps(
        self, papers: List[Dict[str, Any]], topic: str
    ) -> List[AuditGap]:
        """Detect mentioned but uncovered methodological approaches."""
        gaps = []

        # Collect all mentioned methods/keywords
        all_keywords = set()
        for p in papers:
            abstract = p.get("abstract", "").lower()
            for keyword_group in [
                ["attention mechanism", "self-attention", "multi-head"],
                ["reinforcement learning", "policy gradient", "reward"],
                ["generative", "diffusion", "gan", "vae"],
                ["graph neural", "gnn", "message passing"],
                ["contrastive learning", "self-supervised"],
                ["knowledge distillation", "model compression"],
                ["federated learning", "distributed"],
                ["meta-learning", "few-shot", "zero-shot"],
            ]:
                for kw in keyword_group:
                    if kw in abstract:
                        all_keywords.add(keyword_group[0])

        # Check which mentioned methods have papers explicitly about them
        for method in all_keywords:
            has_paper = any(
                method in (p.get("title", "") + " " + p.get("abstract", "")).lower()
                for p in papers
                if method in p.get("abstract", "").lower()
            )

            if not has_paper:
                gaps.append(AuditGap(
                    gap_type="methodological_gap",
                    description=(
                        f"Method '{method}' is mentioned but no "
                        f"dedicated paper covers it."
                    ),
                    severity=0.5,
                    affected_papers=[],
                    suggested_queries=[
                        f"{method} {topic} survey",
                        f"state of the art {method}",
                    ],
                ))

        return gaps[:4]

    # =========================================================================
    # HEALTH SCORING
    # =========================================================================

    def _compute_health_score(
        self, total_papers: int, gaps: List[AuditGap]
    ) -> float:
        """
        Compute an overall graph health score (0-100).
        Higher = healthier (fewer/less-severe gaps).
        """
        if total_papers == 0:
            return 0.0

        # Base score from paper count
        base = min(total_papers / 20.0, 1.0) * 40  # Max 40 from count

        # Gap penalty
        total_severity = sum(g.severity for g in gaps)
        gap_penalty = min(total_severity * 10, 60)

        return max(0, base + 60 - gap_penalty)

    # =========================================================================
    # THOUGHT MEMORY INTEGRATION
    # =========================================================================

    def _store_audit_result(
        self, audit: AuditResult, topic: str
    ) -> Optional[str]:
        """Store audit results in ThoughtMemory."""
        mem = self.thought_memory
        if not mem:
            return None

        try:
            content = (
                f"## Graph Audit #{audit.iteration + 1}\n"
                f"Papers: {audit.total_papers}, "
                f"Citations: {audit.total_citations}\n"
                f"Gaps: {len(audit.gaps)}, "
                f"Health: {audit.health_score:.1f}/100\n"
                f"Top gaps: {', '.join(g.gap_type for g in audit.gaps[:3])}\n"
            )

            return mem.store_insight(
                content=content,
                paper_id=f"audit_{topic or 'general'}",
                iteration=audit.iteration,
                metadata={
                    "type": "graph_audit",
                    "topic": topic,
                    "gaps_count": len(audit.gaps),
                    "health": audit.health_score,
                },
            )
        except Exception as e:
            logger.debug(f"Failed to store audit in ThoughtMemory: {e}")
            return None


# =============================================================================
# RESULT HELPERS
# =============================================================================

def _make_result(
    action_name: str,
    success: bool,
    result: Any = None,
    error: Optional[str] = None,
    confidence: float = 0.0,
    quality_score: float = 0.0,
    execution_time: float = 0.0,
) -> ExecutionResult:
    return ExecutionResult(
        node_id="",
        action_name=action_name,
        success=success,
        result=result,
        error=error,
        confidence=confidence,
        quality_score=quality_score,
        execution_time_seconds=execution_time,
        reward=1.0 if success else 0.0,
    )


# =============================================================================
# ACTION REGISTRATION
# =============================================================================

def register_graph_audit_actions(
    bridge,  # ActionBridge instance
    controller: "MissionController",
) -> List[str]:
    """
    Register graph audit actions into the MissionController.

    Actions registered:
        - graph_audit    → Run a full citation graph audit
        - gap_fill_search → Search for papers to fill identified gaps
        - audit_loop     → Full autonomous audit → gap → search loop
    """
    registered = []
    auditor = GraphAuditor()

    # -----------------------------------------------------------------
    # ACTION: graph_audit
    # -----------------------------------------------------------------
    async def graph_audit(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Run a citation graph audit.
        Params: {papers: [...], topic: "...", iteration: 0}
        """
        t0 = time.time()
        try:
            papers = params.get("papers", [])
            topic = params.get("topic", "")
            iteration = params.get("iteration", 0)

            result = auditor.run_audit(papers, topic, iteration)

            return _make_result(
                action_name,
                success=True,
                result=result.to_dict(),
                confidence=0.85,
                quality_score=result.health_score / 100.0,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Graph audit failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="graph_audit",
        action=graph_audit,
        description=(
            "Run a full citation graph audit. Detects missing references, "
            "isolated clusters, temporal gaps, citation holes, and "
            "methodological gaps. Returns gap triggers for search."
        ),
        estimated_time=3.0,
        success_probability=0.90,
    )
    registered.append("graph_audit")

    # -----------------------------------------------------------------
    # ACTION: gap_fill_search
    # -----------------------------------------------------------------
    async def gap_fill_search(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Search for papers to fill identified gaps.
        Params: {papers: [...], topic: "...", max_queries: 5}
        """
        t0 = time.time()
        try:
            papers = params.get("papers", [])
            topic = params.get("topic", "")
            max_queries = params.get("max_queries", 5)

            # First run audit
            audit = auditor.run_audit(papers, topic)

            if not audit.gaps:
                return _make_result(
                    action_name,
                    success=True,
                    result={
                        "message": "No gaps found — graph is healthy",
                        "health_score": audit.health_score,
                    },
                    confidence=0.9,
                    quality_score=0.9,
                    execution_time=time.time() - t0,
                )

            # Fill gaps
            fills = await auditor.fill_gaps(
                audit,
                max_queries=max_queries,
                max_results_per_query=3,
            )

            total_new = sum(gf.results_found for gf in fills)

            return _make_result(
                action_name,
                success=True,
                result={
                    "gaps_found": len(audit.gaps),
                    "searches_run": len(fills),
                    "new_papers_found": total_new,
                    "gap_fills": [gf.to_dict() for gf in fills],
                    "health_score": audit.health_score,
                },
                confidence=0.8,
                quality_score=0.8,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Gap fill search failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="gap_fill_search",
        action=gap_fill_search,
        description=(
            "Audit the citation graph and search for papers to fill "
            "identified gaps. Uses SearchAggregator.smart_search() "
            "for intelligent query expansion."
        ),
        estimated_time=15.0,
        success_probability=0.80,
    )
    registered.append("gap_fill_search")

    # -----------------------------------------------------------------
    # ACTION: audit_loop
    # -----------------------------------------------------------------
    async def audit_loop_action(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Full autonomous audit → gap → search → re-audit loop.
        Params: {papers: [...], topic: "...", max_iterations: 3}
        """
        t0 = time.time()
        try:
            papers = params.get("papers", [])
            topic = params.get("topic", "")
            max_iters = params.get("max_iterations", 3)
            min_improvement = params.get("min_gap_improvement", 0.15)

            result = await auditor.audit_loop(
                papers=papers,
                topic=topic,
                max_iterations=max_iters,
                min_gap_improvement=min_improvement,
            )

            return _make_result(
                action_name,
                success=True,
                result=result.to_dict(),
                confidence=0.85,
                quality_score=result.final_health_score / 100.0,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Audit loop failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="audit_loop",
        action=audit_loop_action,
        description=(
            "Full autonomous audit → gap → search → re-audit feedback loop. "
            "Bounded by max_iterations with diminishing-returns early stop."
        ),
        estimated_time=60.0,
        success_probability=0.80,
    )
    registered.append("audit_loop")

    logger.info(
        f"🔄 Graph Audit: Registered {len(registered)} actions: {registered}"
    )
    return registered
