"""
🏛️ Quality Gate — Intelligent Pre-Processing Filter
=====================================================

Batch 4.1: Quality Gate (Phase 4: Deep Understanding)

A pre-processing triage layer that evaluates paper quality BEFORE
expensive VLM/PDF processing, saving GPU time on low-signal papers.

FLOW:
    Raw paper metadata  →  QualityGate.triage()
        ├── HIGH quality  →  Full VLM parse  (GPU-intensive)
        ├── MEDIUM quality →  PDF text extraction only  (CPU-only)
        └── LOW quality   →  Metadata-only indexing  (near-free)

COMPONENTS:
    - DomainClassifier  (from domain_intelligence)
    - QualityScorer     (from domain_intelligence)
    - QualityGate       (this file — orchestrator)
    - PaperTriage       (result wrapper)

REGISTERED ACTIONS:
    - assess_paper_quality  → Assess a single paper, returns tier + score
    - batch_quality_triage  → Triage a batch of papers, returns sorted partitions
    - classify_domains      → Classify paper content into ZenithOS organ domains
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, TYPE_CHECKING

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
# QUALITY TIERS
# =============================================================================

class QualityTier(Enum):
    """Processing tier determined by quality assessment."""
    HIGH = "high"       # Full VLM + PDF processing
    MEDIUM = "medium"   # PDF text extraction only
    LOW = "low"         # Metadata-only indexing


@dataclass
class PaperTriage:
    """Result of quality triage for a single paper."""
    paper_id: str
    title: str
    tier: QualityTier
    quality_score: int                  # 0-100
    domains: List[str]                  # Classified ZenithOS organ domains
    venue_quality: str                  # Top-tier / Mid-tier / Pre-print
    has_implementation: bool            # Code available?
    citation_strength: str              # High / Medium / Low / Unknown
    recommended_processing: str         # Description of processing path
    assessment_details: Dict[str, Any]  # Full scorer output

    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "title": self.title,
            "tier": self.tier.value,
            "quality_score": self.quality_score,
            "domains": self.domains,
            "venue_quality": self.venue_quality,
            "has_implementation": self.has_implementation,
            "citation_strength": self.citation_strength,
            "recommended_processing": self.recommended_processing,
            "assessment_details": self.assessment_details,
        }


@dataclass
class BatchTriageResult:
    """Result of triaging a full batch of papers."""
    total: int
    high_tier: List[PaperTriage]
    medium_tier: List[PaperTriage]
    low_tier: List[PaperTriage]
    processing_estimates: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total": self.total,
            "high_count": len(self.high_tier),
            "medium_count": len(self.medium_tier),
            "low_count": len(self.low_tier),
            "high_tier": [p.to_dict() for p in self.high_tier],
            "medium_tier": [p.to_dict() for p in self.medium_tier],
            "low_tier": [p.to_dict() for p in self.low_tier],
            "processing_estimates": self.processing_estimates,
        }


# =============================================================================
# QUALITY GATE
# =============================================================================

class QualityGate:
    """
    Intelligent pre-processing filter for research papers.

    Evaluates paper quality using citation count, venue prestige,
    code availability, domain classification, and recency to decide
    the appropriate processing depth.

    Thresholds:
        HIGH:   score >= high_threshold  (default 65)  → Full VLM parse
        MEDIUM: score >= low_threshold   (default 30)  → PDF text only
        LOW:    score <  low_threshold                 → Metadata indexing
    """

    def __init__(
        self,
        high_threshold: int = 65,
        low_threshold: int = 30,
    ):
        self.high_threshold = high_threshold
        self.low_threshold = low_threshold

        # Lazy-load domain intelligence components
        self._classifier = None
        self._scorer = None

    @property
    def classifier(self):
        if self._classifier is None:
            try:
                from zenith_browser.agents.domain_intelligence import DomainClassifier
                self._classifier = DomainClassifier()
                logger.info("✅ DomainClassifier loaded for QualityGate")
            except Exception as e:
                logger.warning(f"⚠️ DomainClassifier unavailable: {e}")
        return self._classifier

    @property
    def scorer(self):
        if self._scorer is None:
            try:
                from zenith_browser.agents.domain_intelligence import QualityScorer
                self._scorer = QualityScorer()
                logger.info("✅ QualityScorer loaded for QualityGate")
            except Exception as e:
                logger.warning(f"⚠️ QualityScorer unavailable: {e}")
        return self._scorer

    # =========================================================================
    # CORE ASSESSMENT
    # =========================================================================

    def assess(self, paper: Dict[str, Any]) -> PaperTriage:
        """
        Assess a single paper and return its triage result.

        Args:
            paper: Dict with keys like title, abstract, citation_count,
                   venue, code_urls, year, authors, etc.

        Returns:
            PaperTriage with tier classification and processing recommendation
        """
        t0 = time.time()

        paper_id = paper.get("id") or paper.get("paper_id", "unknown")
        title = paper.get("title", "Untitled")

        # --- Quality scoring ---
        assessment = {"score": 0, "flags": [], "verdict": "Unknown"}
        if self.scorer:
            assessment = self.scorer.assess_paper_quality(paper)
        else:
            assessment = self._fallback_assess(paper)

        quality_score = assessment.get("score", 0)

        # --- Recency bonus ---
        year = paper.get("year")
        if year:
            try:
                year_int = int(year)
                if year_int >= 2025:
                    quality_score = min(100, quality_score + 15)
                elif year_int >= 2023:
                    quality_score = min(100, quality_score + 10)
                elif year_int >= 2021:
                    quality_score = min(100, quality_score + 5)
            except (ValueError, TypeError):
                pass

        # --- Abstract substance bonus ---
        abstract = paper.get("abstract", "")
        if len(abstract) > 500:
            quality_score = min(100, quality_score + 5)

        # --- Domain classification ---
        classify_text = f"{title} {abstract}"
        domains = []
        if self.classifier:
            domains = self.classifier.classify(classify_text)
        else:
            domains = ["Unknown (General)"]

        # --- Venue classification ---
        venue = paper.get("venue", "").lower()
        top_venues = [
            "cvpr", "nips", "neurips", "icml", "iclr", "aaai", "acl",
            "emnlp", "naacl", "eccv", "iccv", "kdd", "www", "sigir",
            "nature", "science", "cell", "lancet", "jama", "pnas",
        ]
        mid_venues = [
            "arxiv", "biorxiv", "medrxiv", "openreview", "workshops",
            "preprint", "ssrn",
        ]

        if any(v in venue for v in top_venues):
            venue_quality = "Top-tier"
            quality_score = min(100, quality_score + 10)
        elif any(v in venue for v in mid_venues):
            venue_quality = "Mid-tier"
        elif venue:
            venue_quality = "Other"
        else:
            venue_quality = "Pre-print / Unknown"

        # --- Citation strength ---
        citations = paper.get("citation_count", 0)
        if citations > 500:
            citation_strength = "High"
        elif citations > 50:
            citation_strength = "Medium"
        elif citations > 0:
            citation_strength = "Low"
        else:
            citation_strength = "Unknown"

        # --- Has implementation? ---
        has_impl = bool(paper.get("code_urls") or paper.get("github_url"))

        # --- Determine tier ---
        if quality_score >= self.high_threshold:
            tier = QualityTier.HIGH
            recommended = (
                "Full VLM + PDF processing: Extract text, figures, "
                "equations, tables with high-fidelity parsing."
            )
        elif quality_score >= self.low_threshold:
            tier = QualityTier.MEDIUM
            recommended = (
                "PDF text extraction only: Extract text and metadata, "
                "skip expensive VLM figure/equation parsing."
            )
        else:
            tier = QualityTier.LOW
            recommended = (
                "Metadata-only indexing: Store title, authors, abstract, "
                "citations. Skip full content extraction."
            )

        elapsed = time.time() - t0

        return PaperTriage(
            paper_id=paper_id,
            title=title,
            tier=tier,
            quality_score=quality_score,
            domains=domains,
            venue_quality=venue_quality,
            has_implementation=has_impl,
            citation_strength=citation_strength,
            recommended_processing=recommended,
            assessment_details={
                **assessment,
                "recency_year": year,
                "classification_time_ms": round(elapsed * 1000, 1),
            },
        )

    def batch_triage(
        self,
        papers: List[Dict[str, Any]],
    ) -> BatchTriageResult:
        """
        Triage a batch of papers into quality tiers.

        Returns sorted partitions (high, medium, low) with
        estimated processing cost savings.
        """
        high, medium, low = [], [], []

        for paper in papers:
            try:
                triage = self.assess(paper)
                if triage.tier == QualityTier.HIGH:
                    high.append(triage)
                elif triage.tier == QualityTier.MEDIUM:
                    medium.append(triage)
                else:
                    low.append(triage)
            except Exception as e:
                logger.warning(
                    f"Quality assessment failed for "
                    f"'{paper.get('title', '?')[:50]}': {e}"
                )
                # Default to medium on failure
                medium.append(PaperTriage(
                    paper_id=paper.get("id", "unknown"),
                    title=paper.get("title", "Unknown"),
                    tier=QualityTier.MEDIUM,
                    quality_score=40,
                    domains=["Unknown"],
                    venue_quality="Unknown",
                    has_implementation=False,
                    citation_strength="Unknown",
                    recommended_processing="PDF text extraction (fallback)",
                    assessment_details={"error": str(e)},
                ))

        # Sort each tier by quality_score descending
        high.sort(key=lambda t: t.quality_score, reverse=True)
        medium.sort(key=lambda t: t.quality_score, reverse=True)
        low.sort(key=lambda t: t.quality_score, reverse=True)

        total = len(papers)

        # Estimate VRAM savings
        # HIGH papers = GPU-heavy (~2 min/paper VLM)
        # MEDIUM papers = CPU-only (~10 sec/paper PDF text)
        # LOW papers = near-free (~0.1 sec/paper metadata)
        vlm_time_per_paper_sec = 120
        pdf_time_per_paper_sec = 10
        meta_time_per_paper_sec = 0.1

        full_cost = total * vlm_time_per_paper_sec
        gated_cost = (
            len(high) * vlm_time_per_paper_sec
            + len(medium) * pdf_time_per_paper_sec
            + len(low) * meta_time_per_paper_sec
        )

        savings_pct = (
            round((1 - gated_cost / full_cost) * 100, 1)
            if full_cost > 0 else 0
        )

        return BatchTriageResult(
            total=total,
            high_tier=high,
            medium_tier=medium,
            low_tier=low,
            processing_estimates={
                "without_gate_seconds": round(full_cost, 1),
                "with_gate_seconds": round(gated_cost, 1),
                "savings_percent": savings_pct,
                "vlm_papers": len(high),
                "pdf_only_papers": len(medium),
                "metadata_only_papers": len(low),
            },
        )

    # =========================================================================
    # DOMAIN CLASSIFICATION
    # =========================================================================

    def classify_domains(self, text: str) -> List[str]:
        """Classify text into ZenithOS organ domains."""
        if self.classifier:
            return self.classifier.classify(text)
        return self._fallback_classify(text)

    # =========================================================================
    # FALLBACKS (when domain_intelligence is unavailable)
    # =========================================================================

    def _fallback_assess(self, paper: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback quality assessment without domain_intelligence."""
        score = 0
        flags = []

        citations = paper.get("citation_count", 0)
        if citations > 1000:
            score += 50
            flags.append("Highly cited")
        elif citations > 100:
            score += 30
            flags.append("Well cited")
        elif citations > 10:
            score += 15

        venue = paper.get("venue", "").lower()
        if any(
            v in venue for v in ["cvpr", "nips", "neurips", "icml", "iclr"]
        ):
            score += 20
            flags.append("Top venue")

        if paper.get("code_urls"):
            score += 30
            flags.append("Has implementation")

        verdict = "Unknown"
        if score > 70:
            verdict = "High Quality / Influential"
        elif score > 40:
            verdict = "Academic / Verified"
        else:
            verdict = "Emerging / Pre-print"

        return {"score": min(100, score), "flags": flags, "verdict": verdict}

    def _fallback_classify(self, text: str) -> List[str]:
        """Simple keyword-based domain classification."""
        text_lower = text.lower()
        domains = []

        domain_keywords = {
            "Knowledge Grid": ["scraping", "crawling", "browser", "selenium"],
            "Visual Cortex": ["vision", "yolo", "detection", "segmentation"],
            "Cortex Kernel": ["llm", "transformer", "reasoning", "agent"],
            "Babel Stream": ["audio", "speech", "tts", "voice"],
            "Genesis Engine": ["physics", "simulation", "math"],
            "Generative UI": ["react", "dashboard", "frontend", "ui"],
        }

        for domain, keywords in domain_keywords.items():
            if any(kw in text_lower for kw in keywords):
                domains.append(domain)

        return domains if domains else ["Unknown (General)"]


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

