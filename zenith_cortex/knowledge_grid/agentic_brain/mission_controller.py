"""
🎮 Mission Controller
=====================

Main orchestration layer for the AgenticBrain.

This module integrates all components:
- Intent analysis
- Goal tree decomposition
- MCTS tactical planning
- Self-healing recovery
- Strategic memory learning

Provides a unified interface for executing autonomous missions.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Coroutine, Dict, List, Optional, Set

from .core_types import (
    MissionIntent,
    MissionState,
    GoalNode,
    GoalTree,
    GoalStatus,
    GoalNodeType,
    ExecutionResult,
    ActionPlan,
    MissionPriority,
    Failure,
    RecoveryResult,
    ActionCallback,
    ProgressCallback,
)
from .intent_analyzer import IntentAnalyzer
from .goal_tree import GoalTreeManager, GoalDecomposer
from .tactical_planner import TacticalPlanner, MCTSConfig
from .self_healing import SelfHealingEngine
from .strategic_memory import StrategicMemory

logger = logging.getLogger(__name__)


# =============================================================================
# MISSION CONFIGURATION
# =============================================================================

@dataclass
class MissionConfig:
    """Configuration for mission execution."""
    # Execution limits
    max_time_seconds: float = 3600.0  # 1 hour default
    max_api_calls: int = 1000
    max_failures: int = 20
    max_recovery_attempts: int = 10
    
    # Parallelism
    max_concurrent_actions: int = 5
    
    # Planning
    mcts_iterations: int = 500
    mcts_time_seconds: float = 10.0
    
    # Self-healing
    auto_heal: bool = True
    
    # Callbacks
    on_progress: Optional[ProgressCallback] = None
    on_action_complete: Optional[Callable[[ExecutionResult], None]] = None
    on_failure: Optional[Callable[[Failure], None]] = None
    on_recovery: Optional[Callable[[RecoveryResult], None]] = None
    
    # Persistence
    checkpoint_interval_seconds: float = 60.0
    checkpoint_path: Optional[Path] = None


# =============================================================================
# ACTION REGISTRY
# =============================================================================

class ActionRegistry:
    """
    Registry of executable actions.
    
    Maps action names to their implementations.
    """
    
    def __init__(self):
        self.actions: Dict[str, ActionCallback] = {}
        self.metadata: Dict[str, Dict[str, Any]] = {}
    
    def register(
        self,
        name: str,
        action: ActionCallback,
        description: str = "",
        estimated_time: float = 10.0,
        success_probability: float = 0.8,
    ):
        """Register an action."""
        self.actions[name] = action
        self.metadata[name] = {
            "description": description,
            "estimated_time": estimated_time,
            "success_probability": success_probability,
        }
        logger.debug(f"Registered action: {name}")
    
    def get(self, name: str) -> Optional[ActionCallback]:
        """Get an action by name."""
        return self.actions.get(name)
    
    def get_metadata(self, name: str) -> Dict[str, Any]:
        """Get action metadata."""
        return self.metadata.get(name, {})
    
    def list_actions(self) -> List[str]:
        """List all registered action names."""
        return list(self.actions.keys())
    
    def has_action(self, name: str) -> bool:
        """Check if an action is registered."""
        return name in self.actions


# =============================================================================
# MISSION EXECUTOR
# =============================================================================

class MissionExecutor:
    """
    Executes goal trees with parallel action support.
    """
    
    def __init__(
        self,
        registry: ActionRegistry,
        max_concurrent: int = 5,
    ):
        self.registry = registry
        self.max_concurrent = max_concurrent
        self.semaphore = asyncio.Semaphore(max_concurrent)
        
        # Execution state
        self.running = False
        self.paused = False
        self.cancelled = False
    
    async def execute_node(
        self,
        node: GoalNode,
        state: MissionState,
    ) -> ExecutionResult:
        """Execute a single node."""
        action_name = node.action_name or "noop"
        action = self.registry.get(action_name)
        
        if not action:
            logger.warning(f"Action not found: {action_name}")
            return ExecutionResult(
                node_id=node.id,
                action_name=action_name,
                success=False,
                error=f"Action not registered: {action_name}",
            )
        
        async with self.semaphore:
            if self.cancelled:
                return ExecutionResult(
                    node_id=node.id,
                    action_name=action_name,
                    success=False,
                    error="Mission cancelled",
                )
            
            # Wait if paused
            while self.paused:
                await asyncio.sleep(0.1)
            
            start_time = time.time()
            
            try:
                # Execute action
                result = await action(action_name, node.action_params)
                result.node_id = node.id
                result.execution_time_seconds = time.time() - start_time
                
                return result
                
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"Action execution error: {e}")
                return ExecutionResult(
                    node_id=node.id,
                    action_name=action_name,
                    success=False,
                    error=str(e),
                    execution_time_seconds=time.time() - start_time,
                )
    
    async def execute_parallel(
        self,
        nodes: List[GoalNode],
        state: MissionState,
    ) -> List[ExecutionResult]:
        """Execute multiple nodes in parallel."""
        tasks = [
            self.execute_node(node, state)
            for node in nodes
        ]
        return await asyncio.gather(*tasks, return_exceptions=True)
    
    def pause(self):
        """Pause execution."""
        self.paused = True
        logger.info("Mission execution paused")
    
    def resume(self):
        """Resume execution."""
        self.paused = False
        logger.info("Mission execution resumed")
    
    def cancel(self):
        """Cancel execution."""
        self.cancelled = True
        logger.info("Mission execution cancelled")


# =============================================================================
# MISSION CONTROLLER
# =============================================================================

class MissionController:
    """
    Main controller for AgenticBrain missions.
    
    Orchestrates the complete mission lifecycle:
    1. Intent analysis
    2. Goal decomposition
    3. Tactical planning
    4. Action execution
    5. Self-healing
    6. Learning
    
    Example usage:
        controller = MissionController()
        
        # Register actions
        controller.register_action("search_arxiv", search_arxiv_impl)
        controller.register_action("download_paper", download_paper_impl)
        
        # Execute mission
        result = await controller.execute_mission(
            "Find recent papers on transformer architectures"
        )
    """
    
    def __init__(
        self,
        config: Optional[MissionConfig] = None,
        memory_path: Optional[Path] = None,
    ):
        self.config = config or MissionConfig()
        
        # Core components
        self.intent_analyzer = IntentAnalyzer()
        self.tree_manager = GoalTreeManager()
        self.tactical_planner = TacticalPlanner(MCTSConfig(
            max_iterations=self.config.mcts_iterations,
            max_time_seconds=self.config.mcts_time_seconds,
        ))
        self.healing_engine = SelfHealingEngine(
            auto_heal=self.config.auto_heal,
        )
        self.strategic_memory = StrategicMemory(
            persistence_path=memory_path,
        )
        
        # Execution components
        self.registry = ActionRegistry()
        self.executor = MissionExecutor(
            registry=self.registry,
            max_concurrent=self.config.max_concurrent_actions,
        )
        
        # Active missions
        self.active_missions: Dict[str, MissionState] = {}
        self.mission_history: List[str] = []
        
        # Statistics
        self.total_missions = 0
        self.successful_missions = 0
    
    # =========================================================================
    # ACTION REGISTRATION
    # =========================================================================
    
    def register_action(
        self,
        name: str,
        action: ActionCallback,
        description: str = "",
        estimated_time: float = 10.0,
        success_probability: float = 0.8,
    ):
        """Register an executable action."""
        self.registry.register(
            name, action, description, 
            estimated_time, success_probability
        )
        
        # Also set as executor for healing engine
        self.healing_engine.executor.action_executor = self._execute_action
    
    async def _execute_action(
        self, 
        action_name: str, 
        params: Dict[str, Any],
    ) -> ExecutionResult:
        """Internal action execution wrapper."""
        action = self.registry.get(action_name)
        if not action:
            return ExecutionResult(
                node_id="",
                action_name=action_name,
                success=False,
                error=f"Action not found: {action_name}",
            )
        
        return await action(action_name, params)
    
    # =========================================================================
    # MISSION EXECUTION
    # =========================================================================
    
    async def execute_mission(
        self,
        request: str,
        config: Optional[MissionConfig] = None,
    ) -> MissionState:
        """
        Execute a mission from natural language request.
        
        Args:
            request: Natural language mission request
            config: Optional config override
            
        Returns:
            Final MissionState
        """
        config = config or self.config
        self.total_missions += 1
        
        logger.info(f"Starting mission: {request[:100]}...")
        
        # Phase 1: Intent Analysis
        intent = self.intent_analyzer.analyze(request)
        logger.info(f"Intent: {intent.intent_type.value}, Goal: {intent.primary_goal}")
        
        # Phase 2: Goal Decomposition
        tree = self.tree_manager.create_tree(intent)
        logger.info(f"Goal tree: {len(tree.nodes)} nodes, {tree.leaf_count} leaves")
        
        # Phase 3: Create Mission State
        state = MissionState(
            mission_id=intent.id,
            intent=intent,
            goal_tree=tree,
            status=GoalStatus.PENDING,
            started_at=datetime.utcnow(),
        )
        self.active_missions[state.mission_id] = state
        
        # Phase 4: Tactical Planning
        initial_plan = self.tactical_planner.create_plan(
            tree,
            {"completed_nodes": []},
        )
        logger.info(f"Initial plan: {len(initial_plan.actions)} actions")
        
        # Phase 5: Execute
        try:
            await self._execute_plan(state, config)
        except asyncio.CancelledError:
            state.status = GoalStatus.CANCELLED
            logger.info("Mission cancelled")
        except Exception as e:
            state.status = GoalStatus.FAILED
            logger.error(f"Mission failed with error: {e}")
        
        # Phase 6: Finalize
        state.completed_at = datetime.utcnow()
        if state.started_at:
            state.time_used_seconds = (
                state.completed_at - state.started_at
            ).total_seconds()
        
        # Update success tracking
        if state.status == GoalStatus.COMPLETED:
            self.successful_missions += 1
        
        # Learn from mission
        self.strategic_memory.record_mission_complete(state)
        
        # Cleanup
        del self.active_missions[state.mission_id]
        self.mission_history.append(state.mission_id)
        
        logger.info(
            f"Mission complete: {state.status.value}, "
            f"{state.progress_percentage:.1f}% completion"
        )
        
        return state
    
    async def _execute_plan(
        self,
        state: MissionState,
        config: MissionConfig,
    ):
        """Execute the mission plan."""
        state.status = GoalStatus.IN_PROGRESS
        tree = state.goal_tree
        start_time = time.time()
        
        while not self._should_stop(state, config, start_time):
            # Get next actions
            executable = tree.get_executable_leaves()
            
            if not executable:
                # Check if complete or stuck
                if self.tree_manager.is_complete(tree.id):
                    state.status = GoalStatus.COMPLETED
                    break
                elif self.tree_manager.is_failed(tree.id):
                    state.status = GoalStatus.FAILED
                    break
                else:
                    # Might be waiting for something
                    await asyncio.sleep(0.1)
                    continue
            
            # Select actions to execute (respect concurrency limit)
            batch = executable[:config.max_concurrent_actions]
            
            # Mark as in progress
            for node in batch:
                self.tree_manager.update_node_status(
                    tree.id, node.id, GoalStatus.IN_PROGRESS
                )
            
            # Execute batch
            results = await self.executor.execute_parallel(batch, state)
            
            # Process results
            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Execution error: {result}")
                    continue
                
                await self._process_result(result, state, config)
            
            # Notify progress
            if config.on_progress:
                config.on_progress(state)
        
        # Final status determination
        if self.tree_manager.is_complete(tree.id):
            state.status = GoalStatus.COMPLETED
        elif state.status not in (GoalStatus.CANCELLED, GoalStatus.FAILED):
            state.status = GoalStatus.FAILED
    
    async def _process_result(
        self,
        result: ExecutionResult,
        state: MissionState,
        config: MissionConfig,
    ):
        """Process an execution result."""
        tree = state.goal_tree
        node = tree.get_node(result.node_id)
        
        if not node:
            return
        
        state.results[result.node_id] = result
        state.api_calls_made += 1
        
        # Callback
        if config.on_action_complete:
            config.on_action_complete(result)
        
        if result.success:
            # Success path
            self.tree_manager.update_node_status(
                tree.id, result.node_id, GoalStatus.COMPLETED,
                result=result.result,
            )
            state.completed_nodes.add(result.node_id)
            
            # Record for learning
            domain = node.action_params.get("source", "unknown")
            self.strategic_memory.record_execution(result, node, domain)
            
        else:
            # Failure path
            node.attempts += 1
            
            # Try self-healing
            success, recovery = await self.healing_engine.process_result(
                result, node, tree, state
            )
            
            if success:
                # Recovery succeeded
                if recovery and recovery.recovered_result:
                    self.tree_manager.update_node_status(
                        tree.id, result.node_id, GoalStatus.COMPLETED,
                        result=recovery.recovered_result,
                    )
                    state.completed_nodes.add(result.node_id)
                
                if config.on_recovery and recovery:
                    config.on_recovery(recovery)
            else:
                # Recovery failed
                if node.can_retry:
                    # Reset for retry
                    self.tree_manager.update_node_status(
                        tree.id, result.node_id, GoalStatus.PENDING,
                    )
                else:
                    # Mark as failed
                    self.tree_manager.update_node_status(
                        tree.id, result.node_id, GoalStatus.FAILED,
                        error=result.error,
                    )
                    state.failed_nodes.add(result.node_id)
                
                if config.on_failure and state.failures:
                    config.on_failure(state.failures[-1])
            
            # Update tactical plan
            new_plan = self.tactical_planner.on_action_complete(result, state)
            if new_plan:
                logger.info(f"Replanned: {len(new_plan.actions)} actions")
    
    def _should_stop(
        self,
        state: MissionState,
        config: MissionConfig,
        start_time: float,
    ) -> bool:
        """Check if mission should stop."""
        # Time limit
        if time.time() - start_time > config.max_time_seconds:
            logger.warning("Mission time limit reached")
            return True
        
        # API call limit
        if state.api_calls_made >= config.max_api_calls:
            logger.warning("Mission API call limit reached")
            return True
        
        # Failure limit
        if len(state.failures) >= config.max_failures:
            logger.warning("Mission failure limit reached")
            return True
        
        # Cancelled
        if self.executor.cancelled:
            return True
        
        return False
    
    # =========================================================================
    # MISSION CONTROL
    # =========================================================================
    
    def pause_mission(self, mission_id: str):
        """Pause a running mission."""
        if mission_id in self.active_missions:
            self.executor.pause()
    
    def resume_mission(self, mission_id: str):
        """Resume a paused mission."""
        if mission_id in self.active_missions:
            self.executor.resume()
    
    def cancel_mission(self, mission_id: str):
        """Cancel a running mission."""
        if mission_id in self.active_missions:
            self.executor.cancel()
    
    def get_mission_status(self, mission_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a mission."""
        if mission_id not in self.active_missions:
            return None
        
        state = self.active_missions[mission_id]
        return {
            "mission_id": mission_id,
            "status": state.status.value,
            "progress": state.progress_percentage,
            "completed_nodes": len(state.completed_nodes),
            "failed_nodes": len(state.failed_nodes),
            "failures": len(state.failures),
            "recoveries": len(state.recovery_attempts),
            "api_calls": state.api_calls_made,
            "time_used": state.time_used_seconds,
        }
    
    def visualize_mission(self, mission_id: str) -> str:
        """Get ASCII visualization of mission tree."""
        if mission_id not in self.active_missions:
            return "Mission not found"
        
        state = self.active_missions[mission_id]
        return self.tree_manager.visualize(state.goal_tree.id)
    
    # =========================================================================
    # STATISTICS & ANALYTICS
    # =========================================================================
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get controller statistics."""
        success_rate = 0.0
        if self.total_missions > 0:
            success_rate = self.successful_missions / self.total_missions
        
        return {
            "total_missions": self.total_missions,
            "successful_missions": self.successful_missions,
            "success_rate": success_rate,
            "active_missions": len(self.active_missions),
            "registered_actions": len(self.registry.list_actions()),
            "healing_stats": self.healing_engine.get_statistics(),
            "planner_stats": self.tactical_planner.get_statistics(),
            "memory_summary": self.strategic_memory.get_analytics_summary(),
        }
    
    def get_domain_rankings(self, domains: List[str]) -> List[Tuple[str, float]]:
        """Get domain reliability rankings."""
        return self.strategic_memory.get_domain_ranking(domains)


# =============================================================================
# FACTORY FUNCTION
# =============================================================================

def create_agentic_brain(
    config: Optional[MissionConfig] = None,
    memory_path: Optional[Path] = None,
) -> MissionController:
    """
    Factory function to create an AgenticBrain instance.
    
    Args:
        config: Optional mission configuration
        memory_path: Path for strategic memory persistence
        
    Returns:
        Configured MissionController
    """
    controller = MissionController(config=config, memory_path=memory_path)
    
    # Register default actions (stubs)
    async def noop_action(name: str, params: Dict) -> ExecutionResult:
        return ExecutionResult(
            node_id="",
            action_name=name,
            success=True,
            result={"status": "noop"},
        )
    
    controller.register_action("noop", noop_action, "No-op action")
    controller.register_action("execute_complex_goal", noop_action, "Execute complex goal")
    
    return controller
