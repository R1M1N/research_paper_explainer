"""
🌳 Goal Tree Manager
====================

Hierarchical goal decomposition with AND/OR semantics.

This module handles:
- Decomposing high-level intents into goal trees
- Managing tree structure and dependencies
- Traversing and executing goal trees
- Resolving goal status propagation

Based on Hierarchical Task Networks (HTN) and Tree of Thoughts research.
"""

from __future__ import annotations

import logging
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from .core_types import (
    GoalNode,
    GoalNodeType,
    GoalStatus,
    GoalTree,
    MissionIntent,
    IntentType,
    Objective,
    Constraint,
    ConstraintType,
)

logger = logging.getLogger(__name__)


# =============================================================================
# DECOMPOSITION METHODS (HTN-Style)
# =============================================================================

@dataclass
class DecompositionMethod:
    """
    A method for decomposing a goal into sub-goals.
    
    Similar to HTN methods - templates for breaking down complex goals.
    """
    name: str
    description: str
    
    # What this method applies to
    applicable_intents: Set[IntentType] = field(default_factory=set)
    applicable_objectives: Set[str] = field(default_factory=set)  # Objective types
    
    # Preconditions for applying this method
    preconditions: List[Callable[[MissionIntent], bool]] = field(default_factory=list)
    
    # The decomposition function
    decompose: Optional[Callable[[MissionIntent, GoalNode], List[GoalNode]]] = None
    
    # Node type for the resulting parent
    result_node_type: GoalNodeType = GoalNodeType.AND
    
    # Priority when multiple methods apply
    priority: float = 1.0


