"""
🧠 Strategic Memory
===================

Long-term learning and pattern recognition for mission optimization.

This module implements:
- Domain reputation tracking
- Success/failure pattern learning
- Semantic deduplication
- Historical performance analytics
- Strategy recommendation based on past outcomes

Enables the AgenticBrain to learn from experience and improve over time.
"""

from __future__ import annotations

import json
import logging
import hashlib
import sqlite3
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import threading

from .core_types import (
    DomainReputation,
    SuccessPattern,
    FailurePattern,
    FailureType,
    IntentType,
    RecoveryAction,
    ExecutionResult,
    MissionState,
    GoalNode,
)

logger = logging.getLogger(__name__)


# =============================================================================
# DOMAIN REPUTATION TRACKER
# =============================================================================

class DomainReputationTracker:
    """
    Tracks reputation scores for domains/sources.
    
    Maintains historical success rates, response times,
    and reliability metrics per domain.
    """
    
    def __init__(self, decay_factor: float = 0.95):
        self.reputations: Dict[str, DomainReputation] = {}
        self.decay_factor = decay_factor  # For exponential moving average
        self._lock = threading.Lock()
    
    def record_request(
        self,
        domain: str,
        success: bool,
        response_time_ms: float,
        relevance_score: float = 0.0,
    ):
        """Record a request outcome for a domain."""
        with self._lock:
            if domain not in self.reputations:
                self.reputations[domain] = DomainReputation(domain=domain)
            
            rep = self.reputations[domain]
            rep.total_requests += 1
            
            if success:
                rep.successful_requests += 1
                rep.consecutive_failures = 0
            else:
                rep.failed_requests += 1
                rep.consecutive_failures += 1
                rep.last_failure = datetime.utcnow()
            
            # Update averages with exponential decay
            alpha = 1 - self.decay_factor
            rep.average_response_time_ms = (
                self.decay_factor * rep.average_response_time_ms +
                alpha * response_time_ms
            )
            
            if relevance_score > 0:
                rep.average_relevance = (
                    self.decay_factor * rep.average_relevance +
                    alpha * relevance_score
                )
    
    def get_reputation(self, domain: str) -> DomainReputation:
        """Get reputation for a domain."""
        with self._lock:
            if domain not in self.reputations:
                return DomainReputation(domain=domain)
            return self.reputations[domain]
    
    def get_ranked_domains(
        self, 
        domains: List[str],
        min_reliability: float = 0.0,
    ) -> List[Tuple[str, float]]:
        """
        Rank domains by reliability score.
        
        Args:
            domains: List of domains to rank
            min_reliability: Minimum reliability threshold
            
        Returns:
            List of (domain, score) tuples, sorted descending
        """
        scored = []
        
        for domain in domains:
            rep = self.get_reputation(domain)
            score = rep.reliability_score
            
            if score >= min_reliability:
                scored.append((domain, score))
        
        return sorted(scored, key=lambda x: -x[1])
    
    def is_healthy(self, domain: str, max_consecutive_failures: int = 5) -> bool:
        """Check if a domain is healthy for use."""
        rep = self.get_reputation(domain)
        return rep.consecutive_failures < max_consecutive_failures
    
    def get_backoff_time(self, domain: str) -> float:
        """Get recommended backoff time for a domain in seconds."""
        rep = self.get_reputation(domain)
        
        if rep.consecutive_failures == 0:
            return 0.0
        
        # Exponential backoff based on failures
        base_delay = 1.0
        return min(base_delay * (2 ** rep.consecutive_failures), 300.0)
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary."""
        return {
            domain: {
                "total_requests": rep.total_requests,
                "successful_requests": rep.successful_requests,
                "failed_requests": rep.failed_requests,
                "average_relevance": rep.average_relevance,
                "average_response_time_ms": rep.average_response_time_ms,
                "consecutive_failures": rep.consecutive_failures,
                "success_rate": rep.success_rate,
                "reliability_score": rep.reliability_score,
            }
            for domain, rep in self.reputations.items()
        }


# =============================================================================
# SUCCESS PATTERN LEARNER
# =============================================================================

class SuccessPatternLearner:
    """
    Learns and recognizes patterns of successful missions.
    
    Identifies what strategies, sources, and approaches work
    for different types of intents and objectives.
    """
    
    def __init__(self, similarity_threshold: float = 0.7):
        self.patterns: Dict[str, SuccessPattern] = {}
        self.similarity_threshold = similarity_threshold
        self._lock = threading.Lock()
    
    def record_success(
        self,
        intent_type: IntentType,
        objective_pattern: str,
        sources_used: List[str],
        strategy_used: str,
        completion_time: float,
        decomposition_template: Optional[str] = None,
    ):
        """Record a successful mission pattern."""
        pattern_key = self._create_pattern_key(intent_type, objective_pattern)
        
        with self._lock:
            if pattern_key in self.patterns:
                pattern = self.patterns[pattern_key]
                pattern.times_used += 1
                pattern.times_succeeded += 1
                
                # Update rolling average
                n = pattern.times_succeeded
                pattern.average_completion_time = (
                    (pattern.average_completion_time * (n - 1) + completion_time) / n
                )
                
                # Merge sources
                for source in sources_used:
                    if source not in pattern.recommended_sources:
                        pattern.recommended_sources.append(source)
            else:
                self.patterns[pattern_key] = SuccessPattern(
                    intent_type=intent_type,
                    objective_pattern=objective_pattern,
                    recommended_sources=sources_used,
                    recommended_strategy=strategy_used,
                    decomposition_template=decomposition_template,
                    times_used=1,
                    times_succeeded=1,
                    average_completion_time=completion_time,
                )
    
    def record_failure(
        self,
        intent_type: IntentType,
        objective_pattern: str,
    ):
        """Record a failed mission attempt."""
        pattern_key = self._create_pattern_key(intent_type, objective_pattern)
        
        with self._lock:
            if pattern_key in self.patterns:
                self.patterns[pattern_key].times_used += 1
    
    def find_matching_pattern(
        self,
        intent_type: IntentType,
        objective: str,
    ) -> Optional[SuccessPattern]:
        """
        Find a matching success pattern for an objective.
        
        Args:
            intent_type: The intent type
            objective: The objective string
            
        Returns:
            Matching SuccessPattern or None
        """
        best_match = None
        best_score = 0.0
        
        with self._lock:
            for pattern in self.patterns.values():
                if pattern.intent_type != intent_type:
                    continue
                
                similarity = self._compute_similarity(
                    objective.lower(),
                    pattern.objective_pattern.lower()
                )
                
                if similarity >= self.similarity_threshold and similarity > best_score:
                    # Weight by success rate
                    weighted_score = similarity * pattern.success_rate
                    if weighted_score > best_score:
                        best_score = weighted_score
                        best_match = pattern
        
        return best_match
    
    def get_recommended_sources(
        self,
        intent_type: IntentType,
        objective: str,
    ) -> List[str]:
        """Get recommended sources based on past success."""
        pattern = self.find_matching_pattern(intent_type, objective)
        if pattern:
            return pattern.recommended_sources
        return []
    
    def _create_pattern_key(
        self, 
        intent_type: IntentType, 
        objective_pattern: str,
    ) -> str:
        """Create a unique key for a pattern."""
        normalized = objective_pattern.lower().strip()
        return f"{intent_type.value}:{normalized}"
    
    def _compute_similarity(self, s1: str, s2: str) -> float:
        """Compute similarity between two strings."""
        # Simple Jaccard similarity on words
        words1 = set(s1.split())
        words2 = set(s2.split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = len(words1 & words2)
        union = len(words1 | words2)
        
        return intersection / union if union > 0 else 0.0
    
    def get_top_patterns(
        self, 
        intent_type: Optional[IntentType] = None,
        n: int = 10,
    ) -> List[SuccessPattern]:
        """Get top performing patterns."""
        with self._lock:
            patterns = list(self.patterns.values())
            
            if intent_type:
                patterns = [p for p in patterns if p.intent_type == intent_type]
            
            # Sort by success rate then by usage count
            patterns.sort(key=lambda p: (p.success_rate, p.times_used), reverse=True)
            
            return patterns[:n]


# =============================================================================
# FAILURE PATTERN LEARNER
# =============================================================================

class FailurePatternLearner:
    """
    Learns and recognizes patterns of failures.
    
    Helps avoid repeating the same mistakes and identifies
    when certain approaches are likely to fail.
    """
    
    def __init__(self):
        self.patterns: Dict[str, FailurePattern] = {}
        self._lock = threading.Lock()
    
    def record_failure(
        self,
        failure_type: FailureType,
        action: str,
        domain: str,
        conditions: Dict[str, Any],
        recovery_action: Optional[RecoveryAction] = None,
        recovered: bool = False,
    ):
        """Record a failure occurrence."""
        pattern_key = f"{failure_type.value}:{action}:{domain}"
        
        with self._lock:
            if pattern_key in self.patterns:
                pattern = self.patterns[pattern_key]
                pattern.occurrences += 1
                
                if recovered:
                    pattern.recoveries += 1
                    if recovery_action:
                        pattern.best_recovery_strategy_id = recovery_action.value
            else:
                pattern = FailurePattern(
                    failure_type=failure_type,
                    conditions=conditions,
                    trigger_actions=[action],
                    trigger_domains=[domain],
                    occurrences=1,
                    recoveries=1 if recovered else 0,
                )
                if recovery_action and recovered:
                    pattern.best_recovery_strategy_id = recovery_action.value
                
                self.patterns[pattern_key] = pattern
    
    def predict_failure_risk(
        self,
        action: str,
        domain: str,
        conditions: Dict[str, Any],
    ) -> Tuple[float, Optional[FailureType]]:
        """
        Predict failure risk for an action.
        
        Args:
            action: The action to perform
            domain: The target domain
            conditions: Current conditions
            
        Returns:
            Tuple of (risk_score, likely_failure_type)
        """
        max_risk = 0.0
        likely_type = None
        
        with self._lock:
            for pattern in self.patterns.values():
                # Check if action and domain match
                if action in pattern.trigger_actions or domain in pattern.trigger_domains:
                    # Calculate risk based on occurrence frequency and recovery rate
                    base_risk = min(pattern.occurrences / 10.0, 1.0)  # Cap at 1.0
                    adjusted_risk = base_risk * (1 - pattern.recovery_rate)
                    
                    if adjusted_risk > max_risk:
                        max_risk = adjusted_risk
                        likely_type = pattern.failure_type
        
        return max_risk, likely_type
    
    def get_best_recovery(
        self,
        failure_type: FailureType,
        action: str,
        domain: str,
    ) -> Optional[str]:
        """Get the best recovery strategy ID for a failure scenario."""
        pattern_key = f"{failure_type.value}:{action}:{domain}"
        
        with self._lock:
            if pattern_key in self.patterns:
                return self.patterns[pattern_key].best_recovery_strategy_id
        
        return None
    
    def get_avoidance_recommendations(
        self,
        action: str,
        domain: str,
    ) -> List[str]:
        """Get recommendations to avoid failures."""
        recommendations = []
        
        with self._lock:
            for pattern in self.patterns.values():
                if action in pattern.trigger_actions or domain in pattern.trigger_domains:
                    if pattern.avoidance_strategy:
                        recommendations.append(pattern.avoidance_strategy)
                    
                    # Generate recommendations based on failure type
                    if pattern.failure_type == FailureType.RATE_LIMITED:
                        recommendations.append(f"Add delay before accessing {domain}")
                    elif pattern.failure_type == FailureType.TIMEOUT:
                        recommendations.append(f"Use smaller batch size for {action}")
        
        return list(set(recommendations))


# =============================================================================
# SEMANTIC DEDUPLICATION
# =============================================================================

class SemanticDeduplicator:
    """
    Detects and prevents duplicate content acquisition.
    
    Uses content hashing and semantic similarity to identify
    duplicates across different sources.
    """
    
    def __init__(self, similarity_threshold: float = 0.85):
        self.seen_hashes: Set[str] = set()
        self.content_fingerprints: Dict[str, Dict[str, Any]] = {}
        self.similarity_threshold = similarity_threshold
        self._lock = threading.Lock()
    
    def compute_hash(self, content: str) -> str:
        """Compute content hash."""
        normalized = content.lower().strip()
        return hashlib.sha256(normalized.encode()).hexdigest()[:16]
    
    def compute_fingerprint(self, text: str) -> Dict[str, Any]:
        """
        Compute semantic fingerprint for text.
        
        Uses simple features for fast comparison.
        """
        words = text.lower().split()
        word_set = set(words)
        
        return {
            "word_count": len(words),
            "unique_words": len(word_set),
            "sample_words": list(word_set)[:50],  # First 50 unique words
            "hash": self.compute_hash(text),
        }
    
    def is_duplicate(
        self,
        content: str,
        identifier: str,
    ) -> Tuple[bool, Optional[str]]:
        """
        Check if content is a duplicate.
        
        Args:
            content: The content to check
            identifier: Unique identifier (URL, paper ID, etc.)
            
        Returns:
            Tuple of (is_duplicate, original_identifier)
        """
        content_hash = self.compute_hash(content)
        
        with self._lock:
            # Exact hash match
            if content_hash in self.seen_hashes:
                # Find original
                for orig_id, fp in self.content_fingerprints.items():
                    if fp.get("hash") == content_hash:
                        return True, orig_id
                return True, None
            
            # Semantic similarity check
            new_fp = self.compute_fingerprint(content)
            
            for orig_id, orig_fp in self.content_fingerprints.items():
                similarity = self._compute_fingerprint_similarity(new_fp, orig_fp)
                if similarity >= self.similarity_threshold:
                    return True, orig_id
            
            # Not a duplicate - register it
            self.seen_hashes.add(content_hash)
            self.content_fingerprints[identifier] = new_fp
            
            return False, None
    
    def _compute_fingerprint_similarity(
        self, 
        fp1: Dict[str, Any], 
        fp2: Dict[str, Any],
    ) -> float:
        """Compute similarity between fingerprints."""
        # Same hash = identical
        if fp1.get("hash") == fp2.get("hash"):
            return 1.0
        
        # Word overlap
        words1 = set(fp1.get("sample_words", []))
        words2 = set(fp2.get("sample_words", []))
        
        if not words1 or not words2:
            return 0.0
        
        intersection = len(words1 & words2)
        union = len(words1 | words2)
        jaccard = intersection / union if union > 0 else 0.0
        
        # Length similarity
        len1 = fp1.get("word_count", 0)
        len2 = fp2.get("word_count", 0)
        length_sim = 1 - abs(len1 - len2) / max(len1, len2, 1)
        
        return 0.7 * jaccard + 0.3 * length_sim
    
    def register_content(self, content: str, identifier: str):
        """Register content without duplicate check."""
        content_hash = self.compute_hash(content)
        fp = self.compute_fingerprint(content)
        
        with self._lock:
            self.seen_hashes.add(content_hash)
            self.content_fingerprints[identifier] = fp
    
    def clear(self):
        """Clear all stored fingerprints."""
        with self._lock:
            self.seen_hashes.clear()
            self.content_fingerprints.clear()
    
    def get_stats(self) -> Dict[str, int]:
        """Get deduplication statistics."""
        with self._lock:
            return {
                "unique_hashes": len(self.seen_hashes),
                "registered_items": len(self.content_fingerprints),
            }


# =============================================================================
# MISSION ANALYTICS
# =============================================================================

@dataclass
class MissionAnalytics:
    """Analytics for a completed mission."""
    mission_id: str
    intent_type: IntentType
    
    # Timing
    started_at: datetime
    completed_at: datetime
    total_duration_seconds: float
    
    # Success metrics
    success: bool
    completion_percentage: float
    goals_completed: int
    goals_failed: int
    
    # Recovery metrics
    failures_detected: int
    recoveries_attempted: int
    recoveries_succeeded: int
    
    # Resource usage
    api_calls_made: int
    sources_used: List[str] = field(default_factory=list)
    
    # Quality
    average_relevance: float = 0.0
    results_count: int = 0


class AnalyticsEngine:
    """
    Collects and analyzes mission performance data.
    """
    
    def __init__(self, max_history: int = 1000):
        self.history: List[MissionAnalytics] = []
        self.max_history = max_history
        self._lock = threading.Lock()
    
    def record_mission(self, state: MissionState, completed_at: datetime):
        """Record completed mission analytics."""
        started_at = state.started_at or completed_at
        
        analytics = MissionAnalytics(
            mission_id=state.mission_id,
            intent_type=state.intent.intent_type,
            started_at=started_at,
            completed_at=completed_at,
            total_duration_seconds=state.time_used_seconds,
            success=state.status.value == "completed",
            completion_percentage=state.progress_percentage,
            goals_completed=len(state.completed_nodes),
            goals_failed=len(state.failed_nodes),
            failures_detected=len(state.failures),
            recoveries_attempted=len(state.recovery_attempts),
            recoveries_succeeded=sum(1 for r in state.recovery_attempts if r.success),
            api_calls_made=state.api_calls_made,
            results_count=len(state.results),
        )
        
        with self._lock:
            self.history.append(analytics)
            
            # Trim history
            if len(self.history) > self.max_history:
                self.history = self.history[-self.max_history:]
    
    def get_summary(
        self, 
        intent_type: Optional[IntentType] = None,
        days: int = 30,
    ) -> Dict[str, Any]:
        """Get summary statistics."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        with self._lock:
            relevant = [
                a for a in self.history
                if a.started_at >= cutoff and
                (intent_type is None or a.intent_type == intent_type)
            ]
        
        if not relevant:
            return {"mission_count": 0}
        
        successful = [a for a in relevant if a.success]
        
        return {
            "mission_count": len(relevant),
            "success_rate": len(successful) / len(relevant),
            "average_duration_seconds": sum(a.total_duration_seconds for a in relevant) / len(relevant),
            "average_completion_percentage": sum(a.completion_percentage for a in relevant) / len(relevant),
            "total_failures": sum(a.failures_detected for a in relevant),
            "total_recoveries": sum(a.recoveries_succeeded for a in relevant),
            "recovery_rate": (
                sum(a.recoveries_succeeded for a in relevant) /
                max(sum(a.recoveries_attempted for a in relevant), 1)
            ),
            "total_api_calls": sum(a.api_calls_made for a in relevant),
        }
    
    def get_performance_trend(
        self,
        metric: str = "success_rate",
        window_days: int = 7,
        periods: int = 4,
    ) -> List[Dict[str, Any]]:
        """Get performance trend over time."""
        trend = []
        now = datetime.utcnow()
        
        for i in range(periods):
            start = now - timedelta(days=window_days * (i + 1))
            end = now - timedelta(days=window_days * i)
            
            with self._lock:
                window_data = [
                    a for a in self.history
                    if start <= a.started_at < end
                ]
            
            if not window_data:
                value = 0.0
            elif metric == "success_rate":
                value = sum(1 for a in window_data if a.success) / len(window_data)
            elif metric == "average_duration":
                value = sum(a.total_duration_seconds for a in window_data) / len(window_data)
            else:
                value = 0.0
            
            trend.append({
                "period_start": start.isoformat(),
                "period_end": end.isoformat(),
                "value": value,
                "count": len(window_data),
            })
        
        return list(reversed(trend))


