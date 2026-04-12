"""
🩹 Self-Healing Recovery Engine
===============================

Diagnoses and recovers from research mission failures.
Adapted from ZenithOS for RPE.
"""

import logging
import asyncio
from typing import Dict, Any, List, Optional
from enum import Enum

from .core_types import (
    GoalNode,
    GoalStatus,
    FailureType,
)

logger = logging.getLogger(__name__)

class SelfHealingEngine:
    """
    Diagnoses failures and suggests recovery actions.
    """
    
    def __init__(self):
        self.failure_history: List[Dict[str, Any]] = []

    def diagnose(self, node: GoalNode, error: str) -> FailureType:
        """Analyze error string to determine failure type."""
        error_lower = error.lower()
        
        if "rate limit" in error_lower or "429" in error_lower or "too many requests" in error_lower:
            return FailureType.RATE_LIMITED
        elif "timeout" in error_lower or "deadline exceeded" in error_lower:
            return FailureType.TIMEOUT
        elif "connection" in error_lower or "dns" in error_lower or "refused" in error_lower:
            return FailureType.CONNECTION_ERROR
        elif "404" in error_lower or "not found" in error_lower:
            return FailureType.CONTENT_NOT_FOUND
        elif "403" in error_lower or "forbidden" in error_lower or "permission" in error_lower:
            return FailureType.AUTHENTICATION_FAILED
        elif "parse" in error_lower or "xml" in error_lower or "json" in error_lower or "validation" in error_lower:
            return FailureType.PARSING_ERROR
        else:
            return FailureType.UNKNOWN

    async def get_recovery_action(self, node: GoalNode, failure_type: FailureType) -> Optional[Dict[str, Any]]:
        """Suggest a recovery strategy based on failure type."""
        
        if failure_type == FailureType.RATE_LIMITED:
            # Action: Wait and retry with backoff
            wait_time = (node.attempts + 1) * 30 
            logger.info(f"Self-Healing: Rate limit detected for {node.name}. Suggesting {wait_time}s wait.")
            return {
                "action": "wait_and_retry",
                "params": {"seconds": wait_time}
            }
            
        elif failure_type == FailureType.TIMEOUT or failure_type == FailureType.CONNECTION_ERROR:
            # Action: Retry with different params or just wait a bit
            logger.info(f"Self-Healing: Network error for {node.name}. Suggesting retry.")
            return {
                "action": "retry",
                "params": {}
            }

        elif failure_type == FailureType.CONTENT_NOT_FOUND or failure_type == FailureType.PARSING_ERROR:
            # Action: Try alternative source if available in OR node
            logger.info(f"Self-Healing: Data error for {node.name}. Suggesting skip/alternative.")
            return {
                "action": "skip",
                "params": {"reason": "data_error"}
            }

        elif failure_type == FailureType.AUTHENTICATION_FAILED:
            logger.warning(f"Self-Healing: Auth failure for {node.name}. Requires manual check or proxy switch.")
            return {
                "action": "escalate",
                "params": {"reason": "auth_failure"}
            }

        return None