class DecompositionLibrary:
    """
    Library of reusable decomposition methods.
    
    Provides templates for breaking down common intent types.
    """
    
    def __init__(self):
        self.methods: Dict[str, DecompositionMethod] = {}
        self._register_default_methods()
    
    def _register_default_methods(self):
        """Register built-in decomposition methods."""
        
        # Research intent decomposition
        self.register(DecompositionMethod(
            name="research_standard",
            description="Standard research workflow: discover → filter → process → synthesize",
            applicable_intents={IntentType.RESEARCH},
            result_node_type=GoalNodeType.SEQUENCE,
            decompose=self._decompose_research,
            priority=1.0,
        ))
        
        # Acquisition intent decomposition
        self.register(DecompositionMethod(
            name="acquisition_standard",
            description="Standard acquisition: locate → validate → download → verify",
            applicable_intents={IntentType.ACQUISITION},
            result_node_type=GoalNodeType.SEQUENCE,
            decompose=self._decompose_acquisition,
            priority=1.0,
        ))
        
        # Multi-source search decomposition
        self.register(DecompositionMethod(
            name="multi_source_search",
            description="Search across multiple sources in parallel",
            applicable_objectives={"FIND", "SEARCH", "DISCOVER"},
            result_node_type=GoalNodeType.OR,  # Any source succeeds = success
            decompose=self._decompose_multi_source_search,
            priority=2.0,
        ))
        
        # Comprehensive search decomposition
        self.register(DecompositionMethod(
            name="comprehensive_search",
            description="Search all sources and merge results",
            applicable_objectives={"FIND_ALL", "COMPREHENSIVE_SEARCH"},
            result_node_type=GoalNodeType.PARALLEL,
            decompose=self._decompose_comprehensive_search,
            priority=2.0,
        ))
        
        # Quality filter decomposition
        self.register(DecompositionMethod(
            name="quality_filter_chain",
            description="Sequential quality filtering: relevance → recency → credibility",
            applicable_objectives={"FILTER", "QUALITY_CHECK"},
            result_node_type=GoalNodeType.SEQUENCE,
            decompose=self._decompose_quality_filter,
            priority=1.5,
        ))
    
    def register(self, method: DecompositionMethod):
        """Register a decomposition method."""
        self.methods[method.name] = method
        logger.debug(f"Registered decomposition method: {method.name}")
    
    def find_applicable_methods(
        self, 
        intent: MissionIntent, 
        objective: Optional[Objective] = None
    ) -> List[DecompositionMethod]:
        """Find all applicable methods for an intent/objective."""
        applicable = []
        
        for method in self.methods.values():
            # Check intent type match
            if method.applicable_intents and intent.intent_type not in method.applicable_intents:
                continue
            
            # Check objective type match
            if objective and method.applicable_objectives:
                if objective.type not in method.applicable_objectives:
                    continue
            
            # Check preconditions
            if method.preconditions:
                if not all(p(intent) for p in method.preconditions):
                    continue
            
            applicable.append(method)
        
        return sorted(applicable, key=lambda m: -m.priority)
    
    # =========================================================================
    # BUILT-IN DECOMPOSITION FUNCTIONS
    # =========================================================================
    
    def _decompose_research(
        self, 
        intent: MissionIntent, 
        parent: GoalNode
    ) -> List[GoalNode]:
        """Decompose research intent into phases."""
        nodes = []
        
        # Phase 1: Discovery
        discovery = GoalNode(
            name="Discovery Phase",
            description="Find relevant sources and papers",
            node_type=GoalNodeType.PARALLEL,
            priority=1.0,
        )
        nodes.append(discovery)
        
        # Phase 2: Filtering
        filtering = GoalNode(
            name="Filtering Phase",
            description="Apply quality and relevance filters",
            node_type=GoalNodeType.SEQUENCE,
            priority=0.9,
            dependencies={discovery.id},
        )
        nodes.append(filtering)
        
        # Phase 3: Processing
        processing = GoalNode(
            name="Processing Phase",
            description="Extract and process content",
            node_type=GoalNodeType.PARALLEL,
            priority=0.8,
            dependencies={filtering.id},
        )
        nodes.append(processing)
        
        # Phase 4: Synthesis
        synthesis = GoalNode(
            name="Synthesis Phase",
            description="Combine and rank results",
            node_type=GoalNodeType.SEQUENCE,
            priority=0.7,
            dependencies={processing.id},
        )
        nodes.append(synthesis)
        
        return nodes
    
    def _decompose_acquisition(
        self, 
        intent: MissionIntent, 
        parent: GoalNode
    ) -> List[GoalNode]:
        """Decompose acquisition intent into steps."""
        nodes = []
        
        # Step 1: Locate
        locate = GoalNode(
            name="Locate Resources",
            description="Find URLs for target resources",
            node_type=GoalNodeType.OR,
            priority=1.0,
            action_name="locate_resource",
        )
        nodes.append(locate)
        
        # Step 2: Validate
        validate = GoalNode(
            name="Validate Resources",
            description="Verify resource availability and quality",
            node_type=GoalNodeType.AND,
            priority=0.9,
            dependencies={locate.id},
            action_name="validate_resource",
        )
        nodes.append(validate)
        
        # Step 3: Download
        download = GoalNode(
            name="Download Resources",
            description="Download verified resources",
            node_type=GoalNodeType.PARALLEL,
            priority=0.8,
            dependencies={validate.id},
            action_name="download_resource",
        )
        nodes.append(download)
        
        # Step 4: Verify
        verify = GoalNode(
            name="Verify Downloads",
            description="Check integrity of downloaded resources",
            node_type=GoalNodeType.AND,
            priority=0.7,
            dependencies={download.id},
            action_name="verify_download",
        )
        nodes.append(verify)
        
        return nodes
    
    def _decompose_multi_source_search(
        self, 
        intent: MissionIntent, 
        parent: GoalNode
    ) -> List[GoalNode]:
        """Decompose search into parallel source queries."""
        nodes = []
        
        # Default sources based on intent type
        sources = self._get_sources_for_intent(intent)
        
        for source in sources:
            node = GoalNode(
                name=f"Search {source}",
                description=f"Query {source} for: {intent.primary_goal}",
                node_type=GoalNodeType.LEAF,
                priority=self._get_source_priority(source),
                action_name="search_source",
                action_params={
                    "source": source,
                    "query": intent.primary_goal,
                    "keywords": intent.keywords,
                },
            )
            nodes.append(node)
        
        return nodes
    
    def _decompose_comprehensive_search(
        self, 
        intent: MissionIntent, 
        parent: GoalNode
    ) -> List[GoalNode]:
        """Decompose into parallel search with result merging."""
        nodes = []
        
        sources = self._get_sources_for_intent(intent)
        search_nodes = []
        
        for source in sources:
            node = GoalNode(
                name=f"Search {source}",
                description=f"Comprehensive search on {source}",
                node_type=GoalNodeType.LEAF,
                priority=self._get_source_priority(source),
                action_name="comprehensive_search",
                action_params={"source": source, "query": intent.primary_goal},
            )
            nodes.append(node)
            search_nodes.append(node.id)
        
        # Add merge node
        merge = GoalNode(
            name="Merge Results",
            description="Combine and deduplicate results from all sources",
            node_type=GoalNodeType.LEAF,
            priority=0.5,
            dependencies=set(search_nodes),
            action_name="merge_results",
        )
        nodes.append(merge)
        
        return nodes
    
    def _decompose_quality_filter(
        self, 
        intent: MissionIntent, 
        parent: GoalNode
    ) -> List[GoalNode]:
        """Decompose filtering into quality checks."""
        nodes = []
        
        # Relevance filter
        relevance = GoalNode(
            name="Relevance Filter",
            description="Filter by semantic relevance to query",
            node_type=GoalNodeType.LEAF,
            priority=1.0,
            action_name="filter_by_relevance",
            action_params={"threshold": 0.7},
        )
        nodes.append(relevance)
        
        # Check for temporal constraints
        temporal_constraint = next(
            (c for c in intent.constraints if c.type == ConstraintType.TEMPORAL),
            None
        )
        if temporal_constraint:
            recency = GoalNode(
                name="Recency Filter",
                description=f"Filter by time: {temporal_constraint.value}",
                node_type=GoalNodeType.LEAF,
                priority=0.9,
                dependencies={relevance.id},
                action_name="filter_by_recency",
                action_params={"constraint": temporal_constraint.value},
            )
            nodes.append(recency)
        
        # Quality check
        quality = GoalNode(
            name="Quality Check",
            description="Filter by source credibility and content quality",
            node_type=GoalNodeType.LEAF,
            priority=0.8,
            dependencies={nodes[-1].id},  # Depends on previous
            action_name="filter_by_quality",
        )
        nodes.append(quality)
        
        return nodes
    
    def _get_sources_for_intent(self, intent: MissionIntent) -> List[str]:
        """Get recommended sources for an intent type."""
        if intent.intent_type == IntentType.RESEARCH:
            return ["arxiv", "semantic_scholar", "huggingface", "papers_with_code"]
        elif intent.intent_type == IntentType.ACQUISITION:
            return ["arxiv", "huggingface", "github"]
        elif intent.intent_type == IntentType.MONITORING:
            return ["rss_feeds", "arxiv", "huggingface"]
        else:
            return ["arxiv", "semantic_scholar", "web_search"]
    
    def _get_source_priority(self, source: str) -> float:
        """Get priority for a source."""
        priorities = {
            "arxiv": 1.0,
            "semantic_scholar": 0.95,
            "huggingface": 0.9,
            "papers_with_code": 0.85,
            "openreview": 0.8,
            "github": 0.75,
            "web_search": 0.5,
        }
        return priorities.get(source, 0.5)


