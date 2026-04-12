"""
🧠 RPE Agentic Brain - Core Types
===================================

Core types for the AgenticBrain module adapted for research paper explainer:
- Goal decomposition trees (AND/OR semantics)
- Mission intents and objectives
- Failure types and recovery strategies
- MCTS node statistics
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import (
    Any,
    Dict,
    List,
    Optional,
    Set,
    TypeVar,
)

# Type variable for generic results
T = TypeVar('T')

class GoalNodeType(Enum):
    """
    Types of nodes in the goal decomposition tree.
    """
    AND = "and"
    OR = "or"
    LEAF = "leaf"
    SEQUENCE = "sequence"
    PARALLEL = "parallel"

class GoalStatus(Enum):
    """Status of a goal node in the tree."""
    PENDING = "pending"
    READY = "ready"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    HEALING = "healing"
    BLOCKED = "blocked"
    CANCELLED = "cancelled"

class FailureType(Enum):
    """Classification of failure types."""
    TIMEOUT = "timeout"
    CONNECTION_ERROR = "connection_error"
    RESOURCE_UNAVAILABLE = "resource_unavailable"
    RATE_LIMITED = "rate_limited"
    AUTHENTICATION_FAILED = "authentication_failed"
    CONTENT_NOT_FOUND = "content_not_found"
    PARSING_ERROR = "parsing_error"
    VALIDATION_FAILED = "validation_failed"
    UNKNOWN = "unknown"

class IntentType(Enum):
    """Types of user intents."""
    RESEARCH = "research"
    ACQUISITION = "acquisition"
    ANALYSIS = "analysis"
    SYNTHESIS = "synthesis"

@dataclass
class GoalNode:
    """
    A node in the goal decomposition tree.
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
    action_name: Optional[str] = None
    action_params: Dict[str, Any] = field(default_factory=dict)
    
    # Planning
    priority: float = 1.0
    success_probability: float = 0.8
    
    # Execution state
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    attempts: int = 0
    max_attempts: int = 3
    
    # Results
    result: Optional[Any] = None
    error: Optional[str] = None
    
    # MCTS statistics
    visits: int = 0
    total_reward: float = 0.0
    
    # Dependencies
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
    def average_reward(self) -> float:
        return self.total_reward / max(1, self.visits)

    @property
    def is_terminal(self) -> bool:
        """Check if the goal has reached a terminal state."""
        return self.status in [GoalStatus.COMPLETED, GoalStatus.FAILED, GoalStatus.SKIPPED]

@dataclass
class GoalTree:
    """
    Complete goal decomposition tree.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    mission_id: str = ""
    root_id: str = ""
    nodes: Dict[str, GoalNode] = field(default_factory=dict)
    
    # Tree metadata
    name: str = ""
    description: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    @property
    def root(self) -> Optional[GoalNode]:
        return self.nodes.get(self.root_id)

@dataclass
class MissionIntent:
    """
    Structured representation of a user's mission request.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    raw_input: str = ""
    intent_type: IntentType = IntentType.RESEARCH
    primary_goal: str = ""
    keywords: List[str] = field(default_factory=list)
    parsed_at: datetime = field(default_factory=datetime.utcnow)
