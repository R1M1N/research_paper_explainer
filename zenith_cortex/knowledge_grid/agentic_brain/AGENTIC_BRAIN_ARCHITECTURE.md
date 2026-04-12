# 🧠 AgenticBrain - Architecture & Research Document

> **The Strategic Intelligence Layer for ZenithOS Knowledge Grid**
> 
> Version: 1.0.0 | Date: 2026-02-06 | Status: Implementation Ready

---

## 📋 Executive Summary

**AgenticBrain** is the autonomous decision-making core of ZenithOS's Knowledge Grid. It transforms high-level intents into executable mission plans, adapts to failures in real-time, and learns from every interaction.

### Core Capabilities

| Capability | Description | Research Basis |
|------------|-------------|----------------|
| **Goal Decomposition Tree** | Hierarchical task breakdown with AND/OR semantics | HTN Planning, Tree of Thoughts |
| **Tactical Pivoting Logic** | Dynamic replanning using MCTS-inspired search | AlphaZero, R-MCTS |
| **Self-Healing Recovery** | Autonomous failure detection and mission repair | Self-healing AI (76.5% success rate) |

---

## 🔬 State-of-the-Art Research (2024-2025)

### Goal Decomposition Methods

| Method | Description | Application |
|--------|-------------|-------------|
| **Hierarchical Task Networks (HTN)** | Top-down decomposition using method templates | Classical AI planning |
| **Tree of Thoughts (ToT)** | LLM-based branching exploration | Complex reasoning |
| **ReAcTree** | Dynamic task tree for multi-agent expansion | Agent orchestration |
| **HiPlan** | Adaptive global-local guidance | Navigation & planning |

**Key Insight:** Interleaved decomposition (plan 1-2 steps, execute, replan) outperforms full upfront planning in dynamic environments.

### Tactical Pivoting Methods

| Method | Description | Advantage |
|--------|-------------|-----------|
| **Monte Carlo Tree Search (MCTS)** | Simulation-based search with UCB balancing | Exploration/exploitation balance |
| **Reflective MCTS (R-MCTS)** | Contrastive learning from past failures | Faster search convergence |
| **Policy Gradient + MCTS** | Neural network guided tree expansion | Efficient pruning |

**Key Insight:** MCTS naturally supports replanning by focusing on immediate decisions and re-searching after action execution.

### Self-Healing Systems

| System | Success Rate | Approach |
|--------|--------------|----------|
| **Google Vertex AI Self-Healing Plugins** | Production-grade | Automatic retry with alternatives |
| **Autonomous Remediation Agents** | 76.5% | Root cause → corrective action |
| **Self-Debugging Judge Agents** | Research | Reasoning-based failure identification |

**Key Insight:** Effective self-healing requires: (1) Real-time monitoring, (2) Root cause diagnosis, (3) Corrective action planning, (4) Rollback capability.

---

## 🏗️ Architecture Design

### High-Level Structure

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                            AGENTIC BRAIN                                      │
│                                                                               │
│  ┌─────────────────────────────────────────────────────────────────────────┐ │
│  │                         MISSION CONTROLLER                               │ │
│  │                                                                          │ │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐ │ │
│  │  │ Intent      │  │ Goal Tree   │  │ Tactical    │  │ Self-Healing    │ │ │
│  │  │ Analyzer    │  │ Manager     │  │ Planner     │  │ Engine          │ │ │
│  │  │             │  │             │  │             │  │                 │ │ │
│  │  │ NL → Goals  │  │ AND/OR Tree │  │ MCTS Search │  │ Detect → Heal   │ │ │
│  │  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └────────┬────────┘ │ │
│  │         │                 │                │                  │          │ │
│  │         └─────────────────┴────────────────┴──────────────────┘          │ │
│  │                                    │                                      │ │
│  └────────────────────────────────────┼──────────────────────────────────────┘ │
│                                       │                                       │
│  ┌────────────────────────────────────┼──────────────────────────────────────┐ │
│  │                         STRATEGIC MEMORY                                  │ │
│  │                                    │                                      │ │
│  │  ┌──────────────┐  ┌──────────────┴─────────────┐  ┌───────────────────┐ │ │
│  │  │ Execution    │  │ Pattern                     │  │ Domain            │ │ │
│  │  │ History      │  │ Library                     │  │ Reputation        │ │ │
│  │  │              │  │                             │  │                   │ │ │
│  │  │ Past actions │  │ Success/failure patterns    │  │ Source quality    │ │ │
│  │  │ & outcomes   │  │ Reusable strategies         │  │ scores            │ │ │
│  │  └──────────────┘  └─────────────────────────────┘  └───────────────────┘ │ │
│  │                                                                           │ │
│  └───────────────────────────────────────────────────────────────────────────┘ │
│                                                                               │
└───────────────────────────────────────────────────────────────────────────────┘
```

### Component Details

#### 1. Intent Analyzer

**Purpose:** Parse natural language into structured mission goals.

**Input:**
```
"Find all recent papers on autonomous web agents with code implementations,
 prioritize those with benchmark results on WebArena"
