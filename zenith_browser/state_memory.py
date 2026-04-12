"""
Zenith Browser Agent — State Memory
====================================
Tracks visited URLs, tried search queries, found results,
and action history. Injected into model prompts so the agent
doesn't repeat failed strategies.

Inspired by magentic-ui's Plan Gallery and browser-use's
state tracking.
"""

import time
from dataclasses import dataclass, field
from typing import List, Dict, Set, Any, Optional


@dataclass
class ActionRecord:
    """Record of a single action taken."""
    step: int
    action_type: str
    details: str
    url: str
    success: bool
    timestamp: float = field(default_factory=time.time)


@dataclass
class Finding:
    """A piece of information discovered during research."""
    title: str
    url: str
    description: str
    source: str  # "browser", "api_scout", "user"
    confidence: float = 1.0
    verified: bool = False
    timestamp: float = field(default_factory=time.time)


class StateMemory:
    """
    Persistent state across the agent's browsing session.
    Used to prevent repeated failures and build context.
    """

    def __init__(self):
        self._visited_urls: List[str] = []
        self._tried_queries: List[str] = []
        self._action_history: List[ActionRecord] = []
        self._findings: List[Finding] = []
        self._current_plan: Optional[str] = None
        self._step_count: int = 0
        self._errors: List[str] = []
        self._start_time: float = time.time()

    # ─── Recording ─────────────────────────────────────────────

    def record_action(
        self,
        action_type: str,
        details: str,
        url: str,
        success: bool = True,
    ):
        """Record an action taken."""
        self._step_count += 1
        self._action_history.append(ActionRecord(
            step=self._step_count,
            action_type=action_type,
            details=details,
            url=url,
            success=success,
        ))

    def record_url(self, url: str):
        """Record a URL visit (deduplicates)."""
        self._visited_urls.append(url)

    def record_query(self, query: str):
        """Record a search query attempt."""
        if query not in self._tried_queries:
            self._tried_queries.append(query)

    def record_finding(self, finding: Finding):
        """Record a discovered piece of information."""
        self._findings.append(finding)

    def record_error(self, error: str):
        """Record an error."""
        self._errors.append(error)

    def set_plan(self, plan: str):
        """Set the current plan."""
        self._current_plan = plan

    # ─── Queries ───────────────────────────────────────────────

    @property
    def visited_urls(self) -> List[str]:
        return self._visited_urls

    @property
    def unique_urls(self) -> Set[str]:
        return set(self._visited_urls)

    @property
    def tried_queries(self) -> List[str]:
        return self._tried_queries

    @property
    def findings(self) -> List[Finding]:
        return self._findings

    @property
    def step_count(self) -> int:
        return self._step_count

    @property
    def elapsed_seconds(self) -> float:
        return time.time() - self._start_time

    @property
    def recent_actions(self) -> List[ActionRecord]:
        """Last 5 actions."""
        return self._action_history[-5:]

    # ─── Context Generation ────────────────────────────────────

    def get_context_prompt(self) -> str:
        """
        Generate a context string to inject into model prompts.
        This tells the model what it has already tried.
        """
        lines = []
        
        # Current state
        lines.append(f"## Session State (Step {self._step_count}, {self.elapsed_seconds:.0f}s elapsed)")
        
        # Visited URLs
        if self._visited_urls:
            unique = list(dict.fromkeys(self._visited_urls[-10:]))  # Last 10, deduped
            lines.append(f"\n### Pages Visited ({len(self.unique_urls)} unique):")
            for url in unique:
                count = self._visited_urls.count(url)
                flag = " ⚠️ (visited {count}x)" if count > 1 else ""
                lines.append(f"  - {url}{flag}")
        
        # Tried queries
        if self._tried_queries:
            lines.append(f"\n### Search Queries Tried ({len(self._tried_queries)}):")
            for q in self._tried_queries:
                lines.append(f"  - \"{q}\"")
            lines.append("  ⚠️ Do NOT repeat these queries. Try different terms.")
        
        # Recent actions
        if self._action_history:
            lines.append(f"\n### Recent Actions:")
            for record in self._action_history[-5:]:
                status = "✅" if record.success else "❌"
                lines.append(f"  Step {record.step}: {status} {record.action_type} — {record.details}")
        
        # Findings so far
        if self._findings:
            lines.append(f"\n### Findings So Far ({len(self._findings)}):")
            for f in self._findings:
                verified = "✅" if f.verified else "❓"
                lines.append(f"  {verified} {f.title} — {f.url}")
        
        # Errors
        if self._errors:
            lines.append(f"\n### Errors ({len(self._errors)}):")
            for e in self._errors[-3:]:
                lines.append(f"  ❌ {e}")
        
        # Current plan
        if self._current_plan:
            lines.append(f"\n### Current Plan:\n{self._current_plan}")
        
        return "\n".join(lines)

    def get_summary(self) -> Dict[str, Any]:
        """Get a JSON-serializable summary of the session."""
        return {
            "steps": self._step_count,
            "elapsed_seconds": round(self.elapsed_seconds, 1),
            "unique_urls_visited": len(self.unique_urls),
            "queries_tried": len(self._tried_queries),
            "findings_count": len(self._findings),
            "errors_count": len(self._errors),
            "findings": [
                {
                    "title": f.title,
                    "url": f.url,
                    "description": f.description,
                    "verified": f.verified,
                }
                for f in self._findings
            ],
        }

    def reset(self):
        """Clear all state."""
        self._visited_urls.clear()
        self._tried_queries.clear()
        self._action_history.clear()
        self._findings.clear()
        self._current_plan = None
        self._step_count = 0
        self._errors.clear()
        self._start_time = time.time()
