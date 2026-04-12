"""
🎯 Tactical Planner (MCTS-Based)
================================

Monte Carlo Tree Search for dynamic action selection and replanning.

This module implements:
- MCTS search with UCB1 selection
- Simulation-based value estimation
- Dynamic replanning on failure
- Action sequence optimization

Based on:
- AlphaZero (Silver et al., 2017)
- Reflective MCTS (R-MCTS, 2024)
- Tree of Thoughts (Wei et al., 2023)
"""

from __future__ import annotations

import logging
import math
import random
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, TypeVar

from .core_types import (
    GoalNode,
    GoalNodeType,
    GoalStatus,
    GoalTree,
    MCTSNode,
    MCTSTree,
    ActionPlan,
    ExecutionResult,
    MissionState,
)

logger = logging.getLogger(__name__)

T = TypeVar('T')


# =============================================================================
# SIMULATION POLICIES
# =============================================================================

class SimulationPolicy(ABC):
    """
    Abstract base class for MCTS rollout policies.
    
    Defines how to simulate execution from a state to estimate value.
    """
    
    @abstractmethod
    def simulate(
        self, 
        state: Dict[str, Any], 
        goal_tree: GoalTree,
        max_steps: int = 100,
    ) -> float:
        """
        Simulate from state to terminal, return estimated reward.
        
        Args:
            state: Current state representation
            goal_tree: The goal tree being executed
            max_steps: Maximum simulation steps
            
        Returns:
            Estimated reward (0.0 to 1.0)
        """
        pass


class RandomRolloutPolicy(SimulationPolicy):
    """Random action selection during rollout."""
    
    def __init__(self, success_probabilities: Optional[Dict[str, float]] = None):
        self.success_probs = success_probabilities or {}
    
    def simulate(
        self, 
        state: Dict[str, Any], 
        goal_tree: GoalTree,
        max_steps: int = 100,
    ) -> float:
        """Simulate with random outcomes based on success probabilities."""
        completed_goals = set(state.get("completed_nodes", []))
        pending_leaves = [
            node for node in goal_tree.nodes.values()
            if node.is_leaf and node.id not in completed_goals
        ]
        
        if not pending_leaves:
            return 1.0  # All done
        
        total_reward = 0.0
        steps = 0
        
        for node in pending_leaves[:max_steps]:
            steps += 1
            # Use stored success probability or node's estimate
            prob = self.success_probs.get(
                node.action_name or "",
                node.success_probability
            )
            if random.random() < prob:
                total_reward += node.priority
                completed_goals.add(node.id)
        
        # Normalize by total possible reward
        max_reward = sum(n.priority for n in pending_leaves)
        return total_reward / max(max_reward, 1.0)


class HeuristicRolloutPolicy(SimulationPolicy):
    """Heuristic-guided rollout using domain knowledge."""
    
    def __init__(
        self, 
        domain_reputation: Optional[Dict[str, float]] = None,
        action_success_history: Optional[Dict[str, Tuple[int, int]]] = None,
    ):
        self.domain_rep = domain_reputation or {}
        self.action_history = action_success_history or {}
    
    def simulate(
        self, 
        state: Dict[str, Any], 
        goal_tree: GoalTree,
        max_steps: int = 100,
    ) -> float:
        """Simulate using historical success rates and domain reputation."""
        completed = set(state.get("completed_nodes", []))
        pending = [n for n in goal_tree.nodes.values() 
                   if n.is_leaf and n.id not in completed]
        
        if not pending:
            return 1.0
        
        # Sort by expected value (priority * success_prob)
        def expected_value(node: GoalNode) -> float:
            action = node.action_name or ""
            if action in self.action_history:
                success, total = self.action_history[action]
                prob = success / max(total, 1)
            else:
                prob = node.success_probability
            
            # Adjust by domain reputation
            domain = node.action_params.get("source", "")
            rep = self.domain_rep.get(domain, 0.5)
            
            return node.priority * prob * rep
        
        pending.sort(key=expected_value, reverse=True)
        
        total_reward = 0.0
        for node in pending[:max_steps]:
            ev = expected_value(node)
            if random.random() < ev / node.priority:
                total_reward += node.priority
        
        max_reward = sum(n.priority for n in pending[:max_steps])
        return total_reward / max(max_reward, 1.0)