# =============================================================================
# GOAL DECOMPOSER
# =============================================================================

class GoalDecomposer:
    """
    Decomposes mission intents into hierarchical goal trees.
    
    Uses HTN-style decomposition methods to break down complex
    goals into executable sub-goals with AND/OR semantics.
    """
    
    def __init__(self, library: Optional[DecompositionLibrary] = None):
        self.library = library or DecompositionLibrary()
        self.max_depth = 5  # Maximum decomposition depth
    
    def decompose(
        self, 
        intent: MissionIntent,
        max_depth: Optional[int] = None,
    ) -> GoalTree:
        """
        Decompose a mission intent into a complete goal tree.
        
        Args:
            intent: The mission intent to decompose
            max_depth: Maximum tree depth (default: self.max_depth)
            
        Returns:
            A fully decomposed GoalTree
        """
        max_depth = max_depth or self.max_depth
        
        logger.info(f"Decomposing intent: {intent.primary_goal}")
        
        # Create root node
        root = GoalNode(
            name=f"Mission: {intent.primary_goal[:50]}",
            description=intent.raw_input,
            node_type=GoalNodeType.AND,  # Root is always AND (all objectives)
            priority=1.0,
        )
        
        # Create tree
        tree = GoalTree(
            mission_id=intent.id,
            root_id=root.id,
            name=intent.primary_goal,
            description=intent.raw_input,
        )
        tree.nodes[root.id] = root
        
        # Decompose based on intent type
        self._decompose_node(tree, root, intent, depth=0, max_depth=max_depth)
        
        # Post-process: resolve dependencies, set execution order
        self._resolve_dependencies(tree)
        self._compute_execution_order(tree)
        
        logger.info(
            f"Decomposition complete: {len(tree.nodes)} nodes, "
            f"{tree.leaf_count} leaves"
        )
        
        return tree
    
    def _decompose_node(
        self,
        tree: GoalTree,
        node: GoalNode,
        intent: MissionIntent,
        depth: int,
        max_depth: int,
    ):
        """Recursively decompose a node."""
        if depth >= max_depth:
            # Convert to leaf if max depth reached
            if not node.is_leaf:
                node.node_type = GoalNodeType.LEAF
                node.action_name = "execute_complex_goal"
            return
        
        # Find applicable decomposition methods
        methods = self.library.find_applicable_methods(intent)
        
        if not methods:
            # No decomposition available, make it a leaf
            node.node_type = GoalNodeType.LEAF
            return
        
        # Use highest priority method
        method = methods[0]
        
        if method.decompose:
            try:
                # Decompose using the method
                sub_goals = method.decompose(self.library, intent, node)
                
                if sub_goals:
                    # Set parent node type
                    node.node_type = method.result_node_type
                    
                    # Add sub-goals to tree
                    for sub_goal in sub_goals:
                        tree.add_node(sub_goal, parent_id=node.id)
                        
                        # Recursively decompose if not a leaf
                        if not sub_goal.is_leaf:
                            self._decompose_node(
                                tree, sub_goal, intent, 
                                depth + 1, max_depth
                            )
                else:
                    # No sub-goals, make it a leaf
                    node.node_type = GoalNodeType.LEAF
                    
            except Exception as e:
                logger.error(f"Decomposition error: {e}")
                node.node_type = GoalNodeType.LEAF
    
    def _resolve_dependencies(self, tree: GoalTree):
        """Resolve and validate all dependencies in the tree."""
        for node in tree.nodes.values():
            # Remove invalid dependencies
            valid_deps = {
                dep_id for dep_id in node.dependencies 
                if dep_id in tree.nodes
            }
            node.dependencies = valid_deps
            
            # Mark nodes with unmet dependencies as blocked
            if node.dependencies and not all(
                tree.nodes[d].is_complete for d in node.dependencies
            ):
                if node.status == GoalStatus.PENDING:
                    node.status = GoalStatus.BLOCKED
    
    def _compute_execution_order(self, tree: GoalTree):
        """Compute topological execution order respecting dependencies."""
        # Kahn's algorithm for topological sort
        in_degree = {nid: len(tree.nodes[nid].dependencies) 
                     for nid in tree.nodes}
        queue = [nid for nid, deg in in_degree.items() if deg == 0]
        order = []
        
        while queue:
            # Sort by priority (highest first)
            queue.sort(key=lambda x: -tree.nodes[x].priority)
            current = queue.pop(0)
            order.append(current)
            
            # Update children
            node = tree.nodes[current]
            for child_id in node.children_ids:
                child = tree.nodes.get(child_id)
                if child and current in child.dependencies:
                    in_degree[child_id] -= 1
                    if in_degree[child_id] == 0:
                        queue.append(child_id)
        
        tree.execution_order = order


