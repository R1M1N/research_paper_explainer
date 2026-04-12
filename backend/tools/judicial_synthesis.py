"""
⚖️ Judicial Synthesis Bridge — Cross-Paper Champion Insight
============================================================

Batch 4.2: Judicial Synthesis (Phase 4: Deep Understanding)

Wraps the JudicialSynthesizer from zenith_browser and the SynthesisAgent
from backend/agents into a unified post-analysis step that:

1. Ranks papers by evidence strength using JudicialSynthesizer
2. Generates a "Champion Insight" — the best methodology identified
3. Produces conflict reports when papers disagree
4. Creates a "Research Leaderboard" of methodologies
5. Stores conclusions in ThoughtMemory for cross-session learning

REGISTERED ACTIONS:
    - judicial_synthesis       → Full cross-paper synthesis + champion insight
    - research_leaderboard     → Rank methodologies by evidence strength
    - store_research_conclusion → Store synthesis result in ThoughtMemory
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TYPE_CHECKING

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
class MethodologyEntry:
    """A single methodology ranked in the leaderboard."""
    paper_id: str
    title: str
    methodology_summary: str
    evidence_score: float       # 0-100
    citation_weight: float      # log-scaled citation influence
    venue_prestige: float       # 0-1 venue quality
    has_implementation: bool
    unique_contributions: List[str]
    rank: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rank": self.rank,
            "paper_id": self.paper_id,
            "title": self.title,
            "methodology_summary": self.methodology_summary,
            "evidence_score": round(self.evidence_score, 2),
            "citation_weight": round(self.citation_weight, 3),
            "venue_prestige": round(self.venue_prestige, 2),
            "has_implementation": self.has_implementation,
            "unique_contributions": self.unique_contributions,
        }


@dataclass
class ConflictReport:
    """Report of a conflict between papers."""
    topic: str
    paper_a: Dict[str, str]     # {id, title, position}
    paper_b: Dict[str, str]     # {id, title, position}
    nature: str                 # "contradictory" / "methodological_disagreement" / "scope_difference"
    resolution: Optional[str]   # Which position has stronger evidence

    def to_dict(self) -> Dict[str, Any]:
        return {
            "topic": self.topic,
            "paper_a": self.paper_a,
            "paper_b": self.paper_b,
            "nature": self.nature,
            "resolution": self.resolution,
        }


@dataclass
class ChampionInsight:
    """The unified champion insight from cross-paper synthesis."""
    champion_paper: Dict[str, Any]
    champion_methodology: str
    justification: str
    methodology_overlap: List[str]
    key_differentiators: List[Dict[str, str]]
    conflicts: List[ConflictReport]
    leaderboard: List[MethodologyEntry]
    consensus_verdict: str
    research_gaps: List[str]
    timestamp: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "champion_paper": self.champion_paper,
            "champion_methodology": self.champion_methodology,
            "justification": self.justification,
            "methodology_overlap": self.methodology_overlap,
            "key_differentiators": self.key_differentiators,
            "conflicts": [c.to_dict() for c in self.conflicts],
            "leaderboard": [m.to_dict() for m in self.leaderboard],
            "consensus_verdict": self.consensus_verdict,
            "research_gaps": self.research_gaps,
            "timestamp": self.timestamp.isoformat(),
        }


# =============================================================================
# JUDICIAL SYNTHESIS ENGINE
# =============================================================================

class JudicialSynthesisEngine:
    """
    Cross-paper analysis engine that produces Champion Insights.

    Combines:
    - JudicialSynthesizer (zenith_browser) for methodology-level comparison
    - Evidence strength ranking
    - Conflict detection
    - Gap identification
    """

    def __init__(self):
        self._judicial = None
        self._thought_memory = None

    @property
    def judicial(self):
        """Lazy-load JudicialSynthesizer."""
        if self._judicial is None:
            try:
                from zenith_browser.agents.judicial_analyst import JudicialSynthesizer
                self._judicial = JudicialSynthesizer()
                logger.info("✅ JudicialSynthesizer loaded")
            except Exception as e:
                logger.warning(f"⚠️ JudicialSynthesizer unavailable: {e}")
        return self._judicial

    @property
    def thought_memory(self):
        """Lazy-load ThoughtMemory."""
        if self._thought_memory is None:
            try:
                from backend.thought_memory import ThoughtMemory
                self._thought_memory = ThoughtMemory()
                logger.info("✅ ThoughtMemory loaded for judicial synthesis")
            except Exception as e:
                logger.warning(f"⚠️ ThoughtMemory unavailable: {e}")
        return self._thought_memory

    # =========================================================================
    # PRIMARY SYNTHESIS
    # =========================================================================

    def synthesize(
        self,
        papers: List[Dict[str, Any]],
        topic: str = "",
    ) -> ChampionInsight:
        """
        Produce a Champion Insight from a list of papers.

        Args:
            papers: List of paper dicts with keys: id/paper_id, title,
                    abstract, citation_count, venue, code_urls, year,
                    methodology (optional), key_findings (optional)
            topic: Research topic for context

        Returns:
            ChampionInsight with ranked methodologies and conflict reports
        """
        if not papers:
            return ChampionInsight(
                champion_paper={},
                champion_methodology="N/A",
                justification="No papers provided for synthesis.",
                methodology_overlap=[],
                key_differentiators=[],
                conflicts=[],
                leaderboard=[],
                consensus_verdict="No data available.",
                research_gaps=[],
            )

        # --- Step 1: Build the leaderboard ---
        leaderboard = self._build_leaderboard(papers)

        # --- Step 2: Get judicial comparison from JudicialSynthesizer ---
        judicial_result = {}
        if self.judicial:
            try:
                judicial_result = self.judicial.synthesize_champion_insight(papers)
            except Exception as e:
                logger.warning(f"JudicialSynthesizer failed, using fallback: {e}")

        # --- Step 3: Detect conflicts ---
        conflicts = self._detect_conflicts(papers)

        # --- Step 4: Identify research gaps ---
        gaps = self._identify_gaps(papers, topic)

        # --- Step 5: Build Champion Insight ---
        champion = leaderboard[0] if leaderboard else None

        overlap = judicial_result.get("methodology_overlap", [])
        if not overlap:
            overlap = self._find_method_overlap(papers)

        differentiators = judicial_result.get("key_differentiators", [])
        if not differentiators:
            differentiators = self._extract_differentiators(leaderboard[:5])

        champion_paper = {}
        champion_methodology = "N/A"
        justification = "No champion determined."

        if champion:
            champion_paper = {
                "id": champion.paper_id,
                "title": champion.title,
                "evidence_score": champion.evidence_score,
                "rank": 1,
            }
            champion_methodology = champion.methodology_summary
            justification = (
                f"Highest evidence score ({champion.evidence_score:.1f}/100) "
                f"based on citation weight ({champion.citation_weight:.2f}), "
                f"venue prestige ({champion.venue_prestige:.2f}), "
                f"{'with' if champion.has_implementation else 'without'} "
                f"reference implementation."
            )

        jud_champion = judicial_result.get("mission_champion", {})
        if jud_champion and jud_champion.get("title"):
            justification += (
                f" Judicial analysis concurs: '{jud_champion.get('justification', '')}'."
            )

        consensus = judicial_result.get(
            "final_verdict",
            f"Based on {len(papers)} papers, the leading methodology "
            f"is '{champion.title if champion else 'unknown'}'."
        )

        return ChampionInsight(
            champion_paper=champion_paper,
            champion_methodology=champion_methodology,
            justification=justification,
            methodology_overlap=overlap,
            key_differentiators=differentiators,
            conflicts=conflicts,
            leaderboard=leaderboard,
            consensus_verdict=consensus,
            research_gaps=gaps,
        )

    # =========================================================================
    # LEADERBOARD
    # =========================================================================

    def _build_leaderboard(
        self, papers: List[Dict[str, Any]]
    ) -> List[MethodologyEntry]:
        """
        Build a research methodology leaderboard.

        Scoring formula:
            evidence_score = (
                citation_weight * 30
                + venue_prestige * 25
                + implementation_bonus * 20
                + recency_bonus * 15
                + abstract_depth * 10
            )
        """
        import math

        entries = []
        for paper in papers:
            paper_id = paper.get("id") or paper.get("paper_id", "unknown")
            title = paper.get("title", "Untitled")

            # Citation weight (log-scaled)
            citations = paper.get("citation_count", 0)
            citation_weight = math.log1p(citations) / math.log1p(10000)
            citation_weight = min(citation_weight, 1.0)

            # Venue prestige
            venue = paper.get("venue", "").lower()
            top_venues = [
                "cvpr", "nips", "neurips", "icml", "iclr", "aaai",
                "nature", "science", "cell", "pnas",
            ]
            mid_venues = ["arxiv", "biorxiv", "openreview", "workshops"]

            if any(v in venue for v in top_venues):
                venue_prestige = 1.0
            elif any(v in venue for v in mid_venues):
                venue_prestige = 0.5
            elif venue:
                venue_prestige = 0.3
            else:
                venue_prestige = 0.2

            # Implementation bonus
            has_impl = bool(paper.get("code_urls") or paper.get("github_url"))
            impl_bonus = 1.0 if has_impl else 0.0

            # Recency bonus
            year = paper.get("year")
            recency = 0.0
            try:
                if year:
                    year_int = int(year)
                    if year_int >= 2025:
                        recency = 1.0
                    elif year_int >= 2023:
                        recency = 0.7
                    elif year_int >= 2021:
                        recency = 0.4
                    else:
                        recency = 0.2
            except (ValueError, TypeError):
                recency = 0.3

            # Abstract depth (crude proxy for thoroughness)
            abstract = paper.get("abstract", "")
            abstract_depth = min(len(abstract) / 1000.0, 1.0)

            # Composite score
            evidence_score = (
                citation_weight * 30
                + venue_prestige * 25
                + impl_bonus * 20
                + recency * 15
                + abstract_depth * 10
            )

            # Methodology summary
            methodology = paper.get(
                "methodology",
                paper.get("abstract", "No methodology description available.")[:200]
            )

            # Unique contributions
            contributions = paper.get("contributions", [])
            if not contributions:
                contributions = paper.get("key_findings", [])[:3]

            entries.append(MethodologyEntry(
                paper_id=paper_id,
                title=title,
                methodology_summary=methodology,
                evidence_score=evidence_score,
                citation_weight=citation_weight,
                venue_prestige=venue_prestige,
                has_implementation=has_impl,
                unique_contributions=contributions,
            ))

        # Sort by evidence score descending
        entries.sort(key=lambda e: e.evidence_score, reverse=True)

        # Assign ranks
        for i, entry in enumerate(entries):
            entry.rank = i + 1

        return entries

    # =========================================================================
    # CONFLICT DETECTION
    # =========================================================================

    def _detect_conflicts(
        self, papers: List[Dict[str, Any]]
    ) -> List[ConflictReport]:
        """
        Detect methodological conflicts between papers.

        Uses keyword overlap + divergent claims as a simple heuristic.
        A full implementation would use LLM-based comparison.
        """
        conflicts = []

        for i, paper_a in enumerate(papers):
            for paper_b in papers[i + 1:]:
                # Compare domains/keywords
                domains_a = set(
                    paper_a.get("domains", [])
                    + paper_a.get("keywords", [])
                )
                domains_b = set(
                    paper_b.get("domains", [])
                    + paper_b.get("keywords", [])
                )

                overlap = domains_a & domains_b
                if not overlap:
                    continue  # No shared topic → no conflict

                # Check for citation-count divergence as conflict proxy
                cite_a = paper_a.get("citation_count", 0)
                cite_b = paper_b.get("citation_count", 0)

                # If both well-cited but different methodologies
                method_a = paper_a.get("methodology", "").lower()
                method_b = paper_b.get("methodology", "").lower()

                if method_a and method_b and method_a != method_b:
                    # This is a methodological disagreement
                    stronger = paper_a if cite_a >= cite_b else paper_b
                    resolution = (
                        f"'{stronger.get('title', '?')[:60]}' has stronger "
                        f"citation evidence ({max(cite_a, cite_b)} citations)"
                    )

                    conflicts.append(ConflictReport(
                        topic=", ".join(list(overlap)[:3]),
                        paper_a={
                            "id": paper_a.get("id", "?"),
                            "title": paper_a.get("title", "?")[:80],
                            "position": method_a[:100],
                        },
                        paper_b={
                            "id": paper_b.get("id", "?"),
                            "title": paper_b.get("title", "?")[:80],
                            "position": method_b[:100],
                        },
                        nature="methodological_disagreement",
                        resolution=resolution,
                    ))

                    if len(conflicts) >= 10:
                        return conflicts

        return conflicts

    # =========================================================================
    # GAP IDENTIFICATION
    # =========================================================================

    def _identify_gaps(
        self, papers: List[Dict[str, Any]], topic: str
    ) -> List[str]:
        """
        Identify research gaps from the analyzed papers.
        """
        gaps = []

        # Check for missing implementation
        impl_count = sum(
            1 for p in papers
            if p.get("code_urls") or p.get("github_url")
        )
        if impl_count < len(papers) * 0.3:
            gaps.append(
                f"Only {impl_count}/{len(papers)} papers have open-source "
                f"implementations — reproducibility gap."
            )

        # Check for recency gap
        years = []
        for p in papers:
            try:
                y = int(p.get("year", 0))
                if y > 2000:
                    years.append(y)
            except (ValueError, TypeError):
                pass

        if years and max(years) < 2024:
            gaps.append(
                f"Most recent paper is from {max(years)} — "
                f"newer research may exist."
            )

        # Check for venue diversity
        venues = [p.get("venue", "").lower() for p in papers if p.get("venue")]
        if venues:
            unique_venues = set(venues)
            if len(unique_venues) <= 2:
                gaps.append(
                    f"Limited venue diversity — only "
                    f"{len(unique_venues)} unique venues. "
                    f"Cross-check with other conferences."
                )

        # Check for citation distribution (are we missing influential work?)
        citations = [p.get("citation_count", 0) for p in papers]
        if citations and max(citations) > 100 and len(papers) < 10:
            gaps.append(
                "Highly cited papers found but sample size is small — "
                "expand search to catch related influential work."
            )

        if topic:
            gaps.append(
                f"Consider broadening search beyond core topic '{topic}' "
                f"to find cross-disciplinary applications."
            )

        return gaps[:8]  # Limit to 8 gaps

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _find_method_overlap(self, papers: List[Dict[str, Any]]) -> List[str]:
        """Find overlapping methodological themes."""
        all_keywords = []
        for p in papers:
            all_keywords.extend(p.get("domains", []))
            all_keywords.extend(p.get("keywords", []))

        counts = Counter(all_keywords)
        return [k for k, v in counts.most_common(10) if v > 1]

    def _extract_differentiators(
        self, entries: List[MethodologyEntry]
    ) -> List[Dict[str, str]]:
        """Extract what makes each top paper unique."""
        diffs = []
        for entry in entries:
            aspects = []
            if entry.has_implementation:
                aspects.append("Has reference implementation")
            if entry.citation_weight > 0.6:
                aspects.append("Highly cited")
            if entry.venue_prestige >= 1.0:
                aspects.append("Top-tier venue")
            if entry.unique_contributions:
                aspects.append(entry.unique_contributions[0][:80])

            diffs.append({
                "paper": entry.title[:80],
                "rank": entry.rank,
                "unique_aspects": aspects if aspects else ["Novel approach"],
            })
        return diffs

    # =========================================================================
    # THOUGHT MEMORY INTEGRATION
    # =========================================================================

    def store_conclusion(
        self,
        insight: ChampionInsight,
        topic: str,
        mission_id: str = "synthesis",
    ) -> Optional[str]:
        """
        Store the synthesis conclusion in ThoughtMemory.

        Returns the thought_id if stored, None otherwise.
        """
        mem = self.thought_memory
        if not mem:
            logger.warning("ThoughtMemory unavailable — conclusion not stored")
            return None

        try:
            # Build a rich conclusion text
            conclusion = (
                f"## Judicial Synthesis: {topic}\n\n"
                f"**Champion**: {insight.champion_paper.get('title', 'N/A')}\n"
                f"**Score**: {insight.champion_paper.get('evidence_score', 0)}/100\n"
                f"**Methodology**: {insight.champion_methodology[:200]}\n\n"
                f"**Consensus**: {insight.consensus_verdict}\n\n"
                f"**Leaderboard** ({len(insight.leaderboard)} papers ranked)\n"
                f"**Conflicts**: {len(insight.conflicts)} detected\n"
                f"**Gaps**: {', '.join(insight.research_gaps[:3])}\n"
            )

            thought_id = mem.store_insight(
                content=conclusion,
                paper_id=mission_id,
                iteration=0,
                metadata={
                    "type": "judicial_synthesis",
                    "topic": topic,
                    "champion_title": insight.champion_paper.get("title", ""),
                    "leaderboard_size": len(insight.leaderboard),
                    "conflicts_count": len(insight.conflicts),
                    "gaps_count": len(insight.research_gaps),
                },
            )

            # Also store comparisons for top conflicts
            for conflict in insight.conflicts[:3]:
                mem.store_comparison(
                    paper_a=conflict.paper_a.get("id", "?"),
                    paper_b=conflict.paper_b.get("id", "?"),
                    comparison_text=(
                        f"Conflict on '{conflict.topic}': "
                        f"{conflict.paper_a.get('title', '?')} vs "
                        f"{conflict.paper_b.get('title', '?')}. "
                        f"Nature: {conflict.nature}. "
                        f"Resolution: {conflict.resolution}"
                    ),
                )

            logger.info(f"⚖️ Judicial conclusion stored: {thought_id}")
            return thought_id

        except Exception as e:
            logger.error(f"Failed to store conclusion: {e}")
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

def register_judicial_synthesis_actions(
    bridge,  # ActionBridge instance
    controller: "MissionController",
) -> List[str]:
    """
    Register judicial synthesis actions into the MissionController.

    Actions registered:
        - judicial_synthesis        → Full cross-paper synthesis
        - research_leaderboard      → Rank methodologies
        - store_research_conclusion → Store conclusion in ThoughtMemory
    """
    registered = []
    engine = JudicialSynthesisEngine()

    # -----------------------------------------------------------------
    # ACTION: judicial_synthesis
    # -----------------------------------------------------------------
    async def judicial_synthesis(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Full cross-paper synthesis.
        Params: {papers: [{...}, ...], topic: "..."}
        """
        t0 = time.time()
        try:
            papers = params.get("papers", [])
            topic = params.get("topic", "")

            if not papers:
                return _make_result(
                    action_name, False,
                    error="Missing 'papers' list in params",
                )

            insight = engine.synthesize(papers, topic)

            # Auto-store conclusion if topic provided
            thought_id = None
            if topic:
                thought_id = engine.store_conclusion(
                    insight, topic,
                    mission_id=params.get("mission_id", "synthesis"),
                )

            result = insight.to_dict()
            result["thought_id"] = thought_id

            return _make_result(
                action_name,
                success=True,
                result=result,
                confidence=0.85,
                quality_score=0.85,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Judicial synthesis failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="judicial_synthesis",
        action=judicial_synthesis,
        description=(
            "Full cross-paper judicial synthesis. Ranks papers by evidence "
            "strength, identifies the Champion methodology, detects conflicts, "
            "and produces a unified research verdict."
        ),
        estimated_time=5.0,
        success_probability=0.90,
    )
    registered.append("judicial_synthesis")

    # -----------------------------------------------------------------
    # ACTION: research_leaderboard
    # -----------------------------------------------------------------
    async def research_leaderboard(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Build a methodology leaderboard from papers.
        Params: {papers: [{...}, ...]}
        """
        t0 = time.time()
        try:
            papers = params.get("papers", [])
            if not papers:
                return _make_result(
                    action_name, False,
                    error="Missing 'papers' list in params",
                )

            entries = engine._build_leaderboard(papers)

            return _make_result(
                action_name,
                success=True,
                result={
                    "leaderboard": [e.to_dict() for e in entries],
                    "total_papers": len(entries),
                    "top_3": [e.to_dict() for e in entries[:3]],
                },
                confidence=0.85,
                quality_score=0.85,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Leaderboard generation failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="research_leaderboard",
        action=research_leaderboard,
        description=(
            "Rank research papers by evidence strength. "
            "Returns a methodology leaderboard scored on citations, "
            "venue quality, implementation availability, and recency."
        ),
        estimated_time=2.0,
        success_probability=0.95,
    )
    registered.append("research_leaderboard")

    # -----------------------------------------------------------------
    # ACTION: store_research_conclusion
    # -----------------------------------------------------------------
    async def store_research_conclusion(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Store a synthesis conclusion in ThoughtMemory.
        Params: {papers: [...], topic: "...", mission_id: "..."}
        """
        t0 = time.time()
        try:
            papers = params.get("papers", [])
            topic = params.get("topic", "research")
            mission_id = params.get("mission_id", "synthesis")

            if not papers:
                return _make_result(
                    action_name, False,
                    error="Missing 'papers' list in params",
                )

            # Run synthesis first
            insight = engine.synthesize(papers, topic)

            # Store
            thought_id = engine.store_conclusion(insight, topic, mission_id)

            return _make_result(
                action_name,
                success=True,
                result={
                    "thought_id": thought_id,
                    "stored": thought_id is not None,
                    "champion": insight.champion_paper,
                    "topic": topic,
                },
                confidence=0.8,
                quality_score=0.8,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Conclusion storage failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="store_research_conclusion",
        action=store_research_conclusion,
        description=(
            "Run judicial synthesis and store the conclusion in "
            "ThoughtMemory for cross-session learning."
        ),
        estimated_time=5.0,
        success_probability=0.85,
    )
    registered.append("store_research_conclusion")

    logger.info(
        f"⚖️ Judicial Synthesis: Registered {len(registered)} actions: {registered}"
    )
    return registered
