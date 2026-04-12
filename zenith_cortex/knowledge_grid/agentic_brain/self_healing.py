"""
🔧 Self-Healing Engine
======================

Autonomous failure detection, diagnosis, and recovery.

This module implements:
- Real-time failure detection with pattern matching
- Root cause analysis with diagnostic reasoning
- Automated recovery strategy generation
- Recovery execution with fallback chains
- Pattern learning from success/failure outcomes

Based on:
- Google Vertex AI Self-Healing Plugins
- Autonomous Remediation Agents (76.5% recovery rate)
- Self-Debugging Judge Agents
"""

from __future__ import annotations

import logging
import time
import traceback
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Type

from .core_types import (
    Failure,
    FailureType,
    FailureSeverity,
    RecoveryStrategy,
    RecoveryAction,
    RecoveryResult,
    GoalNode,
    GoalStatus,
    GoalTree,
    ExecutionResult,
    MissionState,
)

logger = logging.getLogger(__name__)


# =============================================================================
# FAILURE DETECTION
# =============================================================================

class FailureSignature:
    """
    Pattern for detecting specific failure types.
    
    Matches against error messages, codes, and context.
    """
    
    def __init__(
        self,
        failure_type: FailureType,
        patterns: List[str],  # Substrings to match
        error_codes: Optional[Set[str]] = None,
        context_keys: Optional[Dict[str, Any]] = None,
    ):
        self.failure_type = failure_type
        self.patterns = [p.lower() for p in patterns]
        self.error_codes = error_codes or set()
        self.context_keys = context_keys or {}
    
    def matches(
        self, 
        error_message: str, 
        error_code: Optional[str],
        context: Dict[str, Any],
    ) -> bool:
        """Check if this signature matches the failure."""
        # Check error code
        if error_code and self.error_codes:
            if error_code in self.error_codes:
                return True
        
        # Check error message patterns
        message_lower = error_message.lower()
        for pattern in self.patterns:
            if pattern in message_lower:
                return True
        
        # Check context keys
        for key, value in self.context_keys.items():
            if key in context and context[key] == value:
                return True
        
        return False


