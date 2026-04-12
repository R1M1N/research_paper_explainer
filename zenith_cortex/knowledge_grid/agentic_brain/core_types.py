"""
🧠 AgenticBrain - Type Definitions
===================================

Core types for the AgenticBrain module:
- Goal decomposition trees (AND/OR semantics)
- Mission intents and objectives
- Failure types and recovery strategies
- MCTS node statistics

These types form the foundation of ZenithOS's autonomous decision-making system.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import (
    Any,
    Callable,
    Coroutine,
    Dict,
    List,
    Optional,
    Set,
    Tuple,
    Union,
    TypeVar,
    Generic,
)

# Type variable for generic results
T = TypeVar('T')


# =============================================================================
# ENUMERATIONS
# =============================================================================

class GoalNodeType(Enum):
    """
    Types of nodes in the goal decomposition tree.
    
    - AND: All children must succeed for parent to succeed
    - OR: At least one child must succeed
    - LEAF: Executable atomic action (no children)
    - SEQUENCE: Children must execute in order (special AND)
    - PARALLEL: Children can execute concurrently (special AND)
    """
    AND = "and"
    OR = "or"
    LEAF = "leaf"
    SEQUENCE = "sequence"
    PARALLEL = "parallel"


class GoalStatus(Enum):
    """Status of a goal node in the tree."""
    PENDING = "pending"           # Not yet started
    READY = "ready"               # Dependencies met, ready to execute
    IN_PROGRESS = "in_progress"   # Currently executing
    COMPLETED = "completed"       # Successfully completed
    FAILED = "failed"             # Failed after all retries
    SKIPPED = "skipped"           # Skipped (OR sibling succeeded)
    HEALING = "healing"           # Recovery in progress
    BLOCKED = "blocked"           # Waiting for dependency
    CANCELLED = "cancelled"       # Cancelled by user or parent failure


class FailureType(Enum):
    """Classification of failure types for diagnosis and recovery."""
    # Network/Resource Failures
    TIMEOUT = "timeout"
    CONNECTION_ERROR = "connection_error"
    RESOURCE_UNAVAILABLE = "resource_unavailable"
    RATE_LIMITED = "rate_limited"
    
    # Authentication Failures
    AUTHENTICATION_FAILED = "authentication_failed"
    AUTHORIZATION_DENIED = "authorization_denied"
    SESSION_EXPIRED = "session_expired"
    
    # Content Failures
    CONTENT_NOT_FOUND = "content_not_found"
    CONTENT_MISMATCH = "content_mismatch"
    EXTRACTION_FAILED = "extraction_failed"
    PARSING_ERROR = "parsing_error"
    
    # Validation Failures
    VALIDATION_FAILED = "validation_failed"
    QUALITY_THRESHOLD_NOT_MET = "quality_threshold_not_met"
    
    # Dependency Failures
    DEPENDENCY_FAILED = "dependency_failed"
    PREREQUISITE_NOT_MET = "prerequisite_not_met"
    
    # System Failures
    RESOURCE_EXHAUSTED = "resource_exhausted"
    INTERNAL_ERROR = "internal_error"
    
    # Unknown
    UNKNOWN = "unknown"


class FailureSeverity(Enum):
    """Severity levels for failures."""
    LOW = 1       # Recoverable, minor impact
    MEDIUM = 2    # Significant but manageable
    HIGH = 3      # Major impact, needs attention
    CRITICAL = 4  # Mission-threatening, immediate action


class RecoveryAction(Enum):
    """Types of recovery actions."""
    RETRY = "retry"                     # Simple retry
    RETRY_WITH_BACKOFF = "retry_backoff"  # Retry with exponential backoff
    ALTERNATIVE_SOURCE = "alt_source"   # Try different source
    ALTERNATIVE_METHOD = "alt_method"   # Try different extraction method
    PARAMETER_ADJUSTMENT = "param_adj"  # Adjust parameters and retry
    SKIP_AND_CONTINUE = "skip"          # Skip this goal, continue mission
    PARTIAL_ACCEPT = "partial"          # Accept partial results
    DECOMPOSE_FURTHER = "decompose"     # Break into smaller tasks
    ESCALATE = "escalate"               # Request human intervention
    ABORT_GRACEFULLY = "abort"          # Cancel mission with cleanup


class MissionPriority(Enum):
    """Priority levels for missions."""
    BACKGROUND = 1    # Low priority, can be deferred
    NORMAL = 2        # Standard priority
    HIGH = 3          # Elevated priority
    CRITICAL = 4      # Highest priority, preempt others
    REAL_TIME = 5     # Immediate execution required


class IntentType(Enum):
    """Types of user intents."""
    RESEARCH = "research"           # Find information/papers
    ACQUISITION = "acquisition"     # Download/collect resources
    ANALYSIS = "analysis"           # Analyze/process data
    MONITORING = "monitoring"       # Watch for changes
    SYNTHESIS = "synthesis"         # Combine/create from sources
    VERIFICATION = "verification"   # Fact-check/validate
    EXPLORATION = "exploration"     # Open-ended discovery


class ConstraintType(Enum):
    """Types of constraints on missions."""
    TEMPORAL = "temporal"       # Time-related (recent, before, after)
    QUALITY = "quality"         # Quality thresholds
    QUANTITY = "quantity"       # Min/max counts
    SOURCE = "source"           # Source restrictions
    FORMAT = "format"           # Output format requirements
    BUDGET = "budget"           # Resource budget (time, API calls)
    SCOPE = "scope"             # Scope limitations


# =============================================================================
# GOAL TREE TYPES
# =============================================================================

@dataclass
class GoalNode:
    """
    A node in the goal decomposition tree.
    
    Supports AND/OR semantics for hierarchical planning:
    - AND nodes require ALL children to succeed
    - OR nodes require AT LEAST ONE child to succeed
    - LEAF nodes are executable atomic actions
    
    Also includes MCTS statistics for tactical planning.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    description: str = ""
    node_type: GoalNodeType = GoalNodeType.LEAF
    status: GoalStatus = GoalStatus.PENDING
    
    # Tree structure
    parent_id: Optional[str] = None
    children_ids: List[str] = field(default_factory=list)
    
    # Execution metadata
    action_name: Optional[str] = None  # Name of action to execute
    action_params: Dict[str, Any] = field(default_factory=dict)
    
    # Planning estimates
    priority: float = 1.0              # Higher = more important
    estimated_cost: float = 1.0        # Resource cost estimate
    estimated_time_seconds: float = 10.0  # Time estimate
    success_probability: float = 0.8   # Prior success estimate
    
    # Execution state
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    attempts: int = 0
    max_attempts: int = 3
    
    # Results
    result: Optional[Any] = None
    error: Optional[str] = None
    confidence: float = 0.0
    
    # MCTS statistics (for tactical planning)
    visits: int = 0
    total_reward: float = 0.0
    
    # Dependencies (other node IDs that must complete first)
    dependencies: Set[str] = field(default_factory=set)
    
    @property
    def is_leaf(self) -> bool:
        return self.node_type == GoalNodeType.LEAF
    
    @property
    def is_complete(self) -> bool:
        return self.status == GoalStatus.COMPLETED
    
    @property
    def is_failed(self) -> bool:
        return self.status == GoalStatus.FAILED
    
    @property
    def is_terminal(self) -> bool:
        return self.status in (GoalStatus.COMPLETED, GoalStatus.FAILED, 
                               GoalStatus.SKIPPED, GoalStatus.CANCELLED)
    
    @property
    def can_retry(self) -> bool:
        return self.attempts < self.max_attempts
    
    @property
    def average_reward(self) -> float:
        return self.total_reward / max(1, self.visits)
    
    @property
    def ucb1_score(self) -> float:
        """UCB1 score for MCTS selection (requires parent visits)."""
        if self.visits == 0:
            return float('inf')  # Unexplored nodes have infinite priority
        return self.average_reward
    
    def calculate_ucb1(self, parent_visits: int, exploration_constant: float = 1.414) -> float:
        """Calculate UCB1 score with parent context."""
        import math
        if self.visits == 0:
            return float('inf')
        exploitation = self.average_reward
        exploration = exploration_constant * math.sqrt(math.log(parent_visits) / self.visits)
        return exploitation + exploration


