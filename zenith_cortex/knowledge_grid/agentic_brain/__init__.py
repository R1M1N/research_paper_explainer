"""
🧠 AgenticBrain - Autonomous Mission Planning & Execution
==========================================================

A production-grade agentic AI system for ZenithOS's Knowledge Grid.

Core Capabilities:
- **Intent Analysis**: Natural language to structured mission planning
- **Goal Decomposition**: Hierarchical task networks with AND/OR semantics
- **Tactical Planning**: MCTS-based dynamic action selection
- **Self-Healing**: Autonomous failure detection, diagnosis, and recovery
- **Strategic Memory**: Long-term learning from experience

Quick Start:
    ```python
    from agentic_brain import create_agentic_brain, MissionConfig
    
    # Create brain instance
    brain = create_agentic_brain()
    
    # Register domain-specific actions
    brain.register_action("search_papers", search_papers_impl)
    brain.register_action("download_pdf", download_pdf_impl)
    
    # Execute mission
    result = await brain.execute_mission(
        "Find the latest papers on transformer architectures from arxiv"
    )
    
    print(f"Mission {result.status.value}: {result.progress_percentage}% complete")
    ```

Architecture:
    ```
    ┌─────────────────────────────────────────────────────────────┐
    │                     Mission Controller                       │
    │  ┌─────────────┐ ┌──────────────┐ ┌──────────────────────┐  │
    │  │   Intent    │ │  Goal Tree   │ │   Tactical Planner   │  │
    │  │  Analyzer   │ │   Manager    │ │       (MCTS)         │  │
    │  └─────────────┘ └──────────────┘ └──────────────────────┘  │
    │  ┌─────────────┐ ┌──────────────┐ ┌──────────────────────┐  │
    │  │ Self-Healing│ │  Strategic   │ │   Action Registry    │  │
    │  │   Engine    │ │   Memory     │ │     & Executor       │  │
    │  └─────────────┘ └──────────────┘ └──────────────────────┘  │
    └─────────────────────────────────────────────────────────────┘
    ```

Module Structure:
- types.py: Core type definitions (GoalNode, MissionIntent, Failure, etc.)
- intent_analyzer.py: NL parsing and intent classification
- goal_tree.py: Hierarchical goal decomposition (HTN-style)
- tactical_planner.py: MCTS-based planning and pivoting
- self_healing.py: Failure detection, diagnosis, and recovery
- strategic_memory.py: Learning and pattern recognition
- mission_controller.py: Main orchestration layer
"""

__version__ = "0.1.0"
__author__ = "ZenithOS Team"

# =============================================================================
# CORE TYPES
# =============================================================================

from .core_types import (
    # Enumerations
    GoalNodeType,
    GoalStatus,
    FailureType,
    FailureSeverity,
    RecoveryAction,
    MissionPriority,
    IntentType,
    ConstraintType,
    
    # Goal Tree Types
    GoalNode,
    GoalTree,
    
    # Mission Intent Types
    Objective,
    Constraint,
    SuccessCriteria,
    MissionIntent,
    
    # Failure & Recovery Types
    Failure,
    RecoveryStrategy,
    RecoveryResult,
    
    # Execution Types
    ActionPlan,
    ExecutionResult,
    MissionState,
    
    # Strategic Types
    DomainReputation,
    SuccessPattern,
    FailurePattern,
    
    # MCTS Types
    MCTSNode,
    MCTSTree,
    
    # Callback Types
    ActionCallback,
    ProgressCallback,
    FailureCallback,
)

# =============================================================================
# INTENT ANALYSIS
# =============================================================================

from .intent_analyzer import (
    IntentAnalyzer,
    IntentClassifier,
    ObjectiveExtractor,
    ConstraintParser,
    EntityExtractor,
    SeedURLGenerator,
)

# =============================================================================
# GOAL TREE MANAGEMENT
# =============================================================================

from .goal_tree import (
    GoalTreeManager,
    GoalDecomposer,
    DecompositionLibrary,
    DecompositionMethod,
    TreeTraverser,
)

# =============================================================================
# TACTICAL PLANNING
# =============================================================================