class FailureDetector:
    """
    Detects and classifies failures from execution results.
    
    Uses pattern matching and heuristics to identify failure types.
    """
    
    def __init__(self):
        self.signatures = self._build_default_signatures()
        self.threshold_config = {
            "empty_result_threshold": 0,
            "low_confidence_threshold": 0.3,
            "slow_execution_multiplier": 5.0,
        }
    
    def _build_default_signatures(self) -> List[FailureSignature]:
        """Build default failure signatures."""
        return [
            # Network failures
            FailureSignature(
                FailureType.TIMEOUT,
                ["timeout", "timed out", "deadline exceeded", "connection timeout"],
                {"ETIMEDOUT", "408", "504"},
            ),
            FailureSignature(
                FailureType.CONNECTION_ERROR,
                ["connection refused", "connection reset", "network unreachable",
                 "dns resolution failed", "name resolution failed"],
                {"ECONNREFUSED", "ECONNRESET", "ENETUNREACH"},
            ),
            FailureSignature(
                FailureType.RESOURCE_UNAVAILABLE,
                ["not found", "does not exist", "no such", "unavailable"],
                {"404", "410", "503"},
            ),
            
            # Rate limiting
            FailureSignature(
                FailureType.RATE_LIMITED,
                ["rate limit", "too many requests", "quota exceeded", 
                 "throttled", "slow down"],
                {"429", "RATE_LIMIT"},
            ),
            
            # Authentication
            FailureSignature(
                FailureType.AUTHENTICATION_FAILED,
                ["authentication failed", "invalid credentials", "login failed",
                 "unauthorized", "access denied"],
                {"401", "AUTH_FAILED"},
            ),
            FailureSignature(
                FailureType.AUTHORIZATION_DENIED,
                ["forbidden", "permission denied", "access forbidden",
                 "not authorized", "insufficient permissions"],
                {"403", "FORBIDDEN"},
            ),
            FailureSignature(
                FailureType.SESSION_EXPIRED,
                ["session expired", "session invalid", "token expired",
                 "please login again"],
            ),
            
            # Content failures
            FailureSignature(
                FailureType.CONTENT_NOT_FOUND,
                ["content not found", "page not found", "article not found",
                 "paper not found", "no results"],
            ),
            FailureSignature(
                FailureType.EXTRACTION_FAILED,
                ["extraction failed", "parse error", "could not extract",
                 "failed to parse", "invalid format"],
            ),
            FailureSignature(
                FailureType.PARSING_ERROR,
                ["json decode error", "xml parse error", "invalid json",
                 "malformed response", "decode error"],
            ),
            
            # Validation
            FailureSignature(
                FailureType.VALIDATION_FAILED,
                ["validation failed", "invalid input", "constraint violation",
                 "schema validation", "type error"],
            ),
        ]
    
    def detect(
        self,
        result: ExecutionResult,
        node: GoalNode,
        expected_time: Optional[float] = None,
    ) -> Optional[Failure]:
        """
        Detect failure from an execution result.
        
        Args:
            result: The execution result to analyze
            node: The goal node that was executed
            expected_time: Expected execution time (for timeout detection)
            
        Returns:
            Failure object if failure detected, None otherwise
        """
        # Success case
        if result.success and result.confidence > self.threshold_config["low_confidence_threshold"]:
            return None
        
        # Detect failure type
        failure_type = FailureType.UNKNOWN
        error_message = result.error or ""
        
        # Check for explicit error
        if result.error:
            for sig in self.signatures:
                if sig.matches(error_message, None, result.resource_usage):
                    failure_type = sig.failure_type
                    break
        
        # Check for empty/low-quality result
        elif not result.success:
            if result.result is None:
                failure_type = FailureType.CONTENT_NOT_FOUND
            elif result.confidence < self.threshold_config["low_confidence_threshold"]:
                failure_type = FailureType.QUALITY_THRESHOLD_NOT_MET
        
        # Check for slow execution (potential timeout that completed)
        if expected_time and result.execution_time_seconds > expected_time * self.threshold_config["slow_execution_multiplier"]:
            if failure_type == FailureType.UNKNOWN:
                failure_type = FailureType.TIMEOUT
        
        # Create failure record
        severity = self._assess_severity(failure_type, node)
        
        return Failure(
            type=failure_type,
            severity=severity,
            node_id=node.id,
            mission_id="",  # Filled by caller
            action_name=node.action_name or "",
            error_message=error_message,
            context={"execution_result": str(result)[:500]},
            input_parameters=node.action_params,
            partial_result=result.result if not result.success else None,
            attempt_number=node.attempts,
        )
    
    def _assess_severity(
        self, 
        failure_type: FailureType, 
        node: GoalNode,
    ) -> FailureSeverity:
        """Assess failure severity based on type and context."""
        # Critical failures
        if failure_type in (
            FailureType.INTERNAL_ERROR,
            FailureType.RESOURCE_EXHAUSTED,
        ):
            return FailureSeverity.CRITICAL
        
        # High severity
        if failure_type in (
            FailureType.AUTHENTICATION_FAILED,
            FailureType.AUTHORIZATION_DENIED,
            FailureType.DEPENDENCY_FAILED,
        ):
            return FailureSeverity.HIGH
        
        # Medium severity
        if failure_type in (
            FailureType.TIMEOUT,
            FailureType.RATE_LIMITED,
            FailureType.EXTRACTION_FAILED,
        ):
            return FailureSeverity.MEDIUM
        
        # Low severity
        return FailureSeverity.LOW
    
    def register_signature(self, signature: FailureSignature):
        """Register a custom failure signature."""
        self.signatures.append(signature)


# =============================================================================
# DIAGNOSTIC ENGINE
# =============================================================================

@dataclass
class Diagnosis:
    """Result of failure diagnosis."""
    failure_id: str
    root_cause: str
    confidence: float
    contributing_factors: List[str] = field(default_factory=list)
    affected_components: List[str] = field(default_factory=list)
    recommended_actions: List[RecoveryAction] = field(default_factory=list)
    similar_past_failures: List[str] = field(default_factory=list)


