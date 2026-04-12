"""
📊 Unified Report Generator — Full-Provenance Research Reports
================================================================

Batch 5.2: Report Generation Upgrade (Phase 5: Persistence & Reporting)

Merges capabilities from:
    - zenith_browser/reporter.py  → Browser session reporting
    - backend/agents/report_generator.py → Paper analysis reporting

And adds Phase 4 outputs:
    - Judicial Synthesis → Champion Insight + methodology leaderboard
    - Graph Audit → gap findings + health scores
    - Quality Gate → processing tier decisions

OUTPUT FORMATS:
    - Markdown (.md)  — Rich, human-readable
    - JSON (.json)    — Machine-parseable structured data
    - HTML (.html)    — For web viewing

REGISTERED ACTIONS:
    - generate_research_report  → Full-provenance research report
    - generate_mission_report   → Mission execution summary
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, TYPE_CHECKING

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
class ReportConfig:
    """Configuration for report generation."""
    include_synthesis: bool = True
    include_audit: bool = True
    include_quality: bool = True
    include_sources: bool = True
    include_timeline: bool = True
    include_confidence: bool = True
    max_papers_detail: int = 10      # Max papers with full detail sections
    format: str = "md"               # "md", "json", "html"


@dataclass
class UnifiedReport:
    """A complete research report with full provenance."""
    report_id: str
    title: str
    topic: str
    generated_at: str
    format: str
    content: str                     # The actual report content
    sections: List[str]             # Section names
    paper_count: int
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "report_id": self.report_id,
            "title": self.title,
            "topic": self.topic,
            "generated_at": self.generated_at,
            "format": self.format,
            "paper_count": self.paper_count,
            "sections": self.sections,
            "metadata": self.metadata,
            "content_length": len(self.content),
        }


# =============================================================================
# UNIFIED REPORT GENERATOR
# =============================================================================

class UnifiedReportGenerator:
    """
    Generates comprehensive research reports that include
    full provenance: what was searched, found, judged, and gap-filled.

    Merges browser reporter + paper report generator + Phase 4 outputs.
    """

    def __init__(self):
        self._vault = None

    @property
    def vault(self):
        """Lazy-load EvidenceVault."""
        if self._vault is None:
            try:
                from backend.tools.evidence_vault import EvidenceVault
                self._vault = EvidenceVault()
                logger.info("✅ EvidenceVault loaded for ReportGenerator")
            except Exception as e:
                logger.warning(f"⚠️ EvidenceVault unavailable: {e}")
        return self._vault

    # =========================================================================
    # MAIN REPORT GENERATORS
    # =========================================================================

    def generate_research_report(
        self,
        topic: str,
        papers: List[Dict[str, Any]],
        synthesis: Optional[Dict[str, Any]] = None,
        audit: Optional[Dict[str, Any]] = None,
        quality_triage: Optional[Dict[str, Any]] = None,
        search_history: Optional[List[Dict[str, Any]]] = None,
        config: Optional[ReportConfig] = None,
    ) -> UnifiedReport:
        """
        Generate a full-provenance research report.

        Args:
            topic: Research topic
            papers: List of analyzed paper dicts
            synthesis: Judicial synthesis result (ChampionInsight)
            audit: Graph audit result
            quality_triage: Quality gate triage result
            search_history: Record of searches performed
            config: Report configuration
        """
        cfg = config or ReportConfig()
        timestamp = datetime.utcnow()
        report_id = f"rpt_{timestamp.strftime('%Y%m%d_%H%M%S')}"

        sections = []
        content_parts = []

        # --- HEADER ---
        header = self._build_header(topic, papers, timestamp)
        content_parts.append(header)
        sections.append("Header")

        # --- EXECUTIVE SUMMARY ---
        summary = self._build_executive_summary(
            topic, papers, synthesis, audit
        )
        content_parts.append(summary)
        sections.append("Executive Summary")

        # --- CHAMPION INSIGHT (from Judicial Synthesis) ---
        if cfg.include_synthesis and synthesis:
            synth_section = self._build_synthesis_section(synthesis)
            content_parts.append(synth_section)
            sections.append("Champion Insight & Methodology Leaderboard")

        # --- QUALITY TRIAGE (from Quality Gate) ---
        if cfg.include_quality and quality_triage:
            quality_section = self._build_quality_section(quality_triage)
            content_parts.append(quality_section)
            sections.append("Quality Triage Summary")

        # --- PAPER ANALYSES ---
        papers_section = self._build_papers_section(papers, cfg.max_papers_detail)
        content_parts.append(papers_section)
        sections.append("Paper Analyses")

        # --- GRAPH AUDIT (from Graph Audit Loop) ---
        if cfg.include_audit and audit:
            audit_section = self._build_audit_section(audit)
            content_parts.append(audit_section)
            sections.append("Citation Graph Audit")

        # --- SEARCH PROVENANCE ---
        if cfg.include_sources and search_history:
            search_section = self._build_search_section(search_history)
            content_parts.append(search_section)
            sections.append("Search Provenance")

        # --- CONFIDENCE & LIMITATIONS ---
        if cfg.include_confidence:
            confidence_section = self._build_confidence_section(
                papers, synthesis, audit
            )
            content_parts.append(confidence_section)
            sections.append("Confidence & Limitations")

        # --- FOOTER ---
        footer = self._build_footer(timestamp, report_id)
        content_parts.append(footer)

        full_content = "\n\n".join(content_parts)

        # Convert format if needed
        if cfg.format == "json":
            full_content = self._to_json(
                topic, papers, synthesis, audit,
                quality_triage, search_history, timestamp, report_id
            )
        elif cfg.format == "html":
            full_content = self._to_html(full_content, topic)

        report = UnifiedReport(
            report_id=report_id,
            title=f"Research Report: {topic}",
            topic=topic,
            generated_at=timestamp.isoformat(),
            format=cfg.format,
            content=full_content,
            sections=sections,
            paper_count=len(papers),
            metadata={
                "has_synthesis": synthesis is not None,
                "has_audit": audit is not None,
                "has_quality": quality_triage is not None,
                "has_search_history": search_history is not None,
            },
        )

        # Store in Evidence Vault
        self._persist_report(report)

        return report

    def generate_mission_report(
        self,
        mission_id: str,
        mission_goal: str,
        actions: List[Dict[str, Any]],
        results: List[Dict[str, Any]],
        elapsed_seconds: float = 0.0,
    ) -> UnifiedReport:
        """
        Generate a mission execution summary report.

        This mirrors the zenith_browser Reporter functionality but with
        richer structure from the MissionController.
        """
        timestamp = datetime.utcnow()
        report_id = f"msn_{timestamp.strftime('%Y%m%d_%H%M%S')}"

        success_count = sum(1 for r in results if r.get("success", False))
        total = len(results)

        lines = [
            f"# 🎯 Mission Report: {mission_goal}",
            "",
            f"**Mission ID:** `{mission_id}`",
            f"**Status:** {'✅ Complete' if success_count == total else '⚠️ Partial'}",
            f"**Date:** {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}",
            f"**Duration:** {elapsed_seconds:.1f}s",
            f"**Actions:** {success_count}/{total} successful",
            "",
            "---",
            "",
            "## 📋 Action Timeline",
            "",
            "| # | Action | Status | Time (s) | Confidence |",
            "|---|--------|--------|----------|------------|",
        ]

        for i, (action, result) in enumerate(
            zip(actions[:30], results[:30]), 1
        ):
            name = action.get("name", result.get("action_name", "unknown"))
            success = "✅" if result.get("success", False) else "❌"
            exec_time = result.get("execution_time_seconds", 0)
            confidence = result.get("confidence", 0)
            lines.append(
                f"| {i} | `{name}` | {success} | {exec_time:.1f} | "
                f"{confidence:.0%} |"
            )

        lines.extend(["", "---", ""])

        # Errors
        errors = [
            r for r in results if not r.get("success", False) and r.get("error")
        ]
        if errors:
            lines.extend(["## ❌ Errors", ""])
            for err in errors[:5]:
                lines.append(
                    f"- **{err.get('action_name', 'unknown')}**: "
                    f"`{err.get('error', 'Unknown error')[:200]}`"
                )
            lines.extend(["", "---", ""])

        # Key results
        successful = [r for r in results if r.get("success")]
        if successful:
            lines.extend(["## 📊 Key Results", ""])
            for r in successful[:5]:
                name = r.get("action_name", "unknown")
                result_data = r.get("result", {})
                if isinstance(result_data, dict):
                    preview = json.dumps(result_data, default=str)[:200]
                else:
                    preview = str(result_data)[:200]
                lines.append(f"### `{name}`")
                lines.append(f"```json\n{preview}\n```")
                lines.append("")

        lines.extend([
            "---",
            "",
            f"*Generated by Unified Report Generator at "
            f"{timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}*",
        ])

        content = "\n".join(lines)

        report = UnifiedReport(
            report_id=report_id,
            title=f"Mission Report: {mission_goal}",
            topic=mission_goal,
            generated_at=timestamp.isoformat(),
            format="md",
            content=content,
            sections=[
                "Header", "Action Timeline", "Errors", "Key Results"
            ],
            paper_count=0,
            metadata={
                "mission_id": mission_id,
                "total_actions": total,
                "successful_actions": success_count,
                "elapsed_seconds": elapsed_seconds,
            },
        )

        self._persist_report(report)
        return report

    # =========================================================================
    # SECTION BUILDERS
    # =========================================================================

    def _build_header(
        self,
        topic: str,
        papers: List[Dict[str, Any]],
        timestamp: datetime,
    ) -> str:
        return "\n".join([
            f"# 📚 Research Report: {topic}",
            "",
            f"**Generated:** {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}",
            f"**Papers Analyzed:** {len(papers)}",
            f"**Analysis Pipeline:** Quality Gate → VLM/PDF → "
            f"Judicial Synthesis → Graph Audit",
            "",
            "---",
        ])

    def _build_executive_summary(
        self,
        topic: str,
        papers: List[Dict[str, Any]],
        synthesis: Optional[Dict[str, Any]],
        audit: Optional[Dict[str, Any]],
    ) -> str:
        lines = [
            "## 📝 Executive Summary",
            "",
            f"This report synthesizes **{len(papers)} papers** on the topic "
            f"of **{topic}**.",
            "",
        ]

        if synthesis:
            champion = synthesis.get("champion", {})
            if champion.get("title"):
                lines.append(
                    f"**Champion Methodology:** {champion['title']}"
                )
            verdict = synthesis.get("synthesis_verdict", "")
            if verdict:
                lines.append(f"\n> {verdict}\n")

        if audit:
            health = audit.get("health_score", 0)
            gaps = audit.get("gaps_found", 0)
            lines.append(
                f"**Citation Graph Health:** {health:.0f}/100 "
                f"({gaps} gaps identified)"
            )

        lines.append("\n---")
        return "\n".join(lines)

    def _build_synthesis_section(
        self, synthesis: Dict[str, Any]
    ) -> str:
        lines = [
            "## 🏆 Champion Insight & Methodology Leaderboard",
            "",
        ]

        # Champion
        champion = synthesis.get("champion", {})
        if champion:
            lines.extend([
                "### Champion",
                f"**Title:** {champion.get('title', 'N/A')}",
                f"**Score:** {champion.get('score', 0):.1f}",
                f"**Justification:** {champion.get('justification', 'N/A')}",
                "",
            ])

        # Leaderboard
        leaderboard = synthesis.get("leaderboard", [])
        if leaderboard:
            lines.extend([
                "### Methodology Leaderboard",
                "",
                "| Rank | Paper | Score | Venue | Citations | Code |",
                "|------|-------|-------|-------|-----------|------|",
            ])
            for i, entry in enumerate(leaderboard[:10], 1):
                title = entry.get("title", "?")[:50]
                score = entry.get("composite_score", 0)
                venue = entry.get("venue", "—")
                citations = entry.get("citation_count", 0)
                has_code = "✅" if entry.get("has_code") else "—"
                lines.append(
                    f"| {i} | {title} | {score:.1f} | "
                    f"{venue} | {citations} | {has_code} |"
                )
            lines.append("")

        # Conflicts
        conflicts = synthesis.get("conflicts", [])
        if conflicts:
            lines.extend(["### ⚡ Detected Conflicts", ""])
            for conflict in conflicts[:5]:
                lines.append(
                    f"- **{conflict.get('type', 'unknown')}**: "
                    f"{conflict.get('description', '')[:200]}"
                )
            lines.append("")

        # Gaps
        gaps = synthesis.get("research_gaps", [])
        if gaps:
            lines.extend(["### 🔍 Research Gaps", ""])
            for gap in gaps[:5]:
                lines.append(f"- {gap}")
            lines.append("")

        lines.append("---")
        return "\n".join(lines)

    def _build_quality_section(
        self, triage: Dict[str, Any]
    ) -> str:
        lines = [
            "## 🔬 Quality Triage Summary",
            "",
        ]

        tiers = triage.get("tiers", {})
        if tiers:
            high = tiers.get("high", [])
            medium = tiers.get("medium", [])
            low = tiers.get("low", [])

            lines.extend([
                f"| Tier | Count | Processing |",
                f"|------|-------|------------|",
                f"| 🟢 High | {len(high)} | Full VLM + PDF |",
                f"| 🟡 Medium | {len(medium)} | PDF Text Only |",
                f"| 🔴 Low | {len(low)} | Metadata Only |",
                "",
            ])

        savings = triage.get("estimated_savings", {})
        if savings:
            lines.append(
                f"**Estimated VRAM Savings:** "
                f"{savings.get('savings_percent', 0):.0f}%"
            )

        lines.extend(["", "---"])
        return "\n".join(lines)

    def _build_papers_section(
        self,
        papers: List[Dict[str, Any]],
        max_detail: int,
    ) -> str:
        lines = [
            f"## 📄 Paper Analyses ({len(papers)} papers)",
            "",
        ]

        # Detailed entries
        for i, paper in enumerate(papers[:max_detail], 1):
            title = paper.get("title", "Untitled")
            authors = paper.get("authors", [])
            author_str = ", ".join(authors[:3]) if authors else "Unknown"
            if len(authors) > 3:
                author_str += " et al."
            year = paper.get("year", "")
            citations = paper.get("citation_count", 0)
            abstract = paper.get("abstract", "")[:300]
            venue = paper.get("venue", "")
            quality = paper.get("quality_score", 0)
            domains = paper.get("domains", [])

            lines.extend([
                f"### {i}. {title}",
                f"**Authors:** {author_str}" +
                (f" | **Year:** {year}" if year else "") +
                (f" | **Venue:** {venue}" if venue else ""),
                f"**Citations:** {citations} | **Quality Score:** {quality}",
            ])

            if domains:
                lines.append(f"**Domains:** {', '.join(domains)}")

            if abstract:
                lines.extend([
                    "",
                    f"> {abstract}{'...' if len(paper.get('abstract', '')) > 300 else ''}",
                    "",
                ])
            else:
                lines.append("")

        # Summary table for remaining papers
        remaining = papers[max_detail:]
        if remaining:
            lines.extend([
                f"### Additional Papers ({len(remaining)})",
                "",
                "| Title | Year | Citations | Quality |",
                "|-------|------|-----------|---------|",
            ])
            for paper in remaining[:20]:
                title = paper.get("title", "?")[:50]
                year = paper.get("year", "—")
                citations = paper.get("citation_count", 0)
                quality = paper.get("quality_score", 0)
                lines.append(f"| {title} | {year} | {citations} | {quality} |")

            if len(remaining) > 20:
                lines.append(f"\n*...and {len(remaining) - 20} more*")
            lines.append("")

        lines.append("---")
        return "\n".join(lines)

    def _build_audit_section(
        self, audit: Dict[str, Any]
    ) -> str:
        lines = [
            "## 🕸️ Citation Graph Audit",
            "",
            f"**Health Score:** {audit.get('health_score', 0):.0f}/100",
            f"**Total Papers:** {audit.get('total_papers', 0)}",
            f"**Total Citations:** {audit.get('total_citations', 0)}",
            f"**Gaps Found:** {audit.get('gaps_found', 0)}",
            "",
        ]

        gaps = audit.get("gaps", [])
        if gaps:
            lines.extend([
                "### Identified Gaps",
                "",
                "| Type | Severity | Description |",
                "|------|----------|-------------|",
            ])
            for gap in gaps[:10]:
                gtype = gap.get("gap_type", "unknown")
                severity = gap.get("severity", 0)
                desc = gap.get("description", "")[:80]
                severity_emoji = (
                    "🔴" if severity > 0.7
                    else "🟡" if severity > 0.4
                    else "🟢"
                )
                lines.append(
                    f"| {gtype} | {severity_emoji} {severity:.2f} | {desc} |"
                )
            lines.append("")

        # Filled gaps
        gap_fills = audit.get("gap_fills", [])
        if gap_fills:
            total_found = sum(gf.get("results_found", 0) for gf in gap_fills)
            lines.extend([
                f"### Gap-Fill Results",
                f"**Searches:** {len(gap_fills)} | "
                f"**New Papers Found:** {total_found}",
                "",
            ])

        lines.append("---")
        return "\n".join(lines)

    def _build_search_section(
        self, search_history: List[Dict[str, Any]]
    ) -> str:
        lines = [
            "## 🔎 Search Provenance",
            "",
            "| # | Query | Engine | Results | Timestamp |",
            "|---|-------|--------|---------|-----------|",
        ]

        for i, search in enumerate(search_history[:20], 1):
            query = search.get("query", "?")[:40]
            engine = search.get("engine", "unknown")
            results = search.get("results_count", 0)
            ts = search.get("timestamp", "")[:19]
            lines.append(f"| {i} | {query} | {engine} | {results} | {ts} |")

        if len(search_history) > 20:
            lines.append(f"\n*...and {len(search_history) - 20} more searches*")

        lines.extend(["", "---"])
        return "\n".join(lines)

    def _build_confidence_section(
        self,
        papers: List[Dict[str, Any]],
        synthesis: Optional[Dict[str, Any]],
        audit: Optional[Dict[str, Any]],
    ) -> str:
        lines = [
            "## 📊 Confidence & Limitations",
            "",
        ]

        # Data coverage
        total_papers = len(papers)
        with_abstracts = sum(1 for p in papers if p.get("abstract"))
        with_citations = sum(1 for p in papers if p.get("citation_count", 0) > 0)
        with_code = sum(1 for p in papers if p.get("code_urls"))

        lines.extend([
            "### Data Coverage",
            "",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Total papers | {total_papers} |",
            f"| With abstracts | {with_abstracts} ({self._pct(with_abstracts, total_papers)}) |",
            f"| With citations | {with_citations} ({self._pct(with_citations, total_papers)}) |",
            f"| With code | {with_code} ({self._pct(with_code, total_papers)}) |",
            "",
        ])

        # Overall confidence
        confidence_factors = []
        if total_papers >= 10:
            confidence_factors.append(("Paper volume", "High"))
        elif total_papers >= 5:
            confidence_factors.append(("Paper volume", "Medium"))
        else:
            confidence_factors.append(("Paper volume", "Low"))

        if synthesis:
            confidence_factors.append(("Cross-paper synthesis", "Present"))
        else:
            confidence_factors.append(("Cross-paper synthesis", "Missing"))

        if audit:
            health = audit.get("health_score", 0)
            if health > 70:
                confidence_factors.append(("Graph health", "Good"))
            elif health > 40:
                confidence_factors.append(("Graph health", "Fair"))
            else:
                confidence_factors.append(("Graph health", "Poor"))

        lines.extend([
            "### Confidence Assessment",
            "",
            "| Factor | Status |",
            "|--------|--------|",
        ])
        for factor, status in confidence_factors:
            lines.append(f"| {factor} | {status} |")

        lines.extend([
            "",
            "### Limitations",
            "",
            "- Results limited to papers discoverable through configured search engines",
            "- Quality scores are heuristic-based (citations + venue + code availability)",
            "- Judicial synthesis uses automated ranking, not peer review",
            "- Graph audit gaps may reflect search limitations, not true research gaps",
            "",
        ])

        return "\n".join(lines)

    def _build_footer(
        self, timestamp: datetime, report_id: str
    ) -> str:
        return "\n".join([
            "---",
            "",
            f"*Report ID: `{report_id}` | "
            f"Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')} | "
            f"Pipeline: Zenith Research Paper Explainer*",
        ])

    # =========================================================================
    # FORMAT CONVERTERS
    # =========================================================================

    def _to_json(
        self,
        topic: str,
        papers: List[Dict[str, Any]],
        synthesis: Optional[Dict[str, Any]],
        audit: Optional[Dict[str, Any]],
        quality_triage: Optional[Dict[str, Any]],
        search_history: Optional[List[Dict[str, Any]]],
        timestamp: datetime,
        report_id: str,
    ) -> str:
        """Convert to structured JSON."""
        data = {
            "report_id": report_id,
            "topic": topic,
            "generated_at": timestamp.isoformat(),
            "paper_count": len(papers),
            "papers": [
                {
                    "title": p.get("title"),
                    "authors": p.get("authors", [])[:5],
                    "year": p.get("year"),
                    "citation_count": p.get("citation_count", 0),
                    "quality_score": p.get("quality_score", 0),
                    "venue": p.get("venue", ""),
                    "abstract": p.get("abstract", "")[:500],
                    "domains": p.get("domains", []),
                }
                for p in papers
            ],
            "synthesis": synthesis,
            "audit": audit,
            "quality_triage": quality_triage,
            "search_history": search_history,
        }
        return json.dumps(data, indent=2, default=str)

    def _to_html(self, markdown_content: str, title: str) -> str:
        """Convert Markdown to HTML with styling."""
        # Try python-markdown first
        try:
            import markdown as md_lib
            body = md_lib.markdown(
                markdown_content,
                extensions=["tables", "fenced_code", "toc"],
            )
        except ImportError:
            # Fallback: wrap in <pre>
            body = f"<pre>{markdown_content}</pre>"

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <title>{title}</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        :root {{
            --bg: #0d1117;
            --fg: #e6edf3;
            --accent: #58a6ff;
            --muted: #8b949e;
            --border: #30363d;
            --card-bg: #161b22;
        }}
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background: var(--bg);
            color: var(--fg);
            line-height: 1.7;
            max-width: 900px;
            margin: 0 auto;
            padding: 2rem;
        }}
        h1 {{ color: var(--accent); margin: 1.5rem 0 1rem; font-size: 1.8rem; }}
        h2 {{ color: var(--accent); margin: 1.2rem 0 0.8rem; font-size: 1.4rem;
              border-bottom: 1px solid var(--border); padding-bottom: 0.3rem; }}
        h3 {{ color: var(--fg); margin: 1rem 0 0.5rem; font-size: 1.1rem; }}
        p {{ margin: 0.5rem 0; }}
        blockquote {{
            border-left: 4px solid var(--accent);
            padding: 0.5rem 1rem;
            margin: 0.5rem 0;
            background: var(--card-bg);
            border-radius: 0 6px 6px 0;
            color: var(--muted);
        }}
        table {{
            width: 100%; border-collapse: collapse;
            margin: 0.5rem 0 1rem;
        }}
        th, td {{
            padding: 0.5rem 0.8rem;
            border: 1px solid var(--border);
            text-align: left;
        }}
        th {{ background: var(--card-bg); color: var(--accent); }}
        tr:nth-child(even) {{ background: var(--card-bg); }}
        code {{
            background: var(--card-bg); padding: 0.15rem 0.4rem;
            border-radius: 4px; font-size: 0.9em;
        }}
        pre {{
            background: var(--card-bg); padding: 1rem;
            border-radius: 8px; overflow-x: auto;
            border: 1px solid var(--border);
        }}
        pre code {{ background: none; padding: 0; }}
        hr {{ border: none; border-top: 1px solid var(--border); margin: 1.5rem 0; }}
        a {{ color: var(--accent); text-decoration: none; }}
        a:hover {{ text-decoration: underline; }}
        ul, ol {{ margin: 0.5rem 0 0.5rem 1.5rem; }}
        li {{ margin: 0.2rem 0; }}
    </style>
</head>
<body>
{body}
</body>
</html>"""

    # =========================================================================
    # PERSISTENCE
    # =========================================================================

    def _persist_report(self, report: UnifiedReport) -> None:
        """Store report in Evidence Vault."""
        v = self.vault
        if not v:
            # Fallback: save to zenith_output/reports/ directly
            try:
                report_dir = _PROJECT_ROOT / "zenith_output" / "reports"
                report_dir.mkdir(parents=True, exist_ok=True)
                ext = {"md": ".md", "json": ".json", "html": ".html"}.get(
                    report.format, ".md"
                )
                filepath = report_dir / f"{report.report_id}{ext}"
                with open(filepath, "w", encoding="utf-8") as f:
                    f.write(report.content)
                logger.info(f"📄 Report saved (fallback): {filepath}")
            except Exception as e:
                logger.warning(f"Could not save report: {e}")
            return

        try:
            ext = {"md": ".md", "json": ".json", "html": ".html"}.get(
                report.format, ".md"
            )
            v.store_report(
                report_content=report.content,
                report_name=report.report_id,
                format=report.format,
                metadata=report.metadata,
            )
        except Exception as e:
            logger.warning(f"Vault storage failed: {e}")

    # =========================================================================
    # HELPERS
    # =========================================================================

    @staticmethod
    def _pct(part: int, total: int) -> str:
        if total == 0:
            return "0%"
        return f"{part / total * 100:.0f}%"