@dataclass
class GoalTree:
    """
    Complete goal decomposition tree.
    
    Represents a hierarchical plan for achieving a mission,
    with AND/OR semantics and execution tracking.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    mission_id: str = ""
    root_id: str = ""
    nodes: Dict[str, GoalNode] = field(default_factory=dict)
    
    # Tree metadata
    name: str = ""
    description: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    
    # Execution state
    current_focus: Optional[str] = None  # Currently executing node
    execution_order: List[str] = field(default_factory=list)  # Order of execution
    
    @property
    def root(self) -> Optional[GoalNode]:
        return self.nodes.get(self.root_id)
    
    @property
    def completion_percentage(self) -> float:
        if not self.nodes:
            return 0.0
        completed = sum(1 for n in self.nodes.values() if n.is_terminal)
        return completed / len(self.nodes) * 100
    
    @property
    def leaf_count(self) -> int:
        return sum(1 for n in self.nodes.values() if n.is_leaf)
    
    @property
    def completed_leaves(self) -> int:
        return sum(1 for n in self.nodes.values() 
                   if n.is_leaf and n.is_complete)
    
    def add_node(self, node: GoalNode, parent_id: Optional[str] = None) -> str:
        """Add a node to the tree."""
        if parent_id:
            node.parent_id = parent_id
            if parent_id in self.nodes:
                self.nodes[parent_id].children_ids.append(node.id)
        self.nodes[node.id] = node
        self.updated_at = datetime.utcnow()
        return node.id
    
    def get_node(self, node_id: str) -> Optional[GoalNode]:
        """Get a node by ID."""
        return self.nodes.get(node_id)
    
    def get_children(self, node_id: str) -> List[GoalNode]:
        """Get children of a node."""
        node = self.nodes.get(node_id)
        if not node:
            return []
        return [self.nodes[cid] for cid in node.children_ids if cid in self.nodes]
    
    def get_parent(self, node_id: str) -> Optional[GoalNode]:
        """Get parent of a node."""
        node = self.nodes.get(node_id)
        if not node or not node.parent_id:
            return None
        return self.nodes.get(node.parent_id)
    
    def get_path_to_root(self, node_id: str) -> List[GoalNode]:
        """Get path from node to root."""
        path = []
        current = self.nodes.get(node_id)
        while current:
            path.append(current)
            current = self.get_parent(current.id)
        return path
    
    def get_executable_leaves(self) -> List[GoalNode]:
        """Get leaf nodes that are ready to execute."""
        executable = []
        for node in self.nodes.values():
            if not node.is_leaf:
                continue
            if node.status != GoalStatus.PENDING and node.status != GoalStatus.READY:
                continue
            # Check dependencies
            deps_met = all(
                self.nodes.get(dep_id, GoalNode()).is_complete
                for dep_id in node.dependencies
            )
            if deps_met:
                node.status = GoalStatus.READY
                executable.append(node)
        return sorted(executable, key=lambda n: -n.priority)
    
    def propagate_status(self, node_id: str):
        """Propagate status changes up the tree (AND/OR semantics)."""
        node = self.nodes.get(node_id)
        if not node or not node.parent_id:
            return
        
        parent = self.nodes.get(node.parent_id)
        if not parent:
            return
        
        children = self.get_children(parent.id)
        child_statuses = [c.status for c in children]
        
        if parent.node_type == GoalNodeType.AND or parent.node_type == GoalNodeType.SEQUENCE:
            # AND: All must complete, any failure = parent failure
            if all(s == GoalStatus.COMPLETED for s in child_statuses):
                parent.status = GoalStatus.COMPLETED
                parent.completed_at = datetime.utcnow()
            elif any(s == GoalStatus.FAILED for s in child_statuses):
                parent.status = GoalStatus.FAILED
            elif any(s == GoalStatus.IN_PROGRESS for s in child_statuses):
                parent.status = GoalStatus.IN_PROGRESS
        
        elif parent.node_type == GoalNodeType.OR:
            # OR: Any success = parent success, all fail = parent failure
            if any(s == GoalStatus.COMPLETED for s in child_statuses):
                parent.status = GoalStatus.COMPLETED
                parent.completed_at = datetime.utcnow()
                # Mark other pending children as skipped
                for child in children:
                    if child.status == GoalStatus.PENDING:
                        child.status = GoalStatus.SKIPPED
            elif all(s == GoalStatus.FAILED for s in child_statuses):
                parent.status = GoalStatus.FAILED
            elif any(s == GoalStatus.IN_PROGRESS for s in child_statuses):
                parent.status = GoalStatus.IN_PROGRESS
        
        # Recursively propagate up
        self.propagate_status(parent.id)


# =============================================================================
# MISSION INTENT TYPES
# =============================================================================

@dataclass
class Objective:
    """A single objective within a mission."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    type: str = ""  # FIND, FILTER, PRIORITIZE, DOWNLOAD, ANALYZE, etc.
    target: str = ""  # What to act on
    qualifiers: List[str] = field(default_factory=list)  # Modifiers
    parameters: Dict[str, Any] = field(default_factory=dict)
    priority: int = 1  # Higher = more important