# =============================================================================
# GOAL TREE MANAGER
# =============================================================================

class GoalTreeManager:
    """
    Manages goal tree lifecycle and execution state.
    
    Provides:
    - Tree manipulation (add, remove, update nodes)
    - Status tracking and propagation
    - Execution progress monitoring
    - Tree serialization for persistence
    """
    
    def __init__(self):
        self.trees: Dict[str, GoalTree] = {}
        self.decomposer = GoalDecomposer()
    
    def create_tree(self, intent: MissionIntent) -> GoalTree:
        """Create a new goal tree from an intent."""
        tree = self.decomposer.decompose(intent)
        self.trees[tree.id] = tree
        return tree
    
    def get_tree(self, tree_id: str) -> Optional[GoalTree]:
        """Get a tree by ID."""
        return self.trees.get(tree_id)
    
    def update_node_status(
        self, 
        tree_id: str, 
        node_id: str, 
        status: GoalStatus,
        result: Optional[Any] = None,
        error: Optional[str] = None,
    ):
        """Update a node's status and propagate changes."""
        tree = self.trees.get(tree_id)
        if not tree:
            logger.error(f"Tree not found: {tree_id}")
            return
        
        node = tree.get_node(node_id)
        if not node:
            logger.error(f"Node not found: {node_id}")
            return
        
        # Update node
        old_status = node.status
        node.status = status
        
        if result is not None:
            node.result = result
        if error is not None:
            node.error = error
        
        if status == GoalStatus.COMPLETED:
            node.completed_at = datetime.utcnow()
        elif status == GoalStatus.IN_PROGRESS and not node.started_at:
            node.started_at = datetime.utcnow()
        
        logger.debug(
            f"Node {node.name}: {old_status.value} → {status.value}"
        )
        
        # Propagate status changes up the tree
        tree.propagate_status(node_id)
        
        # Update blocked nodes
        self._update_blocked_nodes(tree)
    
    def _update_blocked_nodes(self, tree: GoalTree):
        """Update status of blocked nodes when dependencies complete."""
        for node in tree.nodes.values():
            if node.status == GoalStatus.BLOCKED:
                # Check if all dependencies are now complete
                deps_met = all(
                    tree.nodes.get(dep_id, GoalNode()).is_complete
                    for dep_id in node.dependencies
                )
                if deps_met:
                    node.status = GoalStatus.READY
    
    def get_next_executable(self, tree_id: str) -> Optional[GoalNode]:
        """Get the next node ready for execution."""
        tree = self.trees.get(tree_id)
        if not tree:
            return None
        
        executable = tree.get_executable_leaves()
        return executable[0] if executable else None
    
    def get_all_executable(self, tree_id: str) -> List[GoalNode]:
        """Get all nodes ready for parallel execution."""
        tree = self.trees.get(tree_id)
        if not tree:
            return []
        return tree.get_executable_leaves()
    
    def is_complete(self, tree_id: str) -> bool:
        """Check if the mission is complete (root completed)."""
        tree = self.trees.get(tree_id)
        if not tree or not tree.root:
            return False
        return tree.root.is_complete
    
    def is_failed(self, tree_id: str) -> bool:
        """Check if the mission has failed (root failed)."""
        tree = self.trees.get(tree_id)
        if not tree or not tree.root:
            return False
        return tree.root.is_failed
    
    def get_progress(self, tree_id: str) -> Dict[str, Any]:
        """Get detailed progress information."""
        tree = self.trees.get(tree_id)
        if not tree:
            return {}
        
        status_counts = {}
        for node in tree.nodes.values():
            status = node.status.value
            status_counts[status] = status_counts.get(status, 0) + 1
        
        return {
            "tree_id": tree_id,
            "mission_id": tree.mission_id,
            "total_nodes": len(tree.nodes),
            "leaf_nodes": tree.leaf_count,
            "completed_leaves": tree.completed_leaves,
            "completion_percentage": tree.completion_percentage,
            "status_counts": status_counts,
            "current_focus": tree.current_focus,
            "root_status": tree.root.status.value if tree.root else None,
        }
    
    def add_recovery_node(
        self, 
        tree_id: str, 
        failed_node_id: str,
        recovery_action: str,
        recovery_params: Dict[str, Any],
    ) -> Optional[str]:
        """Add a recovery node for a failed node."""
        tree = self.trees.get(tree_id)
        if not tree:
            return None
        
        failed_node = tree.get_node(failed_node_id)
        if not failed_node:
            return None
        
        # Create recovery node
        recovery = GoalNode(
            name=f"Recovery: {failed_node.name}",
            description=f"Recovery attempt for failed node: {failed_node.error}",
            node_type=GoalNodeType.LEAF,
            priority=failed_node.priority + 0.1,  # Slightly higher priority
            action_name=recovery_action,
            action_params=recovery_params,
            dependencies={failed_node.id},  # Executes after failure confirmed
        )
        
        # Add to tree as sibling (for OR recovery)
        parent = tree.get_parent(failed_node_id)
        if parent:
            tree.add_node(recovery, parent_id=parent.id)
        else:
            tree.add_node(recovery, parent_id=tree.root_id)
        
        logger.info(
            f"Added recovery node {recovery.id} for failed node {failed_node_id}"
        )
        
        return recovery.id
    
    def visualize(self, tree_id: str, max_depth: int = 10) -> str:
        """Generate ASCII visualization of the tree."""
        tree = self.trees.get(tree_id)
        if not tree:
            return "Tree not found"
        
        lines = []
        self._visualize_node(tree, tree.root_id, lines, "", True, 0, max_depth)
        return "\n".join(lines)
    
    def _visualize_node(
        self, 
        tree: GoalTree, 
        node_id: str, 
        lines: List[str],
        prefix: str,
        is_last: bool,
        depth: int,
        max_depth: int,
    ):
        """Recursively visualize a node."""
        if depth > max_depth:
            return
        
        node = tree.get_node(node_id)
        if not node:
            return
        
        # Status emoji
        status_emoji = {
            GoalStatus.PENDING: "⏳",
            GoalStatus.READY: "🔵",
            GoalStatus.IN_PROGRESS: "🔄",
            GoalStatus.COMPLETED: "✅",
            GoalStatus.FAILED: "❌",
            GoalStatus.SKIPPED: "⏭️",
            GoalStatus.HEALING: "🔧",
            GoalStatus.BLOCKED: "🚫",
            GoalStatus.CANCELLED: "🚫",
        }.get(node.status, "❓")
        
        # Node type indicator
        type_indicator = {
            GoalNodeType.AND: "[AND]",
            GoalNodeType.OR: "[OR]",
            GoalNodeType.LEAF: "[•]",
            GoalNodeType.SEQUENCE: "[SEQ]",
            GoalNodeType.PARALLEL: "[PAR]",
        }.get(node.node_type, "[?]")
        
        # Build line
        connector = "└── " if is_last else "├── "
        line = f"{prefix}{connector}{status_emoji} {type_indicator} {node.name}"
        lines.append(line)
        
        # Visualize children
        children = tree.get_children(node_id)
        for i, child in enumerate(children):
            is_child_last = (i == len(children) - 1)
            child_prefix = prefix + ("    " if is_last else "│   ")
            self._visualize_node(
                tree, child.id, lines, child_prefix, 
                is_child_last, depth + 1, max_depth
            )
    
    def to_dict(self, tree_id: str) -> Dict[str, Any]:
        """Serialize tree to dictionary."""
        tree = self.trees.get(tree_id)
        if not tree:
            return {}
        
        return {
            "id": tree.id,
            "mission_id": tree.mission_id,
            "name": tree.name,
            "description": tree.description,
            "root_id": tree.root_id,
            "created_at": tree.created_at.isoformat(),
            "updated_at": tree.updated_at.isoformat(),
            "nodes": {
                nid: {
                    "id": n.id,
                    "name": n.name,
                    "description": n.description,
                    "node_type": n.node_type.value,
                    "status": n.status.value,
                    "parent_id": n.parent_id,
                    "children_ids": n.children_ids,
                    "action_name": n.action_name,
                    "action_params": n.action_params,
                    "priority": n.priority,
                    "attempts": n.attempts,
                    "result": str(n.result)[:100] if n.result else None,
                    "error": n.error,
                    "dependencies": list(n.dependencies),
                }
                for nid, n in tree.nodes.items()
            },
            "execution_order": tree.execution_order,
            "completion_percentage": tree.completion_percentage,
        }