```

**Output:**
```python
MissionIntent(
    primary_goal="RESEARCH_DISCOVERY",
    objectives=[
        Objective(type="FIND", target="papers", qualifiers=["recent", "autonomous web agents"]),
        Objective(type="FILTER", criteria="has_code_implementation"),
        Objective(type="PRIORITIZE", criteria="WebArena benchmark results"),
    ],
    constraints=[
        Constraint(type="TEMPORAL", value="recent"),
        Constraint(type="QUALITY", value="has_code"),
    ],
    success_criteria=SuccessCriteria(
        min_results=10,
        min_relevance=0.8,
        required_fields=["code_url", "benchmark_scores"],
    ),
)
```

#### 2. Goal Tree Manager

**Purpose:** Decompose objectives into hierarchical AND/OR goal trees.

**Tree Semantics:**
- **AND-Node:** All children must succeed for parent to succeed
- **OR-Node:** At least one child must succeed for parent to succeed
- **LEAF-Node:** Executable action or atomic goal

**Example Decomposition:**

```
MISSION: "Find autonomous web agent papers with code"
    │
    ├── [AND] Research Phase
    │   ├── [OR] Source Discovery
    │   │   ├── [LEAF] Query arXiv cs.AI
    │   │   ├── [LEAF] Query Semantic Scholar
    │   │   └── [LEAF] Query Papers With Code
    │   │
    │   ├── [AND] Content Processing
    │   │   ├── [LEAF] Download papers
    │   │   ├── [LEAF] Extract code URLs
    │   │   └── [LEAF] Check benchmark mentions
    │   │
    │   └── [AND] Quality Filtering
    │       ├── [LEAF] Verify code exists
    │       └── [LEAF] Score relevance
    │
    └── [LEAF] Return Results
```

#### 3. Tactical Planner (MCTS-Based)

**Purpose:** Dynamic action selection using Monte Carlo Tree Search.

**Algorithm:**

```
MCTS_PLAN(goal_tree, state, budget):
    root = MCTSNode(state)
    
    WHILE budget remaining:
        # 1. SELECTION - Navigate to promising leaf
        node = SELECT(root, UCB1)
        
        # 2. EXPANSION - Add new action nodes
        IF node.is_expandable():
            node = EXPAND(node, goal_tree.available_actions(node.state))
        
        # 3. SIMULATION - Rollout to estimate value
        reward = SIMULATE(node, goal_tree)
        
        # 4. BACKPROPAGATION - Update ancestor statistics
        BACKPROPAGATE(node, reward)
    
    # Return best action sequence
    RETURN BEST_PATH(root)
```

**UCB1 Formula (Exploration vs Exploitation):**
```
UCB1(node) = Q(node) / N(node) + C * sqrt(ln(N(parent)) / N(node))

where:
  Q(node) = total reward accumulated
  N(node) = visit count
  C = exploration constant (√2 by default)
```

#### 4. Self-Healing Engine

**Purpose:** Detect failures and autonomously recover.

**Failure Types:**

| Failure Type | Detection | Recovery Strategy |
|--------------|-----------|-------------------|
| **Action Timeout** | Watchdog timer | Retry with backoff → Alternative action |
| **Resource Unavailable** | HTTP 4xx/5xx | Fallback source → Queue for retry |
| **Content Mismatch** | Semantic validation | Re-query with refined parameters |
| **Rate Limited** | 429 response | Exponential backoff → Source rotation |
| **Extraction Failed** | Empty result | Alternative extractor → Manual flag |

**Recovery Pipeline:**

```
DETECT_FAILURE(action, result):
    IF result.is_error OR result.is_empty OR result.confidence < threshold:
        failure = classify_failure(action, result)
        RETURN failure
    RETURN None