@dataclass
class Constraint:
    """A constraint on mission execution."""
    type: ConstraintType = ConstraintType.QUALITY
    name: str = ""
    value: Any = None
    operator: str = "eq"  # eq, gt, lt, gte, lte, in, not_in, contains


@dataclass
class SuccessCriteria:
    """Criteria for mission success."""
    min_results: int = 1
    min_relevance: float = 0.5
    required_fields: List[str] = field(default_factory=list)
    max_time_seconds: Optional[float] = None
    custom_validators: List[str] = field(default_factory=list)


@dataclass
class MissionIntent:
    """
    Parsed representation of a user's mission request.
    
    Transforms natural language into structured objectives,
    constraints, and success criteria.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    raw_input: str = ""
    intent_type: IntentType = IntentType.RESEARCH
    
    # What to achieve
    primary_goal: str = ""
    objectives: List[Objective] = field(default_factory=list)
    
    # How to achieve it
    constraints: List[Constraint] = field(default_factory=list)
    success_criteria: SuccessCriteria = field(default_factory=SuccessCriteria)
    
    # Additional context
    entities: List[str] = field(default_factory=list)  # Extracted entities
    keywords: List[str] = field(default_factory=list)  # Key terms
    seed_urls: List[str] = field(default_factory=list)  # Starting points
    
    # Priority and scheduling
    priority: MissionPriority = MissionPriority.NORMAL
    deadline: Optional[datetime] = None
    
    # Parsing metadata
    confidence: float = 0.0
    parsed_at: datetime = field(default_factory=datetime.utcnow)


# =============================================================================
# FAILURE & RECOVERY TYPES
# =============================================================================

@dataclass
class Failure:
    """
    Detected failure with full context for diagnosis.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    type: FailureType = FailureType.UNKNOWN
    severity: FailureSeverity = FailureSeverity.MEDIUM
    
    # Where the failure occurred
    node_id: str = ""
    mission_id: str = ""
    action_name: str = ""
    
    # Failure details
    error_message: str = ""
    error_code: Optional[str] = None
    stack_trace: Optional[str] = None
    
    # Context at time of failure
    context: Dict[str, Any] = field(default_factory=dict)
    input_parameters: Dict[str, Any] = field(default_factory=dict)
    partial_result: Optional[Any] = None
    
    # Timing
    occurred_at: datetime = field(default_factory=datetime.utcnow)
    attempt_number: int = 1
    
    # Diagnosis
    diagnosed: bool = False
    root_cause: Optional[str] = None
    contributing_factors: List[str] = field(default_factory=list)