class DiagnosticEngine:
    """
    Performs root cause analysis on failures.
    
    Uses pattern matching, context analysis, and historical
    data to identify the root cause and recommend recovery actions.
    """
    
    def __init__(self):
        # Failure type to root cause mappings
        self.root_cause_map: Dict[FailureType, List[str]] = {
            FailureType.TIMEOUT: [
                "Network congestion",
                "Server overloaded",
                "Request too complex",
                "Firewall blocking",
            ],
            FailureType.RATE_LIMITED: [
                "API rate limit exceeded",
                "Too many concurrent requests",
                "Daily quota exhausted",
            ],
            FailureType.AUTHENTICATION_FAILED: [
                "Invalid credentials",
                "Token expired",
                "Account suspended",
                "IP blocked",
            ],
            FailureType.RESOURCE_UNAVAILABLE: [
                "Resource deleted",
                "Server down",
                "Region unavailable",
                "Maintenance window",
            ],
            FailureType.EXTRACTION_FAILED: [
                "Page structure changed",
                "Content dynamically loaded",
                "Anti-scraping protection",
                "Malformed response",
            ],
        }
        
        # Action recommendations by failure type
        self.action_recommendations: Dict[FailureType, List[RecoveryAction]] = {
            FailureType.TIMEOUT: [
                RecoveryAction.RETRY_WITH_BACKOFF,
                RecoveryAction.PARAMETER_ADJUSTMENT,
                RecoveryAction.ALTERNATIVE_SOURCE,
            ],
            FailureType.RATE_LIMITED: [
                RecoveryAction.RETRY_WITH_BACKOFF,
                RecoveryAction.ALTERNATIVE_SOURCE,
                RecoveryAction.SKIP_AND_CONTINUE,
            ],
            FailureType.AUTHENTICATION_FAILED: [
                RecoveryAction.RETRY,
                RecoveryAction.ESCALATE,
            ],
            FailureType.RESOURCE_UNAVAILABLE: [
                RecoveryAction.ALTERNATIVE_SOURCE,
                RecoveryAction.SKIP_AND_CONTINUE,
            ],
            FailureType.EXTRACTION_FAILED: [
                RecoveryAction.ALTERNATIVE_METHOD,
                RecoveryAction.PARAMETER_ADJUSTMENT,
                RecoveryAction.PARTIAL_ACCEPT,
            ],
            FailureType.CONTENT_NOT_FOUND: [
                RecoveryAction.ALTERNATIVE_SOURCE,
                RecoveryAction.PARAMETER_ADJUSTMENT,
                RecoveryAction.SKIP_AND_CONTINUE,
            ],
        }
        
        # Historical failures for pattern learning
        self.failure_history: List[Failure] = []
    
    def diagnose(
        self, 
        failure: Failure,
        execution_context: Dict[str, Any],
    ) -> Diagnosis:
        """
        Diagnose a failure and identify root cause.
        
        Args:
            failure: The failure to diagnose
            execution_context: Additional context about the execution
            
        Returns:
            Diagnosis with root cause and recommendations
        """
        logger.info(f"Diagnosing failure: {failure.type.value}")
        
        # Get potential root causes
        root_causes = self.root_cause_map.get(
            failure.type, 
            ["Unknown cause"]
        )
        
        # Analyze context to select most likely cause
        root_cause, confidence = self._analyze_context(
            failure, root_causes, execution_context
        )
        
        # Identify contributing factors
        contributing_factors = self._identify_contributing_factors(
            failure, execution_context
        )
        
        # Find similar past failures
        similar = self._find_similar_failures(failure)
        
        # Get recommended actions
        recommended = self.action_recommendations.get(
            failure.type,
            [RecoveryAction.RETRY, RecoveryAction.ESCALATE]
        )
        
        diagnosis = Diagnosis(
            failure_id=failure.id,
            root_cause=root_cause,
            confidence=confidence,
            contributing_factors=contributing_factors,
            affected_components=[failure.action_name],
            recommended_actions=recommended,
            similar_past_failures=[f.id for f in similar[:3]],
        )
        
        # Update failure with diagnosis
        failure.diagnosed = True
        failure.root_cause = root_cause
        failure.contributing_factors = contributing_factors
        
        # Store for learning
        self.failure_history.append(failure)
        
        return diagnosis
    
    def _analyze_context(
        self,
        failure: Failure,
        root_causes: List[str],
        context: Dict[str, Any],
    ) -> Tuple[str, float]:
        """Analyze context to determine most likely root cause."""
        # Simple heuristic scoring
        scores = {}
        
        for cause in root_causes:
            score = 1.0 / len(root_causes)  # Base probability
            
            # Boost based on error message keywords
            cause_lower = cause.lower()
            msg_lower = failure.error_message.lower()
            
            keywords = cause_lower.split()
            matches = sum(1 for k in keywords if k in msg_lower)
            score += matches * 0.1
            
            # Check for time-of-day patterns (rate limits more common during peak)
            if "rate limit" in cause_lower:
                hour = datetime.utcnow().hour
                if 9 <= hour <= 17:  # Business hours
                    score += 0.1
            
            # Check for repeated failures (suggests systemic issue)
            if failure.attempt_number > 1:
                if "overloaded" in cause_lower or "congestion" in cause_lower:
                    score += 0.15
            
            scores[cause] = score
        
        # Normalize and return best
        total = sum(scores.values())
        if total > 0:
            scores = {k: v / total for k, v in scores.items()}
        
        best_cause = max(scores, key=scores.get)
        return best_cause, scores[best_cause]
    
    def _identify_contributing_factors(
        self,
        failure: Failure,
        context: Dict[str, Any],
    ) -> List[str]:
        """Identify factors that contributed to the failure."""
        factors = []
        
        # Check attempt count
        if failure.attempt_number > 1:
            factors.append(f"Repeated failure (attempt {failure.attempt_number})")
        
        # Check for partial results
        if failure.partial_result:
            factors.append("Partial result obtained before failure")
        
        # Check time of day
        hour = failure.occurred_at.hour
        if hour < 6 or hour > 22:
            factors.append("Off-peak hours execution")
        
        # Check context for resource usage
        resource_usage = context.get("resource_usage", {})
        if resource_usage.get("memory_percent", 0) > 80:
            factors.append("High memory usage")
        if resource_usage.get("cpu_percent", 0) > 90:
            factors.append("High CPU usage")
        
        return factors
    
    def _find_similar_failures(self, failure: Failure) -> List[Failure]:
        """Find similar failures from history."""
        similar = []
        
        for past in self.failure_history:
            if past.id == failure.id:
                continue
            
            similarity = 0.0
            
            # Same failure type
            if past.type == failure.type:
                similarity += 0.4
            
            # Same action
            if past.action_name == failure.action_name:
                similarity += 0.3
            
            # Similar error message
            if past.error_message and failure.error_message:
                words_past = set(past.error_message.lower().split())
                words_curr = set(failure.error_message.lower().split())
                overlap = len(words_past & words_curr) / max(len(words_past | words_curr), 1)
                similarity += overlap * 0.3
            
            if similarity > 0.5:
                similar.append((past, similarity))
        
        # Sort by similarity
        similar.sort(key=lambda x: -x[1])
        return [f for f, _ in similar]