# =============================================================================
# TREE TRAVERSER
# =============================================================================

class TreeTraverser:
    """
    Utilities for traversing goal trees.
    
    Provides iteration patterns for different traversal strategies.
    """
    
    @staticmethod
    def depth_first(tree: GoalTree, start_id: Optional[str] = None):
        """Depth-first traversal generator."""
        start_id = start_id or tree.root_id
        visited = set()
        stack = [start_id]
        
        while stack:
            node_id = stack.pop()
            if node_id in visited:
                continue
            
            visited.add(node_id)
            node = tree.get_node(node_id)
            if node:
                yield node
                # Add children in reverse order for correct DFS
                for child_id in reversed(node.children_ids):
                    if child_id not in visited:
                        stack.append(child_id)
    
    @staticmethod
    def breadth_first(tree: GoalTree, start_id: Optional[str] = None):
        """Breadth-first traversal generator."""
        from collections import deque
        
        start_id = start_id or tree.root_id
        visited = set()
        queue = deque([start_id])
        
        while queue:
            node_id = queue.popleft()
            if node_id in visited:
                continue
            
            visited.add(node_id)
            node = tree.get_node(node_id)
            if node:
                yield node
                for child_id in node.children_ids:
                    if child_id not in visited:
                        queue.append(child_id)
    
    @staticmethod
    def leaves_only(tree: GoalTree):
        """Iterate over leaf nodes only."""
        for node in tree.nodes.values():
            if node.is_leaf:
                yield node
    
    @staticmethod
    def by_status(tree: GoalTree, status: GoalStatus):
        """Iterate over nodes with a specific status."""
        for node in tree.nodes.values():
            if node.status == status:
                yield node
    
    @staticmethod
    def execution_order(tree: GoalTree):
        """Iterate in computed execution order."""
        for node_id in tree.execution_order:
            node = tree.get_node(node_id)
            if node:
                yield node
