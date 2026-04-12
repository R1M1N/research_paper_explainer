"""
🎯 Tactical Planner (MCTS-Based)
================================

Monte Carlo Tree Search for research action selection.
"""

import logging
import math
import random
import time
from typing import Any, Dict, List, Optional, Set

from .core_types import (
    GoalNode,
    GoalStatus,
    GoalTree,
)

logger = logging.getLogger(__name__)

class MCTSPlanner:
    """Simplified MCTS for RPE research missions."""
    
    def __init__(self, iterations: int = 100):
        self.iterations = iterations
        self.exploration_weight = 1.414

    def select_next_action(self, tree: GoalTree) -> Optional[GoalNode]:
        """Runs MCTS to find the best next leaf to execute."""
        executable_leaves = self._get_executable_leaves(tree)
        if not executable_leaves:
            return None
        
        if len(executable_leaves) == 1:
            return executable_leaves[0]

        # Run MCTS iterations
        for _ in range(self.iterations):
            self._mcts_iteration(tree, executable_leaves)
            
        # Return best by visits
        return max(executable_leaves, key=lambda n: n.visits)

    def _get_executable_leaves(self, tree: GoalTree) -> List[GoalNode]:
        """Returns leaves with met dependencies."""
        executable = []
        for node in tree.nodes.values():
            if not node.is_leaf or node.status != GoalStatus.PENDING:
                continue
            
            # Check dependencies
            deps_met = True
            for dep_id in node.dependencies:
                dep_node = tree.nodes.get(dep_id)
                if not dep_node or not dep_node.is_complete:
                    deps_met = False
                    break
            
            if deps_met:
                executable.append(node)
        return executable

    def _mcts_iteration(self, tree: GoalTree, leaves: List[GoalNode]):
        """A single MCTS iteration: Selection, Simulation, Backprop."""
        # 1. Selection (UCB1)
        total_visits = sum(n.visits for n in leaves)
        if total_visits == 0:
            selected = random.choice(leaves)
        else:
            selected = max(leaves, key=lambda n: self._ucb1(n, total_visits))
            
        # 2. Simulation (Rollout)
        reward = self._simulate(selected)
        
        # 3. Backpropagation (Update stats on node)
        selected.visits += 1
        selected.total_reward += reward

    def _ucb1(self, node: GoalNode, total_visits: int) -> float:
        if node.visits == 0:
            return float('inf')
        exploitation = node.average_reward
        exploration = self.exploration_weight * math.sqrt(math.log(total_visits) / node.visits)
        return exploitation + exploration

    def _simulate(self, node: GoalNode) -> float:
        """Heuristic rollout: what's the expected value of this branch?"""
        # Simple heuristic: priority * estimated success
        return node.priority * node.success_probability