# =============================================================================
# RESULT HELPER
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

def register_report_generator_actions(
    bridge,
    controller: "MissionController",
) -> List[str]:
    """
    Register report generation actions.

    Actions:
        - generate_research_report → Full-provenance research report
        - generate_mission_report  → Mission execution summary
    """
    registered = []
    generator = UnifiedReportGenerator()

    # -----------------------------------------------------------------
    # ACTION: generate_research_report
    # -----------------------------------------------------------------
    async def generate_research_report(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Generate a full-provenance research report.
        Params: {topic, papers, synthesis?, audit?, quality_triage?,
                 search_history?, format?}
        """
        t0 = time.time()
        try:
            topic = params.get("topic", "Untitled Research")
            papers = params.get("papers", [])
            synthesis = params.get("synthesis")
            audit = params.get("audit")
            quality_triage = params.get("quality_triage")
            search_history = params.get("search_history")
            fmt = params.get("format", "md")

            config = ReportConfig(format=fmt)

            report = generator.generate_research_report(
                topic=topic,
                papers=papers,
                synthesis=synthesis,
                audit=audit,
                quality_triage=quality_triage,
                search_history=search_history,
                config=config,
            )

            return _make_result(
                action_name,
                success=True,
                result={
                    **report.to_dict(),
                    "content": report.content[:2000],  # Preview only
                    "full_content_length": len(report.content),
                },
                confidence=0.9,
                quality_score=0.85,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Report generation failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="generate_research_report",
        action=generate_research_report,
        description=(
            "Generate a full-provenance research report including: "
            "executive summary, champion insight, methodology leaderboard, "
            "quality triage, paper analyses, citation graph audit, "
            "search provenance, and confidence assessment. "
            "Supports md/json/html formats."
        ),
        estimated_time=5.0,
        success_probability=0.90,
    )
    registered.append("generate_research_report")

    # -----------------------------------------------------------------
    # ACTION: generate_mission_report
    # -----------------------------------------------------------------
    async def generate_mission_report(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Generate a mission execution summary.
        Params: {mission_id, mission_goal, actions, results, elapsed?}
        """
        t0 = time.time()
        try:
            report = generator.generate_mission_report(
                mission_id=params.get("mission_id", "unknown"),
                mission_goal=params.get("mission_goal", "Unknown Mission"),
                actions=params.get("actions", []),
                results=params.get("results", []),
                elapsed_seconds=params.get("elapsed_seconds", 0),
            )

            return _make_result(
                action_name,
                success=True,
                result={
                    **report.to_dict(),
                    "content": report.content[:2000],
                },
                confidence=0.9,
                quality_score=0.85,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Mission report failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="generate_mission_report",
        action=generate_mission_report,
        description=(
            "Generate a mission execution summary report with "
            "action timeline, error log, and key results."
        ),
        estimated_time=2.0,
        success_probability=0.95,
    )
    registered.append("generate_mission_report")

    logger.info(
        f"📊 Report Generator: Registered {len(registered)} actions: "
        f"{registered}"
    )
    return registered
