"""
🌐 Mission Bridge — FastAPI ↔ MissionController Adapter
=========================================================

Batch 2.1: Mission Controller Integration

This module bridges the zenith_cortex MissionController (the agentic brain)
with the FastAPI server in backend/main.py.

DESIGN:
    1. Lazy-initializes a MissionController + ActionBridge pair.
    2. Registers ALL actions from the ActionBridge into the controller.
    3. Exposes async methods that the FastAPI routes call directly.
    4. Translates MissionState into serialisable dicts for the API.
    5. Supports WebSocket progress streaming via configurable callbacks.

FLOW:
    HTTP POST /research  →  MissionBridge.start_mission(query)
        → IntentAnalyzer  → GoalTree  → MCTSPlanner
        → MissionExecutor  → SelfHealing  → StrategicMemory
        → MissionState  →  JSON response

    WebSocket /ws/mission/{id}  →  on_progress / on_action_complete callbacks
        → real-time streaming of MissionState snapshots
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TYPE_CHECKING

import sys
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

logger = logging.getLogger(__name__)


# =============================================================================
# SERIALIZATION HELPERS
# =============================================================================

def _serialize_mission_state(state) -> Dict[str, Any]:
    """
    Convert a MissionState into a JSON-safe dictionary.

    We avoid dataclasses.asdict because certain fields (GoalTree, sets, etc.)
    need custom handling.
    """
    from zenith_cortex.knowledge_grid.agentic_brain.core_types import GoalStatus

    results_summary = {}
    for node_id, result in state.results.items():
        results_summary[node_id] = {
            "action_name": result.action_name,
            "success": result.success,
            "error": result.error,
            "confidence": result.confidence,
            "quality_score": result.quality_score,
            "execution_time_seconds": result.execution_time_seconds,
        }
        # Include truncated result data (avoid huge payloads)
        if result.result is not None:
            res_str = str(result.result)
            results_summary[node_id]["result_preview"] = res_str[:500]

    return {
        "mission_id": state.mission_id,
        "status": state.status.value,
        "progress_percentage": round(state.progress_percentage, 2),

        # Intent summary
        "intent": {
            "raw_input": state.intent.raw_input,
            "intent_type": state.intent.intent_type.value,
            "primary_goal": state.intent.primary_goal,
            "keywords": state.intent.keywords[:20],
            "confidence": round(state.intent.confidence, 3),
        },

        # Goal tree summary
        "goal_tree": {
            "total_nodes": len(state.goal_tree.nodes),
            "leaf_count": state.goal_tree.leaf_count,
            "completion_percentage": round(
                state.goal_tree.completion_percentage, 2
            ),
        },

        # Execution stats
        "completed_nodes": len(state.completed_nodes),
        "failed_nodes": len(state.failed_nodes),
        "api_calls_made": state.api_calls_made,
        "failures_count": len(state.failures),
        "recovery_attempts_count": len(state.recovery_attempts),

        # Timing
        "started_at": state.started_at.isoformat() if state.started_at else None,
        "completed_at": state.completed_at.isoformat() if state.completed_at else None,
        "time_used_seconds": round(state.time_used_seconds, 2),

        # Results
        "results": results_summary,
    }


def _serialize_final_report(state) -> Dict[str, Any]:
    """
    Build a comprehensive final report from a completed mission.
    Includes all gathered results suitable for downstream consumption.
    """
    base = _serialize_mission_state(state)

    # Collect all successful result data
    collected_results = []
    for node_id, result in state.results.items():
        if result.success and result.result is not None:
            collected_results.append({
                "node_id": node_id,
                "action": result.action_name,
                "data": result.result,
                "confidence": result.confidence,
                "quality_score": result.quality_score,
            })

    base["collected_results"] = collected_results
    base["total_results_collected"] = len(collected_results)

    # Include failure summaries for transparency
    failure_summaries = []
    for failure in state.failures:
        failure_summaries.append({
            "node_id": failure.node_id,
            "action": failure.action_name,
            "type": failure.type.value,
            "severity": failure.severity.value,
            "error": failure.error_message,
            "root_cause": failure.root_cause,
        })

    base["failure_details"] = failure_summaries

    return base


# =============================================================================
# MISSION BRIDGE
# =============================================================================

class MissionBridge:
    """
    Bridge between FastAPI and the Cortex MissionController.

    Manages the lifecycle of the MissionController, ActionBridge,
    and in-flight missions.

    Usage:
        bridge = MissionBridge()

        # Start a research mission (returns immediately with mission_id)
        mission_id = await bridge.start_mission(
            "Find latest papers on RLHF fine-tuning",
            progress_callback=ws_broadcast,
        )

        # Poll status
        status = bridge.get_status(mission_id)

        # Get final results
        results = bridge.get_results(mission_id)

        # Cancel
        bridge.cancel(mission_id)
    """

    def __init__(
        self,
        memory_path: Optional[Path] = None,
        max_time_seconds: float = 600.0,
        max_api_calls: int = 200,
        max_concurrent_actions: int = 5,
    ):
        self._controller = None
        self._bridge = None
        self._initialized = False

        # Config overrides
        self._memory_path = memory_path or (
            _PROJECT_ROOT / "data" / "strategic_memory"
        )
        self._max_time = max_time_seconds
        self._max_api_calls = max_api_calls
        self._max_concurrent = max_concurrent_actions

        # Completed mission results (persisted after active_missions eviction)
        self._completed_missions: Dict[str, Dict[str, Any]] = {}

        # Running background tasks
        self._running_tasks: Dict[str, asyncio.Task] = {}

        logger.info("🌐 MissionBridge created — awaiting initialization")

    # =========================================================================
    # LAZY INITIALIZATION
    # =========================================================================

    def _ensure_initialized(self):
        """Lazy-init the controller + action bridge on first use."""
        if self._initialized:
            return

        logger.info("🌐 MissionBridge initializing controller + action bridge...")

        try:
            from zenith_cortex.knowledge_grid.agentic_brain.mission_controller import (
                MissionController,
                MissionConfig,
            )
            from backend.action_bridge import ActionBridge

            # Create config
            config = MissionConfig(
                max_time_seconds=self._max_time,
                max_api_calls=self._max_api_calls,
                max_concurrent_actions=self._max_concurrent,
                auto_heal=True,
            )

            # Create controller
            self._controller = MissionController(
                config=config,
                memory_path=self._memory_path,
            )

            # Wire ALL actions through the bridge
            self._bridge = ActionBridge()
            registered = self._bridge.register_all(self._controller)

            self._initialized = True
            logger.info(
                f"🌐 MissionBridge ready — "
                f"{len(registered)} actions registered: {registered}"
            )

        except Exception as e:
            logger.error(f"❌ MissionBridge initialization failed: {e}")
            raise RuntimeError(
                f"MissionBridge could not initialize: {e}"
            ) from e

    @property
    def controller(self):
        """Access the underlying MissionController (lazy-init)."""
        self._ensure_initialized()
        return self._controller

    @property
    def action_bridge(self):
        """Access the underlying ActionBridge (lazy-init)."""
        self._ensure_initialized()
        return self._bridge

    # =========================================================================
    # MISSION LIFECYCLE
    # =========================================================================

    async def start_mission(
        self,
        query: str,
        progress_callback: Optional[Callable] = None,
        action_callback: Optional[Callable] = None,
        failure_callback: Optional[Callable] = None,
        recovery_callback: Optional[Callable] = None,
        config_overrides: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Start a research mission from a natural-language query.

        The mission runs as a background asyncio task.
        Returns the mission_id immediately.

        Args:
            query: Natural language research request
            progress_callback: Called with (MissionState) on each progress tick
            action_callback: Called with (ExecutionResult) on each action complete
            failure_callback: Called with (Failure) on each failure
            recovery_callback: Called with (RecoveryResult) on each recovery
            config_overrides: Optional dict to override MissionConfig fields

        Returns:
            mission_id string
        """
        self._ensure_initialized()

        from zenith_cortex.knowledge_grid.agentic_brain.mission_controller import (
            MissionConfig,
        )

        # Build per-mission config with callbacks
        config = MissionConfig(
            max_time_seconds=config_overrides.get(
                "max_time_seconds", self._max_time
            ) if config_overrides else self._max_time,
            max_api_calls=config_overrides.get(
                "max_api_calls", self._max_api_calls
            ) if config_overrides else self._max_api_calls,
            max_concurrent_actions=config_overrides.get(
                "max_concurrent_actions", self._max_concurrent
            ) if config_overrides else self._max_concurrent,
            auto_heal=config_overrides.get(
                "auto_heal", True
            ) if config_overrides else True,
            on_progress=progress_callback,
            on_action_complete=action_callback,
            on_failure=failure_callback,
            on_recovery=recovery_callback,
        )

        # Generate a temporary mission_id for tracking
        # (actual mission_id is assigned inside execute_mission from intent)
        import uuid
        tracking_id = str(uuid.uuid4())[:12]

        async def _run():
            try:
                state = await self._controller.execute_mission(
                    request=query,
                    config=config,
                )
                # Store completed results
                self._completed_missions[state.mission_id] = (
                    _serialize_final_report(state)
                )
                # Also store under tracking_id for lookup
                self._completed_missions[tracking_id] = (
                    self._completed_missions[state.mission_id]
                )
                logger.info(
                    f"🌐 Mission {state.mission_id} completed: "
                    f"{state.status.value} "
                    f"({state.progress_percentage:.1f}%)"
                )
                return state
            except Exception as e:
                logger.error(f"❌ Mission {tracking_id} failed: {e}")
                self._completed_missions[tracking_id] = {
                    "mission_id": tracking_id,
                    "status": "failed",
                    "error": str(e),
                    "query": query,
                }
                raise

        # Launch as background task
        task = asyncio.create_task(_run())
        self._running_tasks[tracking_id] = task

        # Cleanup task reference when done
        def _cleanup(fut):
            self._running_tasks.pop(tracking_id, None)
        task.add_done_callback(_cleanup)

        logger.info(
            f"🌐 Mission launched: tracking_id={tracking_id}, "
            f"query='{query[:80]}...'"
        )
        return tracking_id

    def get_status(self, mission_id: str) -> Optional[Dict[str, Any]]:
        """
        Get status of an active or completed mission.

        Checks active missions first, then completed cache.
        """
        self._ensure_initialized()

        # Check active missions on the controller
        status = self._controller.get_mission_status(mission_id)
        if status:
            return status

        # Check completed cache
        if mission_id in self._completed_missions:
            return self._completed_missions[mission_id]

        return None

    def get_results(self, mission_id: str) -> Optional[Dict[str, Any]]:
        """
        Get full results of a completed mission.

        Returns None if mission is still running or not found.
        """
        return self._completed_missions.get(mission_id)

    def cancel(self, mission_id: str) -> bool:
        """
        Cancel a running mission.

        Returns True if cancellation was initiated; False if not found.
        """
        self._ensure_initialized()

        # Try controller-level cancellation
        self._controller.cancel_mission(mission_id)

        # Also cancel the asyncio task if tracking_id matches
        task = self._running_tasks.get(mission_id)
        if task and not task.done():
            task.cancel()
            return True

        return mission_id in self._controller.active_missions

    def list_missions(self) -> Dict[str, Any]:
        """
        List all active and recently completed missions.
        """
        self._ensure_initialized()

        active = []
        for mid, state in self._controller.active_missions.items():
            active.append({
                "mission_id": mid,
                "status": state.status.value,
                "progress": round(state.progress_percentage, 2),
                "intent": state.intent.primary_goal,
                "started_at": (
                    state.started_at.isoformat() if state.started_at else None
                ),
            })

        completed = []
        seen = set()
        for mid, data in self._completed_missions.items():
            # Avoid duplicate entries (tracking_id + mission_id both stored)
            actual_id = data.get("mission_id", mid)
            if actual_id in seen:
                continue
            seen.add(actual_id)
            completed.append({
                "mission_id": actual_id,
                "status": data.get("status", "unknown"),
                "query": data.get("intent", {}).get("raw_input", "")[:100]
                         if isinstance(data.get("intent"), dict) else
                         data.get("query", "")[:100],
            })

        return {
            "active_count": len(active),
            "completed_count": len(completed),
            "active": active,
            "completed": completed[-20:],  # Last 20
        }

    def get_statistics(self) -> Dict[str, Any]:
        """Get controller-level statistics."""
        self._ensure_initialized()
        return self._controller.get_statistics()

    # =========================================================================
    # WEBSOCKET PROGRESS FACTORY
    # =========================================================================

    def make_ws_progress_callback(self, ws_send_func: Callable):
        """
        Create a progress callback that pushes updates via WebSocket.

        Args:
            ws_send_func: Async callable that sends a dict over WebSocket.
                          Signature: async def send(data: dict) -> None

        Returns:
            A sync callback compatible with MissionConfig.on_progress
        """
        def _on_progress(state):
            try:
                data = {
                    "type": "progress",
                    "mission_id": state.mission_id,
                    "status": state.status.value,
                    "progress": round(state.progress_percentage, 2),
                    "completed_nodes": len(state.completed_nodes),
                    "failed_nodes": len(state.failed_nodes),
                    "api_calls": state.api_calls_made,
                    "timestamp": datetime.utcnow().isoformat(),
                }
                # Schedule the async send onto the running loop
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    asyncio.ensure_future(ws_send_func(data))
            except Exception as e:
                logger.warning(f"WebSocket progress send failed: {e}")

        return _on_progress

    def make_ws_action_callback(self, ws_send_func: Callable):
        """Create an action-complete callback for WebSocket streaming."""
        def _on_action(result):
            try:
                data = {
                    "type": "action_complete",
                    "action_name": result.action_name,
                    "success": result.success,
                    "error": result.error,
                    "confidence": result.confidence,
                    "execution_time": result.execution_time_seconds,
                    "timestamp": datetime.utcnow().isoformat(),
                }
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    asyncio.ensure_future(ws_send_func(data))
            except Exception as e:
                logger.warning(f"WebSocket action send failed: {e}")

        return _on_action

    # =========================================================================
    # CLEANUP
    # =========================================================================

    async def shutdown(self):
        """Gracefully shut down all running missions."""
        logger.info("🌐 MissionBridge shutting down...")

        # Cancel all running tasks
        for tid, task in list(self._running_tasks.items()):
            if not task.done():
                task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass

        self._running_tasks.clear()
        logger.info("🌐 MissionBridge shutdown complete")