@dataclass
class RecoveryStrategy:
    """
    A strategy for recovering from a specific failure.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    description: str = ""
    
    # What this strategy handles
    failure_types: List[FailureType] = field(default_factory=list)
    
    # Recovery action
    action: RecoveryAction = RecoveryAction.RETRY
    action_params: Dict[str, Any] = field(default_factory=dict)
    
    # Execution
    max_attempts: int = 3
    timeout_seconds: float = 30.0
    backoff_multiplier: float = 2.0
    
    # Expected outcomes
    success_probability: float = 0.7
    estimated_time_seconds: float = 10.0
    
    # Fallback
    fallback_strategy_id: Optional[str] = None
    
    # Historical performance
    times_used: int = 0
    times_succeeded: int = 0
    
    @property
    def historical_success_rate(self) -> float:
        if self.times_used == 0:
            return self.success_probability
        return self.times_succeeded / self.times_used


@dataclass
class RecoveryResult:
    """Result of a recovery attempt."""
    strategy_id: str
    success: bool
    attempts_made: int
    total_time_seconds: float
    
    # What was recovered
    recovered_result: Optional[Any] = None
    
    # What failed
    final_error: Optional[str] = None
    
    # Next steps
    fallback_used: bool = False
    escalation_needed: bool = False


# =============================================================================
# EXECUTION TYPES
# =============================================================================

@dataclass
class ActionPlan:
    """
    Executable sequence of actions derived from goal tree.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    mission_id: str = ""
    
    # Ordered actions
    actions: List[str] = field(default_factory=list)  # Node IDs in execution order
    
    # Planning metadata
    estimated_total_time: float = 0.0
    estimated_total_cost: float = 0.0
    confidence: float = 0.0
    
    # MCTS statistics
    mcts_iterations: int = 0
    mcts_simulations: int = 0
    
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class ExecutionResult:
    """Result of executing an action."""
    node_id: str
    action_name: str
    
    # Outcome
    success: bool
    result: Optional[Any] = None
    error: Optional[str] = None
    
    # Metrics
    execution_time_seconds: float = 0.0
    resource_usage: Dict[str, float] = field(default_factory=dict)
    
    # Confidence and quality
    confidence: float = 0.0
    quality_score: float = 0.0
    
    # For MCTS reward calculation
    reward: float = 0.0