class NeuralRolloutPolicy(SimulationPolicy):
    """
    Neural network guided rollout.
    
    Placeholder for future integration with learned value functions.
    """
    
    def __init__(self, value_network: Optional[Callable] = None):
        self.value_network = value_network
    
    def simulate(
        self, 
        state: Dict[str, Any], 
        goal_tree: GoalTree,
        max_steps: int = 100,
    ) -> float:
        """Use neural network to estimate state value directly."""
        if self.value_network:
            # Future: pass state embedding to network
            return self.value_network(state)
        
        # Fallback to heuristic
        completed = len(state.get("completed_nodes", []))
        total = sum(1 for n in goal_tree.nodes.values() if n.is_leaf)
        return completed / max(total, 1)


# =============================================================================
# SELECTION STRATEGIES
# =============================================================================

class SelectionStrategy(ABC):
    """Base class for MCTS node selection strategies."""
    
    @abstractmethod
    def select(
        self, 
        node: MCTSNode, 
        children: List[MCTSNode],
    ) -> MCTSNode:
        """Select the best child node."""
        pass


class UCB1Selection(SelectionStrategy):
    """Upper Confidence Bound 1 selection."""
    
    def __init__(self, exploration_constant: float = 1.414):
        self.c = exploration_constant
    
    def select(
        self, 
        parent: MCTSNode, 
        children: List[MCTSNode],
    ) -> MCTSNode:
        """Select child with highest UCB1 score."""
        if not children:
            raise ValueError("No children to select from")
        
        return max(children, key=lambda c: c.ucb1(parent.visits, self.c))


class UCB1TunedSelection(SelectionStrategy):
    """UCB1-Tuned with variance estimation."""
    
    def __init__(self, exploration_constant: float = 1.0):
        self.c = exploration_constant
    
    def select(
        self, 
        parent: MCTSNode, 
        children: List[MCTSNode],
    ) -> MCTSNode:
        """Select using UCB1-Tuned formula."""
        def ucb1_tuned(child: MCTSNode) -> float:
            if child.visits == 0:
                return float('inf')
            
            mean = child.average_reward
            var_estimate = mean * (1 - mean)  # Bernoulli variance upper bound
            
            ln_parent = math.log(parent.visits)
            exploration_term = math.sqrt(
                (ln_parent / child.visits) * 
                min(0.25, var_estimate + math.sqrt(2 * ln_parent / child.visits))
            )
            
            return mean + self.c * exploration_term
        
        return max(children, key=ucb1_tuned)


class PUCTSelection(SelectionStrategy):
    """
    Polynomial Upper Confidence Trees (PUCT).
    
    Used in AlphaZero, incorporates policy prior.
    """
    
    def __init__(
        self, 
        exploration_constant: float = 1.0,
        policy_prior: Optional[Dict[str, float]] = None,
    ):
        self.c = exploration_constant
        self.policy = policy_prior or {}
    
    def select(
        self, 
        parent: MCTSNode, 
        children: List[MCTSNode],
    ) -> MCTSNode:
        """Select using PUCT formula with policy prior."""
        def puct_score(child: MCTSNode) -> float:
            if child.visits == 0:
                return float('inf')
            
            q = child.average_reward
            
            # Policy prior (from neural network or heuristic)
            prior = self.policy.get(child.action_taken or "", 1.0 / len(children))
            
            # PUCT formula
            u = self.c * prior * math.sqrt(parent.visits) / (1 + child.visits)
            
            return q + u
        
        return max(children, key=puct_score)


# =============================================================================
# MCTS PLANNER
# =============================================================================

@dataclass
class MCTSConfig:
    """Configuration for MCTS search."""
    # Search budget
    max_iterations: int = 1000
    max_time_seconds: float = 30.0
    max_depth: int = 20
    
    # Selection
    exploration_constant: float = 1.414
    selection_strategy: str = "ucb1"  # ucb1, ucb1_tuned, puct
    
    # Simulation
    simulation_policy: str = "heuristic"  # random, heuristic, neural
    simulation_max_steps: int = 50
    
    # Expansion
    expand_all_children: bool = False  # Progressive widening if False
    expansion_factor: float = 0.5  # For progressive widening
    
    # Backpropagation
    discount_factor: float = 0.99
    
    # Early stopping
    early_stop_threshold: float = 0.95  # Stop if confidence > threshold
    min_iterations: int = 100