# =============================================================================
# RECOVERY PLANNER
# =============================================================================

class RecoveryPlanner:
    """
    Plans and generates recovery strategies for failures.
    
    Maintains a library of recovery templates and adapts
    them based on failure context and historical success rates.
    """
    
    def __init__(self):
        self.strategy_templates = self._build_default_strategies()
        self.strategy_stats: Dict[str, Tuple[int, int]] = {}  # id -> (successes, total)
    
    def _build_default_strategies(self) -> Dict[str, RecoveryStrategy]:
        """Build default recovery strategy templates."""
        strategies = {}
        
        # Simple retry
        strategies["retry_simple"] = RecoveryStrategy(
            id="retry_simple",
            name="Simple Retry",
            description="Retry the action immediately",
            failure_types=[FailureType.TIMEOUT, FailureType.CONNECTION_ERROR],
            action=RecoveryAction.RETRY,
            max_attempts=2,
            success_probability=0.6,
            estimated_time_seconds=5.0,
        )
        
        # Retry with exponential backoff
        strategies["retry_backoff"] = RecoveryStrategy(
            id="retry_backoff",
            name="Retry with Backoff",
            description="Retry with exponential backoff",
            failure_types=[
                FailureType.RATE_LIMITED, 
                FailureType.TIMEOUT,
                FailureType.CONNECTION_ERROR,
            ],
            action=RecoveryAction.RETRY_WITH_BACKOFF,
            action_params={"initial_delay": 2.0, "max_delay": 60.0, "multiplier": 2.0},
            max_attempts=5,
            backoff_multiplier=2.0,
            success_probability=0.75,
            estimated_time_seconds=30.0,
            fallback_strategy_id="alternative_source",
        )
        
        # Alternative source
        strategies["alternative_source"] = RecoveryStrategy(
            id="alternative_source",
            name="Try Alternative Source",
            description="Attempt to retrieve from a different source",
            failure_types=[
                FailureType.RESOURCE_UNAVAILABLE,
                FailureType.RATE_LIMITED,
                FailureType.TIMEOUT,
            ],
            action=RecoveryAction.ALTERNATIVE_SOURCE,
            success_probability=0.7,
            estimated_time_seconds=15.0,
            fallback_strategy_id="skip_continue",
        )
        
        # Alternative extraction method
        strategies["alternative_method"] = RecoveryStrategy(
            id="alternative_method",
            name="Try Alternative Method",
            description="Use a different extraction or processing method",
            failure_types=[
                FailureType.EXTRACTION_FAILED,
                FailureType.PARSING_ERROR,
            ],
            action=RecoveryAction.ALTERNATIVE_METHOD,
            success_probability=0.65,
            estimated_time_seconds=20.0,
        )
        
        # Parameter adjustment
        strategies["adjust_params"] = RecoveryStrategy(
            id="adjust_params",
            name="Adjust Parameters",
            description="Modify request parameters and retry",
            failure_types=[
                FailureType.TIMEOUT,
                FailureType.VALIDATION_FAILED,
                FailureType.CONTENT_NOT_FOUND,
            ],
            action=RecoveryAction.PARAMETER_ADJUSTMENT,
            action_params={"reduce_batch_size": True, "simplify_query": True},
            success_probability=0.5,
            estimated_time_seconds=10.0,
        )
        
        # Skip and continue
        strategies["skip_continue"] = RecoveryStrategy(
            id="skip_continue",
            name="Skip and Continue",
            description="Skip this goal and continue with others",
            failure_types=list(FailureType),
            action=RecoveryAction.SKIP_AND_CONTINUE,
            success_probability=1.0,  # Always "succeeds"
            estimated_time_seconds=0.1,
        )
        
        # Accept partial results
        strategies["partial_accept"] = RecoveryStrategy(
            id="partial_accept",
            name="Accept Partial Results",
            description="Accept whatever partial results were obtained",
            failure_types=[
                FailureType.TIMEOUT,
                FailureType.EXTRACTION_FAILED,
            ],
            action=RecoveryAction.PARTIAL_ACCEPT,
            success_probability=0.8,
            estimated_time_seconds=1.0,
        )
        
        # Escalate to human
        strategies["escalate"] = RecoveryStrategy(
            id="escalate",
            name="Escalate to Human",
            description="Request human intervention",
            failure_types=[
                FailureType.AUTHENTICATION_FAILED,
                FailureType.AUTHORIZATION_DENIED,
                FailureType.INTERNAL_ERROR,
            ],
            action=RecoveryAction.ESCALATE,
            success_probability=0.9,
            estimated_time_seconds=300.0,  # Requires human time
        )
        
        return strategies
    
    def generate_strategies(
        self, 
        failure: Failure,
        diagnosis: Diagnosis,
        available_alternatives: Optional[List[str]] = None,
    ) -> List[RecoveryStrategy]:
        """
        Generate ranked recovery strategies for a failure.
        
        Args:
            failure: The failure to recover from
            diagnosis: Diagnosis result
            available_alternatives: Available alternative actions/sources
            
        Returns:
            List of strategies sorted by expected success
        """
        applicable = []
        
        for strategy in self.strategy_templates.values():
            # Check if strategy applies to this failure type
            if failure.type in strategy.failure_types or not strategy.failure_types:
                # Calculate adjusted success probability
                base_prob = strategy.success_probability
                historical = self._get_historical_success_rate(strategy.id)
                
                # Weight historical data if available
                if historical is not None:
                    adjusted_prob = 0.3 * base_prob + 0.7 * historical
                else:
                    adjusted_prob = base_prob
                
                # Adjust based on severity
                if failure.severity == FailureSeverity.CRITICAL:
                    if strategy.action == RecoveryAction.SKIP_AND_CONTINUE:
                        adjusted_prob *= 0.5  # Penalize skipping critical failures
                
                # Create adapted strategy
                adapted = RecoveryStrategy(
                    id=strategy.id,
                    name=strategy.name,
                    description=strategy.description,
                    failure_types=strategy.failure_types,
                    action=strategy.action,
                    action_params=strategy.action_params.copy(),
                    max_attempts=strategy.max_attempts,
                    timeout_seconds=strategy.timeout_seconds,
                    backoff_multiplier=strategy.backoff_multiplier,
                    success_probability=adjusted_prob,
                    estimated_time_seconds=strategy.estimated_time_seconds,
                    fallback_strategy_id=strategy.fallback_strategy_id,
                )
                
                # Add alternatives if applicable
                if strategy.action == RecoveryAction.ALTERNATIVE_SOURCE and available_alternatives:
                    adapted.action_params["alternatives"] = available_alternatives
                
                applicable.append(adapted)
        
        # Sort by expected value (probability * -time) 
        applicable.sort(
            key=lambda s: s.success_probability / max(s.estimated_time_seconds, 0.1),
            reverse=True
        )
        
        return applicable
    
    def _get_historical_success_rate(self, strategy_id: str) -> Optional[float]:
        """Get historical success rate for a strategy."""
        if strategy_id not in self.strategy_stats:
            return None
        
        successes, total = self.strategy_stats[strategy_id]
        if total == 0:
            return None
        
        return successes / total
    
    def record_outcome(self, strategy_id: str, success: bool):
        """Record strategy outcome for learning."""
        if strategy_id not in self.strategy_stats:
            self.strategy_stats[strategy_id] = (0, 0)
        
        successes, total = self.strategy_stats[strategy_id]
        if success:
            self.strategy_stats[strategy_id] = (successes + 1, total + 1)
        else:
            self.strategy_stats[strategy_id] = (successes, total + 1)
    
    def get_strategy(self, strategy_id: str) -> Optional[RecoveryStrategy]:
        """Get a strategy by ID."""
        return self.strategy_templates.get(strategy_id)