# =============================================================================
# STRATEGIC MEMORY (INTEGRATED WITH SF-CYCLE & VECTOR STORE)
# =============================================================================

class StrategicMemory:
    """
    Complete strategic memory system with SF-Cycle integration.
    
    Integrates all learning components to provide:
    - Domain reputation tracking
    - Success/failure pattern learning  
    - Semantic deduplication
    - Performance analytics
    - SF-Cycle bridge for auto-synthesis
    - Vector store integration for Context Fabric
    """
    
    def __init__(
        self,
        persistence_path: Optional[Path] = None,
        auto_save: bool = True,
        vector_store: Optional[Any] = None,
        synthesis_output_dir: Optional[Path] = None,
        enable_auto_synthesis: bool = True,
    ):
        self.domain_tracker = DomainReputationTracker()
        self.success_learner = SuccessPatternLearner()
        self.failure_learner = FailurePatternLearner()
        self.deduplicator = SemanticDeduplicator()
        self.analytics = AnalyticsEngine()
        
        self.persistence_path = persistence_path
        self.auto_save = auto_save
        
        # SF-Cycle Integration (lazy import to avoid circular deps)
        self._sf_bridge = None
        self._vector_store = vector_store
        self._synthesis_output_dir = synthesis_output_dir
        self._enable_auto_synthesis = enable_auto_synthesis
        
        # Pattern discovery tracking
        self.discovered_patterns: Dict[str, Dict[str, Any]] = {}
        
        # Load persisted state if available
        if persistence_path and persistence_path.exists():
            self._load_state()
    
    def record_execution(
        self,
        result: ExecutionResult,
        node: GoalNode,
        domain: Optional[str] = None,
    ):
        """Record an execution result for learning."""
        domain = domain or node.action_params.get("source", "unknown")
        
        # Update domain reputation
        self.domain_tracker.record_request(
            domain=domain,
            success=result.success,
            response_time_ms=result.execution_time_seconds * 1000,
            relevance_score=result.quality_score,
        )
    
    def record_mission_complete(self, state: MissionState):
        """Record mission completion for analytics."""
        self.analytics.record_mission(state, datetime.utcnow())
        
        # Learn from success/failure
        if state.status.value == "completed":
            sources = list(set(
                state.goal_tree.nodes[nid].action_params.get("source", "")
                for nid in state.completed_nodes
            ))
            
            self.success_learner.record_success(
                intent_type=state.intent.intent_type,
                objective_pattern=state.intent.primary_goal,
                sources_used=sources,
                strategy_used="default",
                completion_time=state.time_used_seconds,
            )
        else:
            self.success_learner.record_failure(
                intent_type=state.intent.intent_type,
                objective_pattern=state.intent.primary_goal,
            )
        
        # Auto-save
        if self.auto_save and self.persistence_path:
            self._save_state()
    
    def record_failure(
        self,
        failure_type: FailureType,
        action: str,
        domain: str,
        conditions: Dict[str, Any],
        recovery_action: Optional[RecoveryAction] = None,
        recovered: bool = False,
    ):
        """Record a failure for learning."""
        self.failure_learner.record_failure(
            failure_type=failure_type,
            action=action,
            domain=domain,
            conditions=conditions,
            recovery_action=recovery_action,
            recovered=recovered,
        )
    
    def get_domain_ranking(
        self, 
        domains: List[str],
    ) -> List[Tuple[str, float]]:
        """Get domains ranked by reliability."""
        return self.domain_tracker.get_ranked_domains(domains)
    
    def get_recommended_sources(
        self,
        intent_type: IntentType,
        objective: str,
    ) -> List[str]:
        """Get recommended sources based on past success."""
        return self.success_learner.get_recommended_sources(intent_type, objective)
    
    def check_duplicate(
        self,
        content: str,
        identifier: str,
    ) -> Tuple[bool, Optional[str]]:
        """Check for duplicate content."""
        return self.deduplicator.is_duplicate(content, identifier)
    
    def predict_risk(
        self,
        action: str,
        domain: str,
        conditions: Optional[Dict[str, Any]] = None,
    ) -> Tuple[float, Optional[FailureType]]:
        """Predict failure risk for an action."""
        return self.failure_learner.predict_failure_risk(
            action, domain, conditions or {}
        )
    
    def get_analytics_summary(
        self,
        intent_type: Optional[IntentType] = None,
        days: int = 30,
    ) -> Dict[str, Any]:
        """Get analytics summary."""
        return self.analytics.get_summary(intent_type, days)
    
    def get_full_state(self) -> Dict[str, Any]:
        """Get complete memory state for serialization."""
        return {
            "domain_reputations": self.domain_tracker.to_dict(),
            "success_patterns": {
                k: {
                    "intent_type": p.intent_type.value,
                    "objective_pattern": p.objective_pattern,
                    "recommended_sources": p.recommended_sources,
                    "recommended_strategy": p.recommended_strategy,
                    "times_used": p.times_used,
                    "times_succeeded": p.times_succeeded,
                    "average_completion_time": p.average_completion_time,
                }
                for k, p in self.success_learner.patterns.items()
            },
            "deduplication_stats": self.deduplicator.get_stats(),
            "analytics_summary": self.analytics.get_summary(),
        }
    
    def _save_state(self):
        """Save state to persistence path."""
        if not self.persistence_path:
            return
        
        try:
            state = self.get_full_state()
            self.persistence_path.write_text(json.dumps(state, indent=2, default=str))
            logger.debug(f"Strategic memory saved to {self.persistence_path}")
        except Exception as e:
            logger.error(f"Failed to save strategic memory: {e}")
    
    def _load_state(self):
        """Load state from persistence path."""
        if not self.persistence_path or not self.persistence_path.exists():
            return
        
        try:
            state = json.loads(self.persistence_path.read_text())
            
            # Restore domain reputations
            for domain, data in state.get("domain_reputations", {}).items():
                rep = DomainReputation(domain=domain)
                rep.total_requests = data.get("total_requests", 0)
                rep.successful_requests = data.get("successful_requests", 0)
                rep.failed_requests = data.get("failed_requests", 0)
                rep.average_relevance = data.get("average_relevance", 0.0)
                rep.average_response_time_ms = data.get("average_response_time_ms", 0.0)
                self.domain_tracker.reputations[domain] = rep
            
            logger.info(f"Strategic memory loaded from {self.persistence_path}")
        except Exception as e:
            logger.error(f"Failed to load strategic memory: {e}")
    
    # =========================================================================
    # SF-CYCLE INTEGRATION
    # =========================================================================
    
    @property
    def sf_bridge(self):
        """Lazy-load SF-Cycle bridge to avoid circular imports."""
        if self._sf_bridge is None:
            try:
                from .sf_cycle_bridge import SFCycleBridge
                self._sf_bridge = SFCycleBridge(
                    vector_store=self._vector_store,
                    synthesis_output_dir=self._synthesis_output_dir,
                    auto_trigger=self._enable_auto_synthesis,
                )
            except ImportError:
                logger.warning("SF-Cycle bridge not available")
                return None
        return self._sf_bridge
    
    def record_pattern_discovery(
        self,
        pattern_name: str,
        pattern_type: str,
        description: str,
        sources: List[str],
        urls: List[str],
        extracted_data: Dict[str, Any],
        success_rate: float = 0.5,
        avg_time_seconds: float = 60.0,
        quality_score: float = 0.5,
        usage_count: int = 1,
    ) -> Optional[Any]:
        """
        Record a discovered pattern and potentially trigger SF-Cycle synthesis.
        
        This is the main entry point for pattern discovery from research missions.
        When high-utility patterns are detected, they're automatically converted
        to Feature Specifications and queued for synthesis.
        
        Args:
            pattern_name: Name of the discovered pattern
            pattern_type: Type (technique, architecture, api_pattern, etc.)
            description: Description of what was discovered
            sources: Source domains
            urls: Source URLs
            extracted_data: Any extracted code, concepts, etc.
            success_rate: How successful this pattern has been
            avg_time_seconds: Average time to apply
            quality_score: Quality of results
            usage_count: How many times observed
            
        Returns:
            FeatureSpec if synthesis was triggered, None otherwise
        """
        # Track locally
        pattern_key = f"{pattern_type}:{pattern_name}"
        if pattern_key not in self.discovered_patterns:
            self.discovered_patterns[pattern_key] = {
                "name": pattern_name,
                "type": pattern_type,
                "description": description,
                "sources": sources,
                "urls": urls,
                "occurrences": 0,
                "first_seen": datetime.utcnow().isoformat(),
            }
        
        self.discovered_patterns[pattern_key]["occurrences"] += 1
        self.discovered_patterns[pattern_key]["last_seen"] = datetime.utcnow().isoformat()
        
        # Forward to SF-Cycle bridge if available
        if self.sf_bridge:
            return self.sf_bridge.record_discovery(
                pattern_name=pattern_name,
                pattern_type=pattern_type,
                description=description,
                sources=sources,
                urls=urls,
                extracted_data=extracted_data,
                utility_factors={
                    "success_rate": success_rate,
                    "avg_time_seconds": avg_time_seconds,
                    "quality_score": quality_score,
                    "usage_count": usage_count,
                    "novelty_score": 0.5,  # TODO: Compute from deduplicator
                },
            )
        
        return None
    
    def search_patterns(
        self,
        query: str,
        n_results: int = 10,
        category: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for similar patterns in vector store.
        
        Uses semantic search via Context Fabric vector store.
        """
        if self.sf_bridge:
            return self.sf_bridge.search_patterns(query, n_results)
        
        # Fallback to local pattern search
        results = []
        query_lower = query.lower()
        for key, pattern in self.discovered_patterns.items():
            if (query_lower in pattern["name"].lower() or 
                query_lower in pattern["description"].lower()):
                results.append(pattern)
        
        return results[:n_results]
    
    def get_synthesis_queue(self) -> List[Any]:
        """Get patterns queued for SF-Cycle synthesis."""
        if self.sf_bridge:
            return self.sf_bridge.get_synthesis_queue()
        return []
    
    def compute_utility_score(
        self,
        success_rate: float,
        avg_time_seconds: float,
        quality_score: float,
        usage_count: int,
    ) -> float:
        """
        Compute utility score for a pattern/strategy.
        
        Uses multi-dimensional scoring:
        - Success rate (30%)
        - Efficiency (15%) 
        - Quality (25%)
        - Novelty (15%)
        - Confidence (15%)
        """
        if self.sf_bridge:
            from .sf_cycle_bridge import UtilityScore
            score = UtilityScore.compute(
                success_rate=success_rate,
                avg_time_seconds=avg_time_seconds,
                quality_score=quality_score,
                usage_count=usage_count,
            )
            return score.overall
        
        # Simple fallback computation
        efficiency = min(60.0 / max(avg_time_seconds, 1.0), 2.0) / 2.0
        confidence = min(usage_count / 20.0, 1.0)
        return (success_rate * 0.4 + efficiency * 0.2 + 
                quality_score * 0.25 + confidence * 0.15)
    
    def get_discovery_stats(self) -> Dict[str, Any]:
        """Get pattern discovery statistics."""
        stats = {
            "total_patterns": len(self.discovered_patterns),
            "by_type": {},
        }
        
        for key, pattern in self.discovered_patterns.items():
            ptype = pattern.get("type", "unknown")
            stats["by_type"][ptype] = stats["by_type"].get(ptype, 0) + 1
        
        if self.sf_bridge:
            stats["sf_cycle"] = self.sf_bridge.get_statistics()
        
        return stats