class MCTSPlanner:
    """
    Monte Carlo Tree Search for tactical planning.
    
    Implements the four MCTS phases:
    1. Selection - Navigate to promising leaf using UCB1
    2. Expansion - Add new child nodes
    3. Simulation - Rollout to estimate value
    4. Backpropagation - Update ancestor statistics
    """
    
    def __init__(self, config: Optional[MCTSConfig] = None):
        self.config = config or MCTSConfig()
        
        # Initialize components
        self.selection_strategy = self._create_selection_strategy()
        self.simulation_policy = self._create_simulation_policy()
        
        # Statistics
        self.total_iterations = 0
        self.total_simulations = 0
    
    def _create_selection_strategy(self) -> SelectionStrategy:
        """Create selection strategy based on config."""
        if self.config.selection_strategy == "ucb1":
            return UCB1Selection(self.config.exploration_constant)
        elif self.config.selection_strategy == "ucb1_tuned":
            return UCB1TunedSelection(self.config.exploration_constant)
        elif self.config.selection_strategy == "puct":
            return PUCTSelection(self.config.exploration_constant)
        else:
            return UCB1Selection()
    
    def _create_simulation_policy(self) -> SimulationPolicy:
        """Create simulation policy based on config."""
        if self.config.simulation_policy == "random":
            return RandomRolloutPolicy()
        elif self.config.simulation_policy == "heuristic":
            return HeuristicRolloutPolicy()
        elif self.config.simulation_policy == "neural":
            return NeuralRolloutPolicy()
        else:
            return HeuristicRolloutPolicy()
    
    def plan(
        self, 
        goal_tree: GoalTree,
        current_state: Dict[str, Any],
        action_registry: Optional[Dict[str, Callable]] = None,
    ) -> ActionPlan:
        """
        Plan the best action sequence using MCTS.
        
        Args:
            goal_tree: The goal tree to plan over
            current_state: Current execution state
            action_registry: Available actions (for expansion)
            
        Returns:
            ActionPlan with ordered action sequence
        """
        logger.info("Starting MCTS planning")
        start_time = time.time()
        
        # Initialize MCTS tree
        mcts_tree = MCTSTree(exploration_constant=self.config.exploration_constant)
        
        # Create root node from current state
        root = MCTSNode(
            state=current_state.copy(),
            available_actions=self._get_available_actions(goal_tree, current_state),
        )
        mcts_tree.root_id = root.id
        mcts_tree.nodes[root.id] = root
        
        # MCTS main loop
        iterations = 0
        while self._should_continue(iterations, start_time, root):
            # 1. SELECTION
            selected = self._select(mcts_tree, root)
            
            # 2. EXPANSION
            if not selected.is_fully_expanded:
                selected = self._expand(mcts_tree, selected, goal_tree)
            
            # 3. SIMULATION
            reward = self._simulate(selected, goal_tree)
            
            # 4. BACKPROPAGATION
            self._backpropagate(mcts_tree, selected, reward)
            
            iterations += 1
            self.total_iterations += 1
        
        elapsed = time.time() - start_time
        logger.info(
            f"MCTS complete: {iterations} iterations in {elapsed:.2f}s"
        )
        
        # Extract best action sequence
        action_sequence = self._extract_best_sequence(mcts_tree, root)
        
        return ActionPlan(
            mission_id=goal_tree.mission_id,
            actions=action_sequence,
            estimated_total_time=self._estimate_time(action_sequence, goal_tree),
            confidence=root.average_reward,
            mcts_iterations=iterations,
            mcts_simulations=self.total_simulations,
        )
    
    def _should_continue(
        self, 
        iterations: int, 
        start_time: float,
        root: MCTSNode,
    ) -> bool:
        """Check if MCTS should continue searching."""
        # Check minimum iterations
        if iterations < self.config.min_iterations:
            return True
        
        # Check iteration limit
        if iterations >= self.config.max_iterations:
            return False
        
        # Check time limit
        if time.time() - start_time >= self.config.max_time_seconds:
            return False
        
        # Check early stopping (high confidence)
        if root.visits > 0 and root.average_reward >= self.config.early_stop_threshold:
            return False
        
        return True
    
    def _select(self, mcts_tree: MCTSTree, node: MCTSNode) -> MCTSNode:
        """Select a leaf node for expansion using tree policy."""
        current = node
        
        while current.is_fully_expanded and current.children_ids:
            children = [mcts_tree.nodes[cid] for cid in current.children_ids]
            current = self.selection_strategy.select(current, children)
        
        return current
    
    def _expand(
        self, 
        mcts_tree: MCTSTree, 
        node: MCTSNode,
        goal_tree: GoalTree,
    ) -> MCTSNode:
        """Expand the node by adding a new child."""
        if not node.available_actions:
            node.is_fully_expanded = True
            return node
        
        # Get untried actions
        untried = [a for a in node.available_actions if a not in node.tried_actions]
        
        if not untried:
            node.is_fully_expanded = True
            return node
        
        # Choose action to try (could use heuristics here)
        action = self._select_action_to_try(untried, goal_tree)
        node.tried_actions.add(action)
        
        # Create child state
        child_state = self._apply_action(node.state, action, goal_tree)
        
        # Create child node
        child = MCTSNode(
            parent_id=node.id,
            state=child_state,
            action_taken=action,
            available_actions=self._get_available_actions(goal_tree, child_state),
        )
        
        mcts_tree.add_node(child, parent_id=node.id)
        
        # Check if parent is now fully expanded
        if len(node.tried_actions) >= len(node.available_actions):
            node.is_fully_expanded = True
        
        return child
    
    def _simulate(self, node: MCTSNode, goal_tree: GoalTree) -> float:
        """Run simulation from node to estimate value."""
        self.total_simulations += 1
        return self.simulation_policy.simulate(
            node.state, 
            goal_tree, 
            self.config.simulation_max_steps
        )
    
    def _backpropagate(
        self, 
        mcts_tree: MCTSTree, 
        node: MCTSNode, 
        reward: float,
    ):
        """Propagate reward up the tree."""
        current = node
        depth = 0
        
        while current:
            current.visits += 1
            # Apply discount based on depth
            discounted_reward = reward * (self.config.discount_factor ** depth)
            current.total_reward += discounted_reward
            
            # Move to parent
            if current.parent_id:
                current = mcts_tree.nodes.get(current.parent_id)
                depth += 1
            else:
                break
    
    def _get_available_actions(
        self, 
        goal_tree: GoalTree, 
        state: Dict[str, Any],
    ) -> List[str]:
        """Get available actions from state."""
        completed = set(state.get("completed_nodes", []))
        
        # Get executable leaves
        available = []
        for node in goal_tree.nodes.values():
            if not node.is_leaf:
                continue
            if node.id in completed:
                continue
            if node.status in (GoalStatus.FAILED, GoalStatus.CANCELLED):
                continue
            
            # Check dependencies
            deps_met = all(dep in completed for dep in node.dependencies)
            if deps_met:
                available.append(node.id)
        
        return available
    
    def _select_action_to_try(
        self, 
        untried: List[str], 
        goal_tree: GoalTree,
    ) -> str:
        """Select which untried action to try first (heuristic)."""
        # Use priority-weighted random selection
        nodes = [goal_tree.nodes.get(a) for a in untried]
        nodes = [n for n in nodes if n]
        
        if not nodes:
            return untried[0]
        
        # Weighted by priority * success_probability
        weights = [n.priority * n.success_probability for n in nodes]
        total = sum(weights)
        
        if total == 0:
            return random.choice(untried)
        
        r = random.random() * total
        cumulative = 0
        for node, weight in zip(nodes, weights):
            cumulative += weight
            if r <= cumulative:
                return node.id
        
        return nodes[-1].id
    
    def _apply_action(
        self, 
        state: Dict[str, Any], 
        action_id: str,
        goal_tree: GoalTree,
    ) -> Dict[str, Any]:
        """Apply action to state, return new state."""
        new_state = state.copy()
        completed = list(state.get("completed_nodes", []))
        
        # Simulate action completion
        node = goal_tree.nodes.get(action_id)
        if node:
            # Probabilistic success based on node's estimate
            if random.random() < node.success_probability:
                completed.append(action_id)
        
        new_state["completed_nodes"] = completed
        return new_state
    
    def _extract_best_sequence(
        self, 
        mcts_tree: MCTSTree, 
        root: MCTSNode,
    ) -> List[str]:
        """Extract the best action sequence from MCTS tree."""
        sequence = []
        current = root
        
        while current.children_ids:
            # Select best child by visit count (most robust)
            children = [mcts_tree.nodes[cid] for cid in current.children_ids]
            best = max(children, key=lambda c: c.visits)
            
            if best.action_taken:
                sequence.append(best.action_taken)
            
            current = best
        
        return sequence
    
    def _estimate_time(
        self, 
        action_sequence: List[str], 
        goal_tree: GoalTree,
    ) -> float:
        """Estimate total execution time for action sequence."""
        total = 0.0
        for action_id in action_sequence:
            node = goal_tree.nodes.get(action_id)
            if node:
                total += node.estimated_time_seconds
        return total
    
    def replan(
        self, 
        goal_tree: GoalTree,
        current_state: Dict[str, Any],
        failed_action: str,
        failure_context: Dict[str, Any],
    ) -> ActionPlan:
        """
        Replan after a failure.
        
        Updates state and generates new plan considering the failure.
        """
        logger.info(f"Replanning after failure of action: {failed_action}")
        
        # Update state to mark action as failed
        updated_state = current_state.copy()
        failed_actions = list(updated_state.get("failed_actions", []))
        failed_actions.append(failed_action)
        updated_state["failed_actions"] = failed_actions
        
        # Adjust success probabilities based on failure
        node = goal_tree.nodes.get(failed_action)
        if node:
            # Reduce estimated success probability
            node.success_probability *= 0.5
        
        # Replan with updated state
        return self.plan(goal_tree, updated_state)