HEAL(failure, goal_tree, history):
    # 1. Diagnose root cause
    diagnosis = analyze_failure(failure, history)
    
    # 2. Generate recovery options
    options = generate_recovery_strategies(diagnosis, goal_tree)
    
    # 3. Rank by expected success
    ranked = rank_by_success_probability(options, history)
    
    # 4. Execute best option
    FOR strategy IN ranked:
        result = execute_strategy(strategy)
        IF result.is_success:
            log_success_pattern(failure, strategy)
            RETURN result
        ELSE:
            log_failure_pattern(failure, strategy)
    
    # 5. Escalate if all failed
    RETURN escalate_to_human(failure)
```

---

## 📁 Module Structure

```
agentic_brain/
├── __init__.py                    # Package exports
├── AGENTIC_BRAIN_ARCHITECTURE.md  # This document
│
├── types.py                       # Core type definitions
│   ├── MissionIntent              # Parsed user intent
│   ├── GoalNode                   # Node in goal tree
│   ├── GoalTree                   # Full decomposition tree
│   ├── ActionPlan                 # Executable action sequence
│   ├── ExecutionResult            # Action outcome
│   ├── FailureType                # Failure classification
│   └── RecoveryStrategy           # Healing approach
│
├── intent_analyzer.py             # Natural language → Intent
│   ├── IntentAnalyzer             # Main analyzer class
│   ├── ObjectiveExtractor         # Extract objectives
│   └── ConstraintParser           # Parse constraints
│
├── goal_tree.py                   # Hierarchical goal decomposition
│   ├── GoalDecomposer             # Decompose intent → tree
│   ├── GoalTreeManager            # Manage tree state
│   ├── TreeTraverser              # Navigate tree
│   └── DependencyResolver         # Resolve goal dependencies
│
├── tactical_planner.py            # MCTS-based planning
│   ├── MCTSPlanner                # Monte Carlo Tree Search
│   ├── MCTSNode                   # Tree node with statistics
│   ├── Simulator                  # Rollout simulation
│   └── ActionSelector             # UCB1-based selection
│
├── self_healing.py                # Failure detection & recovery
│   ├── FailureDetector            # Detect anomalies
│   ├── DiagnosticEngine           # Root cause analysis
│   ├── RecoveryPlanner            # Generate recovery options
│   └── HealingExecutor            # Execute recovery
│
├── strategic_memory.py            # Learning & persistence
│   ├── StrategicMemory            # Main memory class
│   ├── ExecutionHistory           # Past action log
│   ├── PatternLibrary             # Success/failure patterns
│   └── DomainReputation           # Source quality scores
│
├── mission_controller.py          # Main orchestrator
│   ├── MissionController          # High-level API
│   ├── MissionState               # Current execution state
│   └── ProgressTracker            # Track mission progress
│
└── utils.py                       # Utility functions
    ├── tree_visualizer            # Goal tree visualization
    ├── metrics                    # Success metrics
    └── serialization              # State persistence
```

---

## 🔧 Type Definitions

### Core Types

```python
@dataclass
class GoalNode:
    """A node in the goal decomposition tree."""
    id: str
    name: str
    description: str
    node_type: GoalNodeType  # AND, OR, LEAF
    status: GoalStatus  # PENDING, IN_PROGRESS, COMPLETED, FAILED
    parent_id: Optional[str]
    children_ids: List[str]
    
    # Execution metadata
    action: Optional[Callable]
    priority: float
    estimated_cost: float
    estimated_time: float
    
    # Results
    result: Optional[Any]
    error: Optional[str]
    attempts: int
    
    # MCTS statistics
    visits: int
    total_reward: float

class GoalNodeType(Enum):
    AND = "and"      # All children must succeed
    OR = "or"        # At least one child must succeed
    LEAF = "leaf"    # Executable action

class GoalStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    HEALING = "healing"

@dataclass
class GoalTree:
    """Complete goal decomposition tree."""
    root_id: str
    nodes: Dict[str, GoalNode]
    mission_id: str
    created_at: datetime
    
    # Tree state
    current_focus: Optional[str]  # Currently executing node
    completion_percentage: float
    
    # Methods
    def get_executable_leaves(self) -> List[GoalNode]: ...
    def get_path_to_root(self, node_id: str) -> List[GoalNode]: ...
    def propagate_status(self, node_id: str): ...
```

### Failure & Recovery Types

```python
class FailureType(Enum):
    TIMEOUT = "timeout"
    RESOURCE_UNAVAILABLE = "resource_unavailable"
    RATE_LIMITED = "rate_limited"
    AUTHENTICATION_FAILED = "authentication_failed"
    CONTENT_MISMATCH = "content_mismatch"
    EXTRACTION_FAILED = "extraction_failed"
    VALIDATION_FAILED = "validation_failed"
    DEPENDENCY_FAILED = "dependency_failed"
    UNKNOWN = "unknown"

