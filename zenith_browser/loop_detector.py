"""
Zenith Browser Agent — Loop Detector
=====================================
Detects when the agent is stuck in a loop and forces
strategy changes. Inspired by browser-use agent loop
detection and nanobrowser's self-correction.

Detects:
  - Same action repeated N times (back-button loop)
  - Consecutive scrolls without clicks (scroll trap)
  - Same URL visited repeatedly (navigation loop)
  - Identical screenshots (nothing changed)
"""

from dataclasses import dataclass, field
from typing import List, Optional, Tuple
from enum import Enum

from .actions import ParsedAction, ActionType


class StuckReason(Enum):
    NOT_STUCK = "not_stuck"
    REPEATED_ACTION = "repeated_action"         # Same action N times
    SCROLL_TRAP = "scroll_trap"                 # Too many scrolls
    URL_LOOP = "url_loop"                       # Visiting same URL
    SCREENSHOT_IDENTICAL = "screenshot_identical"  # Nothing changed
    TOO_MANY_FAILURES = "too_many_failures"       # Actions keep failing


@dataclass
class LoopBreaker:
    """Suggests an alternative action when stuck."""
    reason: StuckReason
    suggestion: str
    force_action: Optional[ParsedAction] = None


class LoopDetector:
    """
    Monitors action history and detects stuck patterns.
    When stuck, suggests alternative strategies.
    """

    def __init__(
        self,
        max_same_action: int = 3,
        max_scrolls: int = 4,
        max_same_url: int = 5,
        max_failures: int = 5,
    ):
        self.max_same_action = max_same_action
        self.max_scrolls = max_scrolls
        self.max_same_url = max_same_url
        self.max_failures = max_failures
        
        self._action_history: List[str] = []
        self._url_history: List[str] = []
        self._consecutive_scrolls: int = 0
        self._consecutive_failures: int = 0
        self._screenshot_sizes: List[int] = []

    def record_action(self, action: ParsedAction, success: bool = True):
        """Record an action taken by the agent."""
        action_key = self._action_key(action)
        self._action_history.append(action_key)
        
        # Track consecutive scrolls
        if action.action_type == ActionType.SCROLL:
            self._consecutive_scrolls += 1
        else:
            self._consecutive_scrolls = 0
        
        # Track failures
        if not success:
            self._consecutive_failures += 1
        else:
            self._consecutive_failures = 0

    def record_url(self, url: str):
        """Record a URL visit."""
        self._url_history.append(url)

    def record_screenshot_size(self, size_bytes: int):
        """Record screenshot file size for diff detection."""
        self._screenshot_sizes.append(size_bytes)

    def check(self) -> LoopBreaker:
        """
        Check if the agent is stuck. Returns a LoopBreaker
        with the reason and suggested fix.
        """
        # Check 1: Same action repeated N times
        if len(self._action_history) >= self.max_same_action:
            recent = self._action_history[-self.max_same_action:]
            if len(set(recent)) == 1:
                stuck_action = recent[0]
                return LoopBreaker(
                    reason=StuckReason.REPEATED_ACTION,
                    suggestion=self._suggest_for_repeated(stuck_action),
                    force_action=self._force_for_repeated(stuck_action),
                )

        # Check 2: Too many consecutive scrolls
        if self._consecutive_scrolls >= self.max_scrolls:
            return LoopBreaker(
                reason=StuckReason.SCROLL_TRAP,
                suggestion=(
                    "STOP SCROLLING. You've scrolled {n} times without clicking anything. "
                    "Try a different strategy: click a link, use the search bar, or navigate "
                    "to a specific URL directly."
                ).format(n=self._consecutive_scrolls),
                force_action=None,  # Let planner decide
            )

        # Check 3: Same URL visited repeatedly
        if len(self._url_history) >= self.max_same_url:
            recent_urls = self._url_history[-self.max_same_url:]
            if len(set(recent_urls)) <= 2:  # Bouncing between 1-2 URLs
                return LoopBreaker(
                    reason=StuckReason.URL_LOOP,
                    suggestion=(
                        "You are STUCK navigating between the same pages. "
                        "Try a completely different approach: use a search engine, "
                        "navigate to a new domain, or try different search terms."
                    ),
                )

        # Check 4: Screenshots identical (nothing changed)
        if len(self._screenshot_sizes) >= 3:
            recent_sizes = self._screenshot_sizes[-3:]
            # If all sizes within 1% of each other, likely identical
            avg = sum(recent_sizes) / len(recent_sizes)
            if avg > 0 and all(abs(s - avg) / avg < 0.01 for s in recent_sizes):
                return LoopBreaker(
                    reason=StuckReason.SCREENSHOT_IDENTICAL,
                    suggestion=(
                        "The page looks IDENTICAL for the last 3 steps. "
                        "Your actions are having no effect. Try clicking at a "
                        "different location, scrolling, or navigating to a new URL."
                    ),
                )

        # Check 5: Too many failures
        if self._consecutive_failures >= self.max_failures:
            return LoopBreaker(
                reason=StuckReason.TOO_MANY_FAILURES,
                suggestion=(
                    "The last {n} actions all FAILED. Something is wrong. "
                    "Try refreshing the page, navigating to a known URL, "
                    "or waiting for the page to load."
                ).format(n=self.max_failures),
            )

        return LoopBreaker(reason=StuckReason.NOT_STUCK, suggestion="")

    @property
    def is_stuck(self) -> bool:
        return self.check().reason != StuckReason.NOT_STUCK

    def reset(self):
        """Reset all tracking state."""
        self._action_history.clear()
        self._url_history.clear()
        self._consecutive_scrolls = 0
        self._consecutive_failures = 0
        self._screenshot_sizes.clear()

    # ─── Strategy Suggestions ──────────────────────────────────

    def _action_key(self, action: ParsedAction) -> str:
        """Create a hashable key for an action."""
        parts = [action.action_type.value]
        if action.coordinates:
            # Bucket coordinates to detect "approximately same" clicks
            bx = round(action.coordinates[0] / 50) * 50
            by = round(action.coordinates[1] / 50) * 50
            parts.append(f"{bx},{by}")
        if action.text:
            parts.append(action.text[:20])
        if action.direction:
            parts.append(action.direction)
        return "|".join(parts)

    def _suggest_for_repeated(self, stuck_action: str) -> str:
        """Suggest an alternative based on what action is stuck."""
        action_type = stuck_action.split("|")[0]
        
        suggestions = {
            "click": (
                "You keep clicking the same spot and it's not working. "
                "Try: 1) Scrolling to find different elements, "
                "2) Using the URL bar to navigate directly, "
                "3) Going to a different page entirely."
            ),
            "scroll": (
                "You're stuck scrolling. STOP. Instead: "
                "1) Click on a visible link or button, "
                "2) Use the search/filter functionality, "
                "3) Type a URL directly in the address bar."
            ),
            "go_back": (
                "You keep pressing BACK. This is a LOOP. "
                "Instead of going back, go FORWARD to a new URL. "
                "Try: visiting huggingface.co directly, or using a search engine."
            ),
            "type": (
                "You keep typing the same thing. Try a DIFFERENT search query "
                "or navigate to the page directly via URL."
            ),
        }
        
        return suggestions.get(action_type, "Try a completely different approach.")

    def _force_for_repeated(self, stuck_action: str) -> Optional[ParsedAction]:
        """Force a specific action to break out of a loop."""
        action_type = stuck_action.split("|")[0]
        
        if action_type == "go_back":
            # If stuck pressing back, force a direct URL navigation
            return ParsedAction(
                action_type=ActionType.GOTO,
                url="https://huggingface.co/models",
            )
        elif action_type == "scroll":
            # If stuck scrolling, force going back to search
            return ParsedAction(
                action_type=ActionType.GOTO,
                url="https://duckduckgo.com/",
            )
        
        return None
