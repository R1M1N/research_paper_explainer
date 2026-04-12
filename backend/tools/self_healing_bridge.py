"""
🩺 Self-Healing Bridge — Unified Failure Recovery
===================================================

Replaces the lightweight 85-LOC zenith_browser self_healing with a
full adapter to the 45KB cortex SelfHealingEngine.

This bridge:
  1. Routes ALL tool failures → cortex SelfHealingEngine
  2. Tracks domain reputation via StrategicMemory.DomainReputationTracker
  3. Learns success patterns via SuccessPatternLearner
  4. Provides retry strategies and circuit-breakers for each tool class
  5. Exposes "self_heal" and "get_system_health" as brain actions

Failure flow:
    Tool fails → ActionBridge catches → SelfHealingBridge.on_failure()
        → SelfHealingEngine.diagnose() → strategy selected
        → retry/fallback/circuit-break
        → DomainReputationTracker.update()
        → SuccessPatternLearner.record()

Usage:
    bridge = SelfHealingBridge()
    strategy = await bridge.on_failure("scrape_page", error, context)
    # strategy.action = "retry" | "fallback" | "skip" | "escalate"
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, TYPE_CHECKING

logger = logging.getLogger(__name__)


# =============================================================================
# ENUMS & TYPES
# =============================================================================

class HealAction(Enum):
    """What the self-healing system recommends."""
    RETRY = "retry"
    RETRY_WITH_BACKOFF = "retry_with_backoff"
    FALLBACK = "fallback"
    SKIP = "skip"
    CIRCUIT_BREAK = "circuit_break"
    ESCALATE = "escalate"


@dataclass
class HealStrategy:
    """A recommended recovery strategy."""
    action: HealAction
    reason: str
    retry_delay: float = 0.0
    fallback_action: Optional[str] = None
    max_retries: int = 3
    confidence: float = 0.5
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FailureRecord:
    """Record of a single failure event."""
    action_name: str
    error: str
    timestamp: float
    context: Dict[str, Any] = field(default_factory=dict)
    domain: Optional[str] = None
    recovered: bool = False
    recovery_strategy: Optional[str] = None


# =============================================================================
# CIRCUIT BREAKER
# =============================================================================

class CircuitBreaker:
    """
    Per-action circuit breaker.
    States: CLOSED (normal) → OPEN (blocked) → HALF_OPEN (testing).
    """

    def __init__(self, failure_threshold: int = 5, recovery_timeout: float = 300.0):
        self._failure_counts: Dict[str, int] = defaultdict(int)
        self._last_failure: Dict[str, float] = {}
        self._state: Dict[str, str] = defaultdict(lambda: "CLOSED")
        self._threshold = failure_threshold
        self._recovery_timeout = recovery_timeout

    def record_failure(self, action: str):
        self._failure_counts[action] += 1
        self._last_failure[action] = time.time()
        if self._failure_counts[action] >= self._threshold:
            self._state[action] = "OPEN"
            logger.warning(f"🔴 Circuit OPEN for '{action}' after {self._threshold} failures")

    def record_success(self, action: str):
        self._failure_counts[action] = 0
        self._state[action] = "CLOSED"

    def can_execute(self, action: str) -> bool:
        state = self._state[action]
        if state == "CLOSED":
            return True
        if state == "OPEN":
            elapsed = time.time() - self._last_failure.get(action, 0)
            if elapsed > self._recovery_timeout:
                self._state[action] = "HALF_OPEN"
                logger.info(f"🟡 Circuit HALF_OPEN for '{action}' — testing recovery")
                return True
            return False
        # HALF_OPEN — allow one test
        return True

    def get_status(self) -> Dict[str, Dict[str, Any]]:
        return {
            action: {
                "state": self._state[action],
                "failures": self._failure_counts[action],
                "last_failure": self._last_failure.get(action),
            }
            for action in set(list(self._failure_counts.keys()) + list(self._state.keys()))
            if self._failure_counts[action] > 0
        }


# =============================================================================
# DOMAIN REPUTATION TRACKER
# =============================================================================

class DomainReputationTracker:
    """Track domain-level success/failure rates for scraping/fetching."""

    def __init__(self):
        self._successes: Dict[str, int] = defaultdict(int)
        self._failures: Dict[str, int] = defaultdict(int)
        self._last_error: Dict[str, str] = {}

    def record_success(self, domain: str):
        self._successes[domain] += 1

    def record_failure(self, domain: str, error: str):
        self._failures[domain] += 1
        self._last_error[domain] = error

    def get_reputation(self, domain: str) -> float:
        """Returns reputation score 0.0 (terrible) → 1.0 (perfect)."""
        s = self._successes[domain]
        f = self._failures[domain]
        total = s + f
        if total == 0:
            return 0.5  # Unknown
        return s / total

    def is_blacklisted(self, domain: str, threshold: float = 0.1) -> bool:
        total = self._successes[domain] + self._failures[domain]
        return total >= 5 and self.get_reputation(domain) < threshold

    def get_status(self) -> Dict[str, Any]:
        domains = set(list(self._successes.keys()) + list(self._failures.keys()))
        return {
            d: {
                "reputation": round(self.get_reputation(d), 2),
                "successes": self._successes[d],
                "failures": self._failures[d],
                "blacklisted": self.is_blacklisted(d),
            }
            for d in domains
        }


# =============================================================================
# SUCCESS PATTERN LEARNER
# =============================================================================

class SuccessPatternLearner:
    """
    Learns which strategies work for which failure types.
    Simple frequency-based approach — no ML needed.
    """

    def __init__(self):
        # Maps (action, error_pattern) → {strategy: success_count}
        self._patterns: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

    def _error_key(self, action: str, error: str) -> str:
        """Create a normalized key from action + error."""
        # Simplify error to its type
        error_type = error.split(":")[0].strip()[:50]
        return f"{action}||{error_type}"

    def record_recovery(self, action: str, error: str, strategy: str, success: bool):
        key = self._error_key(action, error)
        if success:
            self._patterns[key][strategy] += 1
        else:
            self._patterns[key][strategy] -= 1

    def recommend_strategy(self, action: str, error: str) -> Optional[str]:
        """Recommend the best strategy for this failure type."""
        key = self._error_key(action, error)
        strategies = self._patterns.get(key, {})
        if not strategies:
            return None
        return max(strategies, key=strategies.get)


# =============================================================================
# FALLBACK MAP
# =============================================================================

# Maps action_name → list of alternative actions to try
FALLBACK_MAP: Dict[str, List[str]] = {
    "scrape_page": ["browser_scrape", "search_web"],
    "browser_scrape": ["scrape_page"],
    "browser_navigate": ["scrape_page"],
    "fetch_pdf": ["browser_download"],
    "browser_download": ["fetch_pdf"],
    "search_web": ["search_unified", "deep_scout"],
    "search_unified": ["search_web", "deep_scout"],
    "harvest_papers": ["search_unified"],
    "process_pdf": ["vlm_parse"],
    "vlm_parse": ["process_pdf"],
}


# =============================================================================
# SELF-HEALING BRIDGE
# =============================================================================

class SelfHealingBridge:
    """
    Central self-healing coordinator.
    
    Receives failure events from all tools, diagnoses issues,
    recommends strategies, and learns from outcomes.
    """

    def __init__(self):
        self._circuit = CircuitBreaker()
        self._domain_rep = DomainReputationTracker()
        self._learner = SuccessPatternLearner()
        self._history: List[FailureRecord] = []
        self._cortex_engine = None
        self._cortex_attempted = False

    def _try_load_cortex_engine(self):
        """Try to load the full cortex SelfHealingEngine."""
        if self._cortex_attempted:
            return
        self._cortex_attempted = True
        try:
            from zenith_cortex.knowledge_grid.agentic_brain.self_healing import SelfHealingEngine
            self._cortex_engine = SelfHealingEngine()
            logger.info("✅ Cortex SelfHealingEngine loaded")
        except Exception as e:
            logger.debug(f"Cortex SelfHealingEngine not available: {e}")

    # =========================================================================
    # MAIN ENTRY POINT — on_failure()
    # =========================================================================

    async def on_failure(
        self,
        action_name: str,
        error: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> HealStrategy:
        """
        Handle a tool failure. Returns recommended recovery strategy.
        
        This is called by ActionBridge when any action fails.
        """
        context = context or {}
        domain = context.get("domain", "")

        # Record the failure
        record = FailureRecord(
            action_name=action_name,
            error=error,
            timestamp=time.time(),
            context=context,
            domain=domain,
        )
        self._history.append(record)

        # Update tracking
        self._circuit.record_failure(action_name)
        if domain:
            self._domain_rep.record_failure(domain, error)

        # Try cortex engine first
        self._try_load_cortex_engine()
        if self._cortex_engine:
            try:
                cortex_result = await self._cortex_engine.diagnose(
                    action=action_name, error=error, context=context,
                )
                if cortex_result:
                    return HealStrategy(
                        action=HealAction(cortex_result.get("action", "retry")),
                        reason=cortex_result.get("reason", "Cortex diagnosis"),
                        retry_delay=cortex_result.get("delay", 1.0),
                        fallback_action=cortex_result.get("fallback"),
                        confidence=cortex_result.get("confidence", 0.7),
                    )
            except Exception as e:
                logger.debug(f"Cortex diagnosis failed, using local logic: {e}")

        # Local diagnosis logic
        return self._local_diagnose(action_name, error, context)

    def _local_diagnose(
        self,
        action_name: str,
        error: str,
        context: Dict[str, Any],
    ) -> HealStrategy:
        """Local fallback diagnosis when cortex engine unavailable."""
        error_lower = error.lower()

        # Check circuit breaker
        if not self._circuit.can_execute(action_name):
            return HealStrategy(
                action=HealAction.CIRCUIT_BREAK,
                reason=f"Circuit breaker OPEN for '{action_name}'",
                confidence=0.9,
            )

        # Check learned patterns
        learned = self._learner.recommend_strategy(action_name, error)
        if learned:
            try:
                return HealStrategy(
                    action=HealAction(learned),
                    reason=f"Learned pattern: {learned} works for this error type",
                    confidence=0.7,
                )
            except ValueError:
                pass

        # Check domain reputation
        domain = context.get("domain", "")
        if domain and self._domain_rep.is_blacklisted(domain):
            return HealStrategy(
                action=HealAction.SKIP,
                reason=f"Domain '{domain}' is blacklisted (reputation too low)",
                confidence=0.85,
            )

        # Error-type-based heuristics
        if "timeout" in error_lower or "timed out" in error_lower:
            return HealStrategy(
                action=HealAction.RETRY_WITH_BACKOFF,
                reason="Timeout error — retry with exponential backoff",
                retry_delay=5.0,
                max_retries=3,
                confidence=0.6,
            )

        if "rate limit" in error_lower or "429" in error_lower:
            return HealStrategy(
                action=HealAction.RETRY_WITH_BACKOFF,
                reason="Rate limited — back off significantly",
                retry_delay=30.0,
                max_retries=2,
                confidence=0.7,
            )

        if "not found" in error_lower or "404" in error_lower:
            return HealStrategy(
                action=HealAction.SKIP,
                reason="Resource not found — skipping",
                confidence=0.9,
            )

        if "connection" in error_lower or "refused" in error_lower:
            fallback = FALLBACK_MAP.get(action_name, [])
            if fallback:
                return HealStrategy(
                    action=HealAction.FALLBACK,
                    reason=f"Connection error — trying fallback: {fallback[0]}",
                    fallback_action=fallback[0],
                    confidence=0.6,
                )

        # Default: retry once
        fallbacks = FALLBACK_MAP.get(action_name, [])
        return HealStrategy(
            action=HealAction.RETRY,
            reason="Unknown error — attempting single retry",
            retry_delay=2.0,
            max_retries=1,
            fallback_action=fallbacks[0] if fallbacks else None,
            confidence=0.4,
        )

    # =========================================================================
    # OUTCOME RECORDING
    # =========================================================================

    def record_recovery(
        self,
        action_name: str,
        error: str,
        strategy: str,
        success: bool,
        domain: Optional[str] = None,
    ):
        """Record the outcome of a recovery attempt."""
        self._learner.record_recovery(action_name, error, strategy, success)

        if success:
            self._circuit.record_success(action_name)
            if domain:
                self._domain_rep.record_success(domain)
        else:
            self._circuit.record_failure(action_name)
            if domain:
                self._domain_rep.record_failure(domain, error)

    # =========================================================================
    # DIAGNOSTICS
    # =========================================================================

    def get_system_health(self) -> Dict[str, Any]:
        """Get comprehensive system health report."""
        recent_failures = [
            f for f in self._history
            if time.time() - f.timestamp < 3600  # Last hour
        ]

        # Calculate per-action failure rates
        action_stats: Dict[str, int] = defaultdict(int)
        for f in recent_failures:
            action_stats[f.action_name] += 1

        return {
            "total_failures_recorded": len(self._history),
            "failures_last_hour": len(recent_failures),
            "action_failure_counts": dict(action_stats),
            "circuit_breakers": self._circuit.get_status(),
            "domain_reputations": self._domain_rep.get_status(),
            "cortex_engine_loaded": self._cortex_engine is not None,
        }


# =============================================================================
# ACTION REGISTRATION (called by ActionBridge)
# =============================================================================

def register_self_healing_actions(bridge, controller) -> List[str]:
    """Register self-healing actions into ActionBridge/MissionController."""
    import sys
    from pathlib import Path
    _ROOT = Path(__file__).resolve().parent.parent.parent
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from zenith_cortex.knowledge_grid.agentic_brain.core_types import ExecutionResult

    healer = SelfHealingBridge()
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

    async def _action_self_heal(name, params):
        start = time.time()
        try:
            action_name = params.get("action_name")
            error = params.get("error")
            if not action_name or not error:
                return _make(name, False, error="Missing 'action_name' or 'error'")
            strategy = await healer.on_failure(action_name, error, params.get("context"))
            return _make(name, True, result={
                "action": strategy.action.value,
                "reason": strategy.reason,
                "retry_delay": strategy.retry_delay,
                "fallback_action": strategy.fallback_action,
                "confidence": strategy.confidence,
            }, confidence=strategy.confidence, quality_score=0.7, execution_time=time.time() - start)
        except Exception as e:
            return _make(name, False, error=str(e), execution_time=time.time() - start)

    async def _action_system_health(name, params):
        start = time.time()
        try:
            health = healer.get_system_health()
            return _make(name, True, result=health, confidence=0.95,
                        quality_score=0.9, execution_time=time.time() - start)
        except Exception as e:
            return _make(name, False, error=str(e), execution_time=time.time() - start)

    controller.register_action(
        name="self_heal", action=_action_self_heal,
        description=(
            "Diagnose a tool failure and get recovery strategy. "
            "Params: action_name (str, required), error (str, required), "
            "context (dict, optional)."
        ),
        estimated_time=2.0, success_probability=0.95,
    )
    actions.append("self_heal")

    controller.register_action(
        name="get_system_health", action=_action_system_health,
        description=(
            "Get comprehensive system health report: circuit breaker states, "
            "domain reputations, failure rates, self-healing status."
        ),
        estimated_time=1.0, success_probability=0.99,
    )
    actions.append("get_system_health")

    logger.info(f"🩺 Registered {len(actions)} self-healing actions")
    return actions