# =============================================================================
# TACTICAL PIVOTING
# =============================================================================

@dataclass
class PivotDecision:
    """A decision to pivot to a different strategy."""
    should_pivot: bool
    reason: str
    new_strategy: Optional[str] = None
    confidence: float = 0.0
    alternative_actions: List[str] = field(default_factory=list)


class TacticalPivotEngine:
    """
    Engine for making tactical pivoting decisions.
    
    Monitors execution progress and decides when to
    abandon current approach for alternatives.
    """
    
    def __init__(
        self,
        stall_threshold: int = 3,     # Failures before considering pivot
        time_ratio_threshold: float = 2.0,  # Actual/estimated time ratio
        relevance_decay_threshold: float = 0.5,  # Min relevance before pivot
    ):
        self.stall_threshold = stall_threshold
        self.time_ratio_threshold = time_ratio_threshold
        self.relevance_decay_threshold = relevance_decay_threshold
        
        # Track execution
        self.consecutive_failures = 0
        self.last_success_time: Optional[datetime] = None
    
    def evaluate(
        self,
        mission_state: MissionState,
        current_action: GoalNode,
        execution_history: List[ExecutionResult],
    ) -> PivotDecision:
        """
        Evaluate whether to pivot from current strategy.
        
        Args:
            mission_state: Current mission state
            current_action: Currently executing action
            execution_history: Recent execution results
            
        Returns:
            PivotDecision with recommendation
        """
        # Check for repeated failures
        recent_failures = sum(
            1 for r in execution_history[-5:] 
            if not r.success
        )
        
        if recent_failures >= self.stall_threshold:
            return PivotDecision(
                should_pivot=True,
                reason=f"Execution stalled: {recent_failures} consecutive failures",
                confidence=0.9,
                alternative_actions=self._get_alternative_actions(
                    mission_state, current_action
                ),
            )
        
        # Check for time overrun
        if execution_history:
            estimated_total = sum(
                mission_state.goal_tree.nodes.get(r.node_id, GoalNode()).estimated_time_seconds
                for r in execution_history
            )
            actual_total = sum(r.execution_time_seconds for r in execution_history)
            
            if estimated_total > 0:
                time_ratio = actual_total / estimated_total
                if time_ratio > self.time_ratio_threshold:
                    return PivotDecision(
                        should_pivot=True,
                        reason=f"Time overrun: {time_ratio:.1f}x slower than estimated",
                        confidence=0.7,
                        alternative_actions=self._get_faster_alternatives(
                            mission_state, current_action
                        ),
                    )
        
        # Check for quality/relevance decay
        recent_results = [r for r in execution_history[-5:] if r.success]
        if recent_results:
            avg_quality = sum(r.quality_score for r in recent_results) / len(recent_results)
            if avg_quality < self.relevance_decay_threshold:
                return PivotDecision(
                    should_pivot=True,
                    reason=f"Quality decay: average quality {avg_quality:.2f}",
                    confidence=0.6,
                    alternative_actions=self._get_higher_quality_actions(
                        mission_state, current_action
                    ),
                )
        
        # No pivot needed
        return PivotDecision(
            should_pivot=False,
            reason="Execution proceeding normally",
            confidence=0.0,
        )
    
    def _get_alternative_actions(
        self, 
        state: MissionState, 
        current: GoalNode,
    ) -> List[str]:
        """Get alternative actions when current approach fails."""
        alternatives = []
        
        # Look for OR siblings
        tree = state.goal_tree
        parent = tree.get_parent(current.id)
        
        if parent and parent.node_type == GoalNodeType.OR:
            siblings = tree.get_children(parent.id)
            for sibling in siblings:
                if sibling.id != current.id and not sibling.is_terminal:
                    alternatives.append(sibling.id)
        
        # Look for similar actions with different parameters
        for node in tree.nodes.values():
            if (node.is_leaf and 
                node.action_name == current.action_name and
                node.id != current.id and
                not node.is_terminal):
                alternatives.append(node.id)
        
        return alternatives
    
    def _get_faster_alternatives(
        self, 
        state: MissionState, 
        current: GoalNode,
    ) -> List[str]:
        """Get faster alternative actions."""
        alternatives = []
        tree = state.goal_tree
        
        for node in tree.nodes.values():
            if (node.is_leaf and 
                not node.is_terminal and
                node.estimated_time_seconds < current.estimated_time_seconds * 0.5):
                alternatives.append(node.id)
        
        return sorted(
            alternatives,
            key=lambda x: tree.nodes.get(x, GoalNode()).estimated_time_seconds
        )[:5]
    
    def _get_higher_quality_actions(
        self, 
        state: MissionState, 
        current: GoalNode,
    ) -> List[str]:
        """Get higher quality alternative actions."""
        alternatives = []
        tree = state.goal_tree
        
        for node in tree.nodes.values():
            if (node.is_leaf and 
                not node.is_terminal and
                node.success_probability > current.success_probability):
                alternatives.append(node.id)
        
        return sorted(
            alternatives,
            key=lambda x: -tree.nodes.get(x, GoalNode()).success_probability
        )[:5]
    
    def record_success(self):
        """Record a successful action."""
        self.consecutive_failures = 0
        self.last_success_time = datetime.utcnow()
    
    def record_failure(self):
        """Record a failed action."""
        self.consecutive_failures += 1