# =============================================================================
# HEALING EXECUTOR
# =============================================================================

class HealingExecutor:
    """
    Executes recovery strategies with monitoring.
    
    Handles:
    - Strategy execution with progress tracking
    - Fallback chain management
    - Timeout and retry handling
    - Success/failure reporting
    """
    
    def __init__(
        self,
        action_executor: Optional[Callable[[str, Dict], ExecutionResult]] = None,
        max_healing_attempts: int = 5,
        total_timeout_seconds: float = 300.0,
    ):
        self.action_executor = action_executor
        self.max_attempts = max_healing_attempts
        self.total_timeout = total_timeout_seconds
    
    async def execute(
        self,
        strategies: List[RecoveryStrategy],
        failure: Failure,
        node: GoalNode,
        goal_tree: GoalTree,
    ) -> RecoveryResult:
        """
        Execute recovery strategies in order until one succeeds.
        
        Args:
            strategies: Ordered list of strategies to try
            failure: The failure being recovered
            node: The failed node
            goal_tree: The goal tree
            
        Returns:
            RecoveryResult with outcome
        """
        start_time = time.time()
        total_attempts = 0
        last_error = None
        
        for strategy in strategies:
            # Check total timeout
            elapsed = time.time() - start_time
            if elapsed >= self.total_timeout:
                logger.warning("Healing timeout reached")
                break
            
            # Check attempt limit
            if total_attempts >= self.max_attempts:
                logger.warning("Max healing attempts reached")
                break
            
            logger.info(f"Attempting recovery: {strategy.name}")
            
            try:
                result = await self._execute_strategy(
                    strategy, failure, node, goal_tree
                )
                total_attempts += 1
                
                if result.success:
                    return RecoveryResult(
                        strategy_id=strategy.id,
                        success=True,
                        attempts_made=total_attempts,
                        total_time_seconds=time.time() - start_time,
                        recovered_result=result.recovered_result,
                    )
                else:
                    last_error = result.final_error
                    
                    # Try fallback if available
                    if strategy.fallback_strategy_id:
                        fallback = next(
                            (s for s in strategies if s.id == strategy.fallback_strategy_id),
                            None
                        )
                        if fallback:
                            logger.info(f"Trying fallback: {fallback.name}")
                            strategies.insert(strategies.index(strategy) + 1, fallback)
                
            except Exception as e:
                logger.error(f"Strategy execution error: {e}")
                last_error = str(e)
                total_attempts += 1
        
        # All strategies failed
        return RecoveryResult(
            strategy_id=strategies[0].id if strategies else "",
            success=False,
            attempts_made=total_attempts,
            total_time_seconds=time.time() - start_time,
            final_error=last_error,
            escalation_needed=True,
        )
    
    async def _execute_strategy(
        self,
        strategy: RecoveryStrategy,
        failure: Failure,
        node: GoalNode,
        goal_tree: GoalTree,
    ) -> RecoveryResult:
        """Execute a single recovery strategy."""
        result = RecoveryResult(
            strategy_id=strategy.id,
            success=False,
            attempts_made=0,
            total_time_seconds=0.0,
        )
        
        action = strategy.action
        params = strategy.action_params.copy()
        
        if action == RecoveryAction.RETRY:
            # Simple retry
            result = await self._retry_action(node, 1, 0)
        
        elif action == RecoveryAction.RETRY_WITH_BACKOFF:
            # Retry with exponential backoff
            result = await self._retry_with_backoff(
                node,
                strategy.max_attempts,
                params.get("initial_delay", 1.0),
                params.get("max_delay", 60.0),
                strategy.backoff_multiplier,
            )
        
        elif action == RecoveryAction.ALTERNATIVE_SOURCE:
            # Try alternative sources
            alternatives = params.get("alternatives", [])
            result = await self._try_alternatives(node, alternatives, goal_tree)
        
        elif action == RecoveryAction.ALTERNATIVE_METHOD:
            # Try different extraction method
            result = await self._try_alternative_method(node, failure)
        
        elif action == RecoveryAction.PARAMETER_ADJUSTMENT:
            # Adjust parameters and retry
            result = await self._retry_with_adjusted_params(node, params)
        
        elif action == RecoveryAction.SKIP_AND_CONTINUE:
            # Skip this goal
            result = RecoveryResult(
                strategy_id=strategy.id,
                success=True,
                attempts_made=0,
                total_time_seconds=0.0,
                recovered_result=None,  # Explicitly skipped
            )
        
        elif action == RecoveryAction.PARTIAL_ACCEPT:
            # Accept partial results
            if failure.partial_result:
                result = RecoveryResult(
                    strategy_id=strategy.id,
                    success=True,
                    attempts_made=0,
                    total_time_seconds=0.0,
                    recovered_result=failure.partial_result,
                )
        
        elif action == RecoveryAction.ESCALATE:
            # Log escalation, return failure
            logger.warning(f"ESCALATION REQUIRED: {failure.error_message}")
            result = RecoveryResult(
                strategy_id=strategy.id,
                success=False,
                attempts_made=0,
                total_time_seconds=0.0,
                escalation_needed=True,
            )
        
        return result
    
    async def _retry_action(
        self, 
        node: GoalNode, 
        max_attempts: int,
        delay: float,
    ) -> RecoveryResult:
        """Retry the original action."""
        import asyncio
        
        for attempt in range(max_attempts):
            if delay > 0:
                await asyncio.sleep(delay)
            
            if self.action_executor:
                result = await self.action_executor(
                    node.action_name or "",
                    node.action_params
                )
                
                if result.success:
                    return RecoveryResult(
                        strategy_id="retry",
                        success=True,
                        attempts_made=attempt + 1,
                        total_time_seconds=result.execution_time_seconds,
                        recovered_result=result.result,
                    )
        
        return RecoveryResult(
            strategy_id="retry",
            success=False,
            attempts_made=max_attempts,
            total_time_seconds=delay * max_attempts,
            final_error="Retry attempts exhausted",
        )
    
    async def _retry_with_backoff(
        self,
        node: GoalNode,
        max_attempts: int,
        initial_delay: float,
        max_delay: float,
        multiplier: float,
    ) -> RecoveryResult:
        """Retry with exponential backoff."""
        import asyncio
        
        delay = initial_delay
        total_time = 0.0
        
        for attempt in range(max_attempts):
            await asyncio.sleep(delay)
            total_time += delay
            
            if self.action_executor:
                result = await self.action_executor(
                    node.action_name or "",
                    node.action_params
                )
                
                if result.success:
                    return RecoveryResult(
                        strategy_id="retry_backoff",
                        success=True,
                        attempts_made=attempt + 1,
                        total_time_seconds=total_time + result.execution_time_seconds,
                        recovered_result=result.result,
                    )
            
            delay = min(delay * multiplier, max_delay)
        
        return RecoveryResult(
            strategy_id="retry_backoff",
            success=False,
            attempts_made=max_attempts,
            total_time_seconds=total_time,
            final_error="Backoff retry exhausted",
        )
    
    async def _try_alternatives(
        self,
        node: GoalNode,
        alternatives: List[str],
        goal_tree: GoalTree,
    ) -> RecoveryResult:
        """Try alternative sources/actions."""
        for alt in alternatives:
            alt_node = goal_tree.get_node(alt)
            if not alt_node:
                continue
            
            if self.action_executor:
                result = await self.action_executor(
                    alt_node.action_name or "",
                    alt_node.action_params
                )
                
                if result.success:
                    return RecoveryResult(
                        strategy_id="alternative_source",
                        success=True,
                        attempts_made=1,
                        total_time_seconds=result.execution_time_seconds,
                        recovered_result=result.result,
                    )
        
        return RecoveryResult(
            strategy_id="alternative_source",
            success=False,
            attempts_made=len(alternatives),
            total_time_seconds=0.0,
            final_error="No alternatives succeeded",
        )
    
    async def _try_alternative_method(
        self,
        node: GoalNode,
        failure: Failure,
    ) -> RecoveryResult:
        """Try alternative extraction method."""
        # Placeholder - would integrate with actual extraction methods
        return RecoveryResult(
            strategy_id="alternative_method",
            success=False,
            attempts_made=1,
            total_time_seconds=1.0,
            final_error="Alternative method not implemented",
        )
    
    async def _retry_with_adjusted_params(
        self,
        node: GoalNode,
        adjustments: Dict[str, Any],
    ) -> RecoveryResult:
        """Retry with adjusted parameters."""
        adjusted_params = node.action_params.copy()
        
        # Apply adjustments
        if adjustments.get("reduce_batch_size"):
            if "batch_size" in adjusted_params:
                adjusted_params["batch_size"] = max(1, adjusted_params["batch_size"] // 2)
        
        if adjustments.get("simplify_query"):
            if "query" in adjusted_params and isinstance(adjusted_params["query"], str):
                # Simplify by taking first 50 chars
                adjusted_params["query"] = adjusted_params["query"][:50]
        
        if self.action_executor:
            result = await self.action_executor(
                node.action_name or "",
                adjusted_params
            )
            
            if result.success:
                return RecoveryResult(
                    strategy_id="adjust_params",
                    success=True,
                    attempts_made=1,
                    total_time_seconds=result.execution_time_seconds,
                    recovered_result=result.result,
                )
        
        return RecoveryResult(
            strategy_id="adjust_params",
            success=False,
            attempts_made=1,
            total_time_seconds=1.0,
            final_error="Adjusted parameters did not help",
        )


# =============================================================================
# SELF-HEALING ENGINE (INTEGRATED)
# =============================================================================

class SelfHealingEngine:
    """
    Complete self-healing system integrating detection, diagnosis, and recovery.
    
    Provides:
    - Automatic failure detection from execution results
    - Root cause analysis
    - Recovery strategy generation and execution
    - Learning from outcomes
    """
    
    def __init__(
        self,
        action_executor: Optional[Callable] = None,
        max_healing_attempts: int = 5,
        auto_heal: bool = True,
    ):
        self.detector = FailureDetector()
        self.diagnostic = DiagnosticEngine()
        self.planner = RecoveryPlanner()
        self.executor = HealingExecutor(
            action_executor=action_executor,
            max_healing_attempts=max_healing_attempts,
        )
        
        self.auto_heal = auto_heal
        
        # Statistics
        self.total_failures_detected = 0
        self.total_recoveries_attempted = 0
        self.total_recoveries_succeeded = 0
    
    async def process_result(
        self,
        result: ExecutionResult,
        node: GoalNode,
        goal_tree: GoalTree,
        mission_state: MissionState,
    ) -> Tuple[bool, Optional[RecoveryResult]]:
        """
        Process an execution result, detecting and healing failures.
        
        Args:
            result: The execution result
            node: The executed node
            goal_tree: The goal tree
            mission_state: Current mission state
            
        Returns:
            Tuple of (success, recovery_result)
        """
        # Detect failure
        failure = self.detector.detect(result, node)
        
        if failure is None:
            return True, None
        
        self.total_failures_detected += 1
        failure.mission_id = mission_state.mission_id
        mission_state.failures.append(failure)
        
        logger.warning(
            f"Failure detected: {failure.type.value} - {failure.error_message[:100]}"
        )
        
        if not self.auto_heal:
            return False, None
        
        # Diagnose
        diagnosis = self.diagnostic.diagnose(
            failure,
            {"resource_usage": result.resource_usage}
        )
        
        logger.info(f"Diagnosis: {diagnosis.root_cause} (confidence: {diagnosis.confidence:.2f})")
        
        # Generate recovery strategies
        alternatives = self._get_alternatives(node, goal_tree)
        strategies = self.planner.generate_strategies(failure, diagnosis, alternatives)
        
        if not strategies:
            logger.error("No recovery strategies available")
            return False, None
        
        # Execute recovery
        self.total_recoveries_attempted += 1
        
        recovery_result = await self.executor.execute(
            strategies, failure, node, goal_tree
        )
        
        # Record outcome
        self.planner.record_outcome(recovery_result.strategy_id, recovery_result.success)
        mission_state.recovery_attempts.append(recovery_result)
        
        if recovery_result.success:
            self.total_recoveries_succeeded += 1
            logger.info(f"Recovery succeeded with strategy: {recovery_result.strategy_id}")
        else:
            logger.warning(f"Recovery failed after {recovery_result.attempts_made} attempts")
        
        return recovery_result.success, recovery_result
    
    def _get_alternatives(
        self, 
        node: GoalNode, 
        goal_tree: GoalTree,
    ) -> List[str]:
        """Get alternative actions for a node."""
        alternatives = []
        
        # Get OR siblings
        parent = goal_tree.get_parent(node.id)
        if parent and parent.node_type == GoalNodeType.OR:
            siblings = goal_tree.get_children(parent.id)
            for sibling in siblings:
                if sibling.id != node.id and not sibling.is_terminal:
                    alternatives.append(sibling.id)
        
        return alternatives
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get healing statistics."""
        recovery_rate = 0.0
        if self.total_recoveries_attempted > 0:
            recovery_rate = self.total_recoveries_succeeded / self.total_recoveries_attempted
        
        return {
            "total_failures_detected": self.total_failures_detected,
            "total_recoveries_attempted": self.total_recoveries_attempted,
            "total_recoveries_succeeded": self.total_recoveries_succeeded,
            "recovery_rate": recovery_rate,
            "failure_patterns": len(self.diagnostic.failure_history),
            "strategy_stats": dict(self.planner.strategy_stats),
        }
    
    def register_failure_signature(self, signature: FailureSignature):
        """Register a custom failure signature."""
        self.detector.register_signature(signature)
    
    def register_recovery_strategy(self, strategy: RecoveryStrategy):
        """Register a custom recovery strategy."""
        self.planner.strategy_templates[strategy.id] = strategy