from .tactical_planner import (
    TacticalPlanner,
    MCTSPlanner,
    MCTSConfig,
    TacticalPivotEngine,
    PivotDecision,
    
    # Selection Strategies
    SelectionStrategy,
    UCB1Selection,
    UCB1TunedSelection,
    PUCTSelection,
    
    # Simulation Policies
    SimulationPolicy,
    RandomRolloutPolicy,
    HeuristicRolloutPolicy,
    NeuralRolloutPolicy,
)

# =============================================================================
# SELF-HEALING
# =============================================================================

from .self_healing import (
    SelfHealingEngine,
    FailureDetector,
    FailureSignature,
    DiagnosticEngine,
    Diagnosis,
    RecoveryPlanner,
    HealingExecutor,
)

# =============================================================================
# STRATEGIC MEMORY
# =============================================================================

from .strategic_memory import (
    StrategicMemory,
    DomainReputationTracker,
    SuccessPatternLearner,
    FailurePatternLearner,
    SemanticDeduplicator,
    AnalyticsEngine,
    MissionAnalytics,
)

# =============================================================================
# SF-CYCLE BRIDGE & SYNTHESIS
# =============================================================================

from .sf_cycle_bridge import (
    SFCycleBridge,
    VectorStoreProtocol,
    LocalVectorStore,
    UtilityScore,
    UtilityScoringDimension,
    FeatureSpec,
    FeatureCategory,
    ResearchToFeatureConverter,
    SynthesisTrigger,
)

# =============================================================================
# MISSION CONTROL
# =============================================================================

from .mission_controller import (
    MissionController,
    MissionConfig,
    ActionRegistry,
    MissionExecutor,
    create_agentic_brain,
)

# =============================================================================
# CONVENIENCE EXPORTS
# =============================================================================

# Primary entry point
AgenticBrain = MissionController

# Factory function
create_brain = create_agentic_brain

# =============================================================================
# __all__ DEFINITION
# =============================================================================

__all__ = [
    # Version
    "__version__",
    
    # Main Classes
    "AgenticBrain",
    "MissionController",
    "create_agentic_brain",
    "create_brain",
    
    # Configuration
    "MissionConfig",
    "MCTSConfig",
    
    # Enums
    "GoalNodeType",
    "GoalStatus",
    "FailureType",
    "FailureSeverity",
    "RecoveryAction",
    "MissionPriority",
    "IntentType",
    "ConstraintType",
    
    # Core Types
    "GoalNode",
    "GoalTree",
    "Objective",
    "Constraint",
    "SuccessCriteria",
    "MissionIntent",
    "Failure",
    "RecoveryStrategy",
    "RecoveryResult",
    "ActionPlan",
    "ExecutionResult",
    "MissionState",
    "DomainReputation",
    "SuccessPattern",
    "FailurePattern",
    "MCTSNode",
    "MCTSTree",
    "PivotDecision",
    "Diagnosis",
    "MissionAnalytics",
    
    # Intent Analysis
    "IntentAnalyzer",
    "IntentClassifier",
    "ObjectiveExtractor",
    "ConstraintParser",
    "EntityExtractor",
    "SeedURLGenerator",
    
    # Goal Tree
    "GoalTreeManager",
    "GoalDecomposer",
    "DecompositionLibrary",
    "DecompositionMethod",
    "TreeTraverser",
    
    # Tactical Planning
    "TacticalPlanner",
    "MCTSPlanner",
    "TacticalPivotEngine",
    "SelectionStrategy",
    "UCB1Selection",
    "UCB1TunedSelection",
    "PUCTSelection",
    "SimulationPolicy",
    "RandomRolloutPolicy",
    "HeuristicRolloutPolicy",
    "NeuralRolloutPolicy",
    
    # Self-Healing
    "SelfHealingEngine",
    "FailureDetector",
    "FailureSignature",
    "DiagnosticEngine",
    "RecoveryPlanner",
    "HealingExecutor",
    
    # Strategic Memory
    "StrategicMemory",
    "DomainReputationTracker",
    "SuccessPatternLearner",
    "FailurePatternLearner",
    "SemanticDeduplicator",
    "AnalyticsEngine",
    
    # Execution
    "ActionRegistry",
    "MissionExecutor",
    
    # Callbacks
    "ActionCallback",
    "ProgressCallback",
    "FailureCallback",
]