def register_quality_gate_actions(
    bridge,  # ActionBridge instance (for shared tools access)
    controller: "MissionController",
) -> List[str]:
    """
    Register quality gate actions into the MissionController.

    Actions registered:
        - assess_paper_quality: Assess a single paper
        - batch_quality_triage: Triage a batch of papers
        - classify_domains: Classify text into ZenithOS organ domains
    """
    registered = []
    gate = QualityGate()

    # -----------------------------------------------------------------
    # ACTION: assess_paper_quality
    # -----------------------------------------------------------------
    async def assess_paper_quality(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """Assess quality of a single paper. Params: {paper: {...}}"""
        t0 = time.time()
        try:
            paper = params.get("paper", {})
            if not paper:
                return _make_result(
                    action_name, False,
                    error="Missing 'paper' in params",
                )

            triage = gate.assess(paper)

            return _make_result(
                action_name,
                success=True,
                result=triage.to_dict(),
                confidence=min(triage.quality_score / 100.0, 1.0),
                quality_score=triage.quality_score / 100.0,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Quality assessment failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="assess_paper_quality",
        action=assess_paper_quality,
        description=(
            "Assess quality of a single paper. Returns tier (high/medium/low), "
            "quality score, domain classification, and processing recommendation."
        ),
        estimated_time=0.5,
        success_probability=0.95,
    )
    registered.append("assess_paper_quality")

    # -----------------------------------------------------------------
    # ACTION: batch_quality_triage
    # -----------------------------------------------------------------
    async def batch_quality_triage(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Triage a batch of papers.
        Params: {papers: [{...}, ...], high_threshold: 65, low_threshold: 30}
        """
        t0 = time.time()
        try:
            papers = params.get("papers", [])
            if not papers:
                return _make_result(
                    action_name, False,
                    error="Missing 'papers' list in params",
                )

            # Apply optional threshold overrides
            ht = params.get("high_threshold")
            lt = params.get("low_threshold")
            if ht is not None:
                gate.high_threshold = int(ht)
            if lt is not None:
                gate.low_threshold = int(lt)

            result = gate.batch_triage(papers)

            return _make_result(
                action_name,
                success=True,
                result=result.to_dict(),
                confidence=0.9,
                quality_score=0.9,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Batch triage failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="batch_quality_triage",
        action=batch_quality_triage,
        description=(
            "Triage a batch of papers into quality tiers (high/medium/low). "
            "Returns sorted partitions with VRAM savings estimates."
        ),
        estimated_time=2.0,
        success_probability=0.95,
    )
    registered.append("batch_quality_triage")

    # -----------------------------------------------------------------
    # ACTION: classify_domains
    # -----------------------------------------------------------------
    async def classify_domains(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Classify text into ZenithOS organ domains.
        Params: {text: "..."}
        """
        t0 = time.time()
        try:
            text = params.get("text", "")
            if not text:
                return _make_result(
                    action_name, False,
                    error="Missing 'text' in params",
                )

            domains = gate.classify_domains(text)

            return _make_result(
                action_name,
                success=True,
                result={"domains": domains, "text_preview": text[:200]},
                confidence=0.8,
                quality_score=0.8,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Domain classification failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="classify_domains",
        action=classify_domains,
        description=(
            "Classify text content into ZenithOS organ domains "
            "(Knowledge Grid, Visual Cortex, Cortex Kernel, etc.)."
        ),
        estimated_time=0.2,
        success_probability=0.95,
    )
    registered.append("classify_domains")

    logger.info(
        f"🏛️ Quality Gate: Registered {len(registered)} actions: {registered}"
    )
    return registered