# =============================================================================
# INTEGRATED PLANNER
# =============================================================================

class TacticalPlanner:
    """
    High-level tactical planner combining MCTS and pivoting.
    
    Provides unified interface for planning, execution monitoring,
    and dynamic replanning.
    """
    
    def __init__(self, config: Optional[MCTSConfig] = None):
        self.mcts = MCTSPlanner(config)
        self.pivot_engine = TacticalPivotEngine()
        self.current_plan: Optional[ActionPlan] = None
        self.execution_history: List[ExecutionResult] = []
    
    def create_plan(
        self, 
        goal_tree: GoalTree,
        initial_state: Optional[Dict[str, Any]] = None,
    ) -> ActionPlan:
        """Create initial action plan."""
        state = initial_state or {"completed_nodes": []}
        self.current_plan = self.mcts.plan(goal_tree, state)
        self.execution_history = []
        return self.current_plan
    
    def on_action_complete(
        self, 
        result: ExecutionResult,
        mission_state: MissionState,
    ) -> Optional[ActionPlan]:
        """
        Handle action completion, potentially triggering replan.
        
        Args:
            result: Result of the completed action
            mission_state: Current mission state
            
        Returns:
            New plan if replanning occurred, None otherwise
        """
        self.execution_history.append(result)
        
        if result.success:
            self.pivot_engine.record_success()
        else:
            self.pivot_engine.record_failure()
        
        # Check if we should pivot
        current_node = mission_state.goal_tree.get_node(result.node_id)
        if current_node:
            decision = self.pivot_engine.evaluate(
                mission_state, current_node, self.execution_history
            )
            
            if decision.should_pivot:
                logger.info(f"Pivoting: {decision.reason}")
                
                # Replan
                current_state = {
                    "completed_nodes": list(mission_state.completed_nodes),
                    "failed_actions": [result.node_id] if not result.success else [],
                }
                
                self.current_plan = self.mcts.plan(
                    mission_state.goal_tree, 
                    current_state
                )
                return self.current_plan
        
        return None
    
    def get_next_action(self, mission_state: MissionState) -> Optional[str]:
        """Get the next action to execute."""
        if not self.current_plan:
            return None
        
        completed = mission_state.completed_nodes
        
        for action_id in self.current_plan.actions:
            if action_id not in completed:
                return action_id
        
        return None
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get planner statistics."""
        return {
            "total_mcts_iterations": self.mcts.total_iterations,
            "total_simulations": self.mcts.total_simulations,
            "execution_history_length": len(self.execution_history),
            "consecutive_failures": self.pivot_engine.consecutive_failures,
            "current_plan_actions": len(self.current_plan.actions) if self.current_plan else 0,
        }