@dataclass
class MissionState:
    """
    Current state of a mission execution.
    """
    mission_id: str
    intent: MissionIntent
    goal_tree: GoalTree
    
    # Progress
    status: GoalStatus = GoalStatus.PENDING
    current_node_id: Optional[str] = None
    completed_nodes: Set[str] = field(default_factory=set)
    failed_nodes: Set[str] = field(default_factory=set)
    
    # Results
    results: Dict[str, ExecutionResult] = field(default_factory=dict)
    
    # Failures and recovery
    failures: List[Failure] = field(default_factory=list)
    recovery_attempts: List[RecoveryResult] = field(default_factory=list)
    
    # Timing
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Budgets used
    time_used_seconds: float = 0.0
    api_calls_made: int = 0
    
    @property
    def progress_percentage(self) -> float:
        if not self.goal_tree.nodes:
            return 0.0
        total_leaves = self.goal_tree.leaf_count
        if total_leaves == 0:
            return 0.0
        completed = len([
            nid for nid in self.completed_nodes 
            if self.goal_tree.get_node(nid) and self.goal_tree.get_node(nid).is_leaf
        ])
        return completed / total_leaves * 100


# =============================================================================
# STRATEGIC MEMORY TYPES
# =============================================================================

@dataclass
class DomainReputation:
    """Reputation score for a domain/source."""
    domain: str
    
    # Performance metrics
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    
    # Quality metrics
    average_relevance: float = 0.0
    average_response_time_ms: float = 0.0
    
    # Reliability
    uptime_percentage: float = 100.0
    last_failure: Optional[datetime] = None
    consecutive_failures: int = 0
    
    # Calculated scores
    @property
    def success_rate(self) -> float:
        if self.total_requests == 0:
            return 0.5  # Prior
        return self.successful_requests / self.total_requests
    
    @property
    def reliability_score(self) -> float:
        return (self.success_rate * 0.6 + 
                self.uptime_percentage / 100 * 0.2 +
                min(1.0, self.average_relevance) * 0.2)


