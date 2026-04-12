"""
Zenith Browser Agent — Cross-Validation Router
=================================================
From BROWSER_AGENT_ANALYSIS.md architecture diagram:

    Scout (API data)  ──┐
                        ├──→ Cross-Validator ──→ Final Answer
    Navigator (visual)──┘

The Cross-Validator:
  1. Receives findings from BOTH the Scout and the Navigator
  2. Compares them: same model? same date? same URL?
  3. Scores confidence: 
       - Both agree = HIGH confidence
       - Only one found it = MEDIUM confidence  
       - They disagree = LOW confidence (flag for human review)
  4. Deduplicates and produces the final report
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from difflib import SequenceMatcher


@dataclass
class ValidatedFinding:
    """A finding that has been cross-validated."""
    title: str
    url: str
    description: str
    confidence: str  # "HIGH", "MEDIUM", "LOW"
    sources: List[str] = field(default_factory=list)  # ["api:huggingface", "visual:navigator"]
    conflicts: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class CrossValidator:
    """
    Merges and cross-validates findings from Scout (API) and Navigator (Visual).
    """

    SIMILARITY_THRESHOLD = 0.6  # Two findings with >60% title similarity = same thing

    def validate(
        self,
        scout_findings: List[Dict[str, Any]],
        navigator_findings: List[Dict[str, Any]],
    ) -> List[ValidatedFinding]:
        """
        Cross-validate findings from both sources.
        
        Args:
            scout_findings: Findings from API research
            navigator_findings: Findings from browser navigation
            
        Returns:
            List of validated findings sorted by confidence
        """
        validated = []
        matched_navigator = set()

        # 1. For each Scout finding, try to find a matching Navigator finding
        for sf in scout_findings:
            best_match = None
            best_score = 0.0

            for i, nf in enumerate(navigator_findings):
                if i in matched_navigator:
                    continue
                
                score = self._similarity(sf, nf)
                if score > best_score:
                    best_score = score
                    best_match = (i, nf)

            if best_match and best_score >= self.SIMILARITY_THRESHOLD:
                # MATCH FOUND — Both sources agree
                idx, nf = best_match
                matched_navigator.add(idx)

                conflicts = self._find_conflicts(sf, nf)
                
                # RELEVANCE CHECK: If both are junk, don't mark as HIGH
                is_junk = not self._is_task_relevant(sf, nf)
                
                validated.append(ValidatedFinding(
                    title=sf.get("title", nf.get("title", "Unknown")),
                    url=sf.get("url", nf.get("url", "")),
                    description=self._merge_descriptions(sf, nf),
                    confidence="HIGH" if (not conflicts and not is_junk) else "MEDIUM" if not is_junk else "LOW",
                    sources=[sf.get("source", "api"), nf.get("source", "visual")],
                    conflicts=conflicts,
                    metadata={
                        "similarity_score": best_score,
                        "scout_data": sf,
                        "navigator_data": nf,
                        "relevance_pass": not is_junk
                    },
                ))
            else:
                # Scout-only finding → MEDIUM confidence
                validated.append(ValidatedFinding(
                    title=sf.get("title", "Unknown"),
                    url=sf.get("url", ""),
                    description=sf.get("description", ""),
                    confidence="MEDIUM",
                    sources=[sf.get("source", "api")],
                    metadata={"scout_data": sf},
                ))

        # 2. Add Navigator-only findings (not matched to any Scout finding)
        for i, nf in enumerate(navigator_findings):
            if i not in matched_navigator:
                validated.append(ValidatedFinding(
                    title=nf.get("title", "Unknown"),
                    url=nf.get("url", ""),
                    description=nf.get("description", ""),
                    confidence="MEDIUM",
                    sources=[nf.get("source", "visual")],
                    metadata={"navigator_data": nf},
                ))

        # 3. Sort by confidence (HIGH first, then MEDIUM, then LOW)
        confidence_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        validated.sort(key=lambda f: confidence_order.get(f.confidence, 3))

        return validated

    def _similarity(self, a: Dict, b: Dict) -> float:
        """Calculate similarity between two findings."""
        scores = []

        # Title similarity
        title_a = a.get("title", "").lower().strip()
        title_b = b.get("title", "").lower().strip()
        if title_a and title_b:
            scores.append(SequenceMatcher(None, title_a, title_b).ratio())

        # URL similarity (exact match = high, partial = lower)
        url_a = a.get("url", "").lower().strip().rstrip("/")
        url_b = b.get("url", "").lower().strip().rstrip("/")
        if url_a and url_b:
            if url_a == url_b:
                scores.append(1.0)
            else:
                scores.append(SequenceMatcher(None, url_a, url_b).ratio())

        return max(scores) if scores else 0.0

    def _find_conflicts(self, scout: Dict, navigator: Dict) -> List[str]:
        """Detect conflicts between Scout and Navigator data."""
        conflicts = []

        # Check date conflicts
        scout_date = scout.get("date", scout.get("metadata", {}).get("date", ""))
        nav_date = navigator.get("date", navigator.get("metadata", {}).get("date", ""))
        if scout_date and nav_date and scout_date != nav_date:
            conflicts.append(f"Date mismatch: API says '{scout_date}' but page shows '{nav_date}'")

        # Check title conflicts
        scout_title = scout.get("title", "")
        nav_title = navigator.get("title", "")
        if scout_title and nav_title:
            sim = SequenceMatcher(None, scout_title.lower(), nav_title.lower()).ratio()
            if sim < 0.8 and sim >= self.SIMILARITY_THRESHOLD:
                conflicts.append(f"Title mismatch: API says '{scout_title}' but page shows '{nav_title}'")

        return conflicts

    def _is_task_relevant(self, scout: Dict, navigator: Dict) -> bool:
        """
        Final semantic check to ensure the finding isn't just a generic match.
        Example: Prevents 'X-ray binaries' from being marked HIGH in a '3D generation' task.
        """
        # This would ideally call an LLM, but we can use keyword-affinity for speed
        text = (scout.get("title", "") + " " + scout.get("description", "")).lower()
        
        # We look for 'High Signal' terms that should be present for most research tasks
        # In the future, we can inject the task keywords here
        signal_terms = ["image", "3d", "model", "paper", "release", "generation", "reconstruction", "mesh", "points"]
        
        # If it matches NO signal terms, it's likely junk that slipped through broad API search
        return any(term in text for term in signal_terms)

    def _merge_descriptions(self, scout: Dict, navigator: Dict) -> str:
        """Merge descriptions from both sources."""
        sd = scout.get("description", "")
        nd = navigator.get("description", "")

        if sd and nd:
            return f"[API] {sd}\n[Visual] {nd}"
        return sd or nd

    def generate_report(self, findings: List[ValidatedFinding]) -> str:
        """Generate a human-readable cross-validation report."""
        lines = [
            "# Cross-Validation Report",
            f"Total findings: {len(findings)}",
            f"High confidence: {sum(1 for f in findings if f.confidence == 'HIGH')}",
            f"Medium confidence: {sum(1 for f in findings if f.confidence == 'MEDIUM')}",
            f"Low confidence: {sum(1 for f in findings if f.confidence == 'LOW')}",
            "",
        ]

        for f in findings:
            emoji = {"HIGH": "🟢", "MEDIUM": "🟡", "LOW": "🔴"}.get(f.confidence, "⚪")
            lines.append(f"## {emoji} [{f.confidence}] {f.title}")
            lines.append(f"  URL: {f.url}")
            lines.append(f"  Sources: {', '.join(f.sources)}")
            lines.append(f"  {f.description[:200]}")
            if f.conflicts:
                for c in f.conflicts:
                    lines.append(f"  ⚠️ CONFLICT: {c}")
            lines.append("")

        return "\n".join(lines)