@dataclass
class Failure:
    """Detected failure with context."""
    id: str
    type: FailureType
    node_id: str
    action: str
    error_message: str
    timestamp: datetime
    context: Dict[str, Any]
    severity: FailureSeverity  # LOW, MEDIUM, HIGH, CRITICAL
    
@dataclass
class RecoveryStrategy:
    """A strategy to recover from failure."""
    id: str
    name: str
    description: str
    failure_type: FailureType
    
    # Recovery action
    action: Callable
    parameters: Dict[str, Any]
    
    # Expected outcome
    success_probability: float
    estimated_time: float
    
    # Fallback
    fallback_strategy_id: Optional[str]
```

---

## 🔄 Execution Flow

### Main Loop

```
USER INTENT
    ↓
┌──────────────────┐
│ Intent Analyzer  │  Parse natural language
└────────┬─────────┘
         ↓
┌──────────────────┐
│ Goal Decomposer  │  Build AND/OR tree
└────────┬─────────┘
         ↓
┌──────────────────┐
│ MCTS Planner     │  Select optimal action sequence
└────────┬─────────┘
         ↓
    ┌────┴────┐
    ↓         ↓
EXECUTE   ←→  MONITOR
    ↓         ↓
    └────┬────┘
         ↓
    ┌────┴────┐
    ↓         ↓
SUCCESS?   FAILURE?
    ↓         ↓
UPDATE    SELF-HEAL
TREE         ↓
    ↓     RETRY
    └───────┬─────────┐
            ↓         ↓
      CONTINUE    ESCALATE
```

### Detailed Sequence

1. **Intent Analysis**
   - Parse user request into `MissionIntent`
   - Extract objectives, constraints, success criteria
   - Identify required capabilities

2. **Goal Decomposition**
   - Build hierarchical AND/OR goal tree
   - Assign priorities and cost estimates
   - Identify dependencies

3. **Tactical Planning**
   - MCTS search for optimal action sequence
   - Balance exploration vs exploitation
   - Consider resource budgets

4. **Execution Loop**
   - Execute selected actions
   - Monitor outcomes in real-time
   - Track progress toward goals

5. **Self-Healing**
   - Detect failures immediately
   - Diagnose root cause
   - Generate and execute recovery
   - Update patterns for learning

6. **Completion**
   - Verify all success criteria met
   - Compile results
   - Update strategic memory

---

## 📊 Success Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| **Mission Success Rate** | % of missions reaching all goals | > 85% |
| **First-Try Success** | Actions succeeding on first attempt | > 70% |
| **Recovery Success Rate** | Failed actions recovered | > 75% |
| **Mean Time to Recover** | Time from failure to recovery | < 30s |
| **Goal Tree Efficiency** | Useful actions / Total actions | > 0.6 |
| **Learning Improvement** | Success rate improvement over time | +5%/week |

---

## 🚀 Implementation Priority

### Phase 1: Core Infrastructure (Day 1-2)
1. `types.py` - All type definitions
2. `goal_tree.py` - Basic tree structures
3. `utils.py` - Utilities and helpers

### Phase 2: Goal Decomposition (Day 2-3)
1. `intent_analyzer.py` - Intent parsing
2. Expand `goal_tree.py` - Full decomposition

### Phase 3: Tactical Planning (Day 3-4)
1. `tactical_planner.py` - MCTS implementation
2. Action selection and simulation

### Phase 4: Self-Healing (Day 4-5)
1. `self_healing.py` - Failure detection and recovery
2. Recovery pattern library

### Phase 5: Memory & Orchestration (Day 5-6)
1. `strategic_memory.py` - Learning layer
2. `mission_controller.py` - Main orchestrator

---

## 📚 References

1. **HTN Planning**: ICAPS Workshop on Hierarchical Planning (HPlan 2025)
2. **Tree of Thoughts**: Wei et al. (2023)
3. **MCTS**: Coulom (2006), Silver et al. (2016, 2017)
4. **R-MCTS**: Reflective Monte Carlo Tree Search (2024)
5. **Self-Healing AI**: Google Vertex AI Agent Builder (2025)
6. **Agent-E Architecture**: Autonomous Web Agents (2024)

---

*Architecture Complete. Ready for Implementation.*