@dataclass
class SuccessPattern:
    """A pattern of success for reuse."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    
    # Pattern definition
    intent_type: IntentType = IntentType.RESEARCH
    objective_pattern: str = ""  # Regex or template
    
    # Successful approach
    recommended_sources: List[str] = field(default_factory=list)
    recommended_strategy: str = ""
    decomposition_template: Optional[str] = None
    
    # Performance
    times_used: int = 0
    times_succeeded: int = 0
    average_completion_time: float = 0.0
    
    @property
    def success_rate(self) -> float:
        if self.times_used == 0:
            return 0.5
        return self.times_succeeded / self.times_used


@dataclass
class FailurePattern:
    """A pattern of failure to avoid."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    
    # Pattern definition
    failure_type: FailureType = FailureType.UNKNOWN
    conditions: Dict[str, Any] = field(default_factory=dict)
    
    # What causes it
    trigger_actions: List[str] = field(default_factory=list)
    trigger_domains: List[str] = field(default_factory=list)
    
    # How to avoid/recover
    avoidance_strategy: Optional[str] = None
    best_recovery_strategy_id: Optional[str] = None
    
    # Statistics
    occurrences: int = 0
    recoveries: int = 0
    
    @property
    def recovery_rate(self) -> float:
        if self.occurrences == 0:
            return 0.0
        return self.recoveries / self.occurrences


# =============================================================================
# MCTS TYPES
# =============================================================================

@dataclass
class MCTSNode:
    """
    Node in the Monte Carlo Tree Search.
    
    Used for tactical planning and action selection.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    goal_node_id: str = ""  # Corresponding goal tree node
    
    # Tree structure
    parent_id: Optional[str] = None
    children_ids: List[str] = field(default_factory=list)
    
    # State representation
    state: Dict[str, Any] = field(default_factory=dict)
    action_taken: Optional[str] = None  # Action that led to this state
    
    # MCTS statistics
    visits: int = 0
    total_reward: float = 0.0
    
    # Expansion state
    is_fully_expanded: bool = False
    available_actions: List[str] = field(default_factory=list)
    tried_actions: Set[str] = field(default_factory=set)
    
    @property
    def average_reward(self) -> float:
        if self.visits == 0:
            return 0.0
        return self.total_reward / self.visits
    
    def ucb1(self, parent_visits: int, c: float = 1.414) -> float:
        """Calculate UCB1 score."""
        import math
        if self.visits == 0:
            return float('inf')
        exploitation = self.average_reward
        exploration = c * math.sqrt(math.log(parent_visits) / self.visits)
        return exploitation + exploration


@dataclass
class MCTSTree:
    """Complete MCTS tree for tactical planning."""
    root_id: str = ""
    nodes: Dict[str, MCTSNode] = field(default_factory=dict)
    
    # Search parameters
    exploration_constant: float = 1.414
    max_depth: int = 10
    
    # Statistics
    total_simulations: int = 0
    total_iterations: int = 0
    
    def add_node(self, node: MCTSNode, parent_id: Optional[str] = None) -> str:
        """Add a node to the tree."""
        if parent_id:
            node.parent_id = parent_id
            if parent_id in self.nodes:
                self.nodes[parent_id].children_ids.append(node.id)
        self.nodes[node.id] = node
        return node.id
    
    def get_best_action(self) -> Optional[str]:
        """Get the best action from root based on visit counts."""
        root = self.nodes.get(self.root_id)
        if not root or not root.children_ids:
            return None
        
        best_child = max(
            (self.nodes[cid] for cid in root.children_ids),
            key=lambda n: n.visits
        )
        return best_child.action_taken


# =============================================================================
# CALLBACK TYPES
# =============================================================================

# Type aliases for callbacks
ActionCallback = Callable[[str, Dict[str, Any]], Coroutine[Any, Any, ExecutionResult]]
ProgressCallback = Callable[[MissionState], None]
FailureCallback = Callable[[Failure], RecoveryStrategy]
