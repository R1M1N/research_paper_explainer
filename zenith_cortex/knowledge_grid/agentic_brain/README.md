# 🧠 AgenticBrain

**Autonomous Mission Planning & Execution for ZenithOS Knowledge Grid**

AgenticBrain is a production-grade agentic AI system that transforms natural language requests into executable mission plans, dynamically adapts to failures, and learns from experience.

---

## ✨ Key Features

### 🎯 Intent Analysis
- Natural language understanding with entity extraction
- Automatic constraint parsing (temporal, quality, quantity)
- Query expansion and seed URL generation
- Multi-intent classification (research, acquisition, monitoring, etc.)

### 🌳 Hierarchical Goal Decomposition
- HTN-style (Hierarchical Task Network) planning
- AND/OR semantics for flexible goal structures
- Automatic dependency resolution
- Customizable decomposition templates

### 🎮 MCTS Tactical Planning
- Monte Carlo Tree Search for action selection
- UCB1/UCT selection strategies
- Heuristic and neural rollout policies
- Dynamic replanning on failure
- Tactical pivoting for stuck situations

### 🔧 Self-Healing Engine
- Real-time failure detection with pattern matching
- Root cause diagnosis
- Automated recovery strategy generation
- Fallback chains with exponential backoff
- Learning from recovery outcomes

### 🧠 Strategic Memory
- Domain reputation tracking
- Success/failure pattern learning
- Semantic deduplication
- Historical performance analytics
- Persistent knowledge storage

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      Mission Controller                          │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                    User Request (NL)                        │ │
│  └──────────────────────────┬──────────────────────────────────┘ │
│                             ▼                                     │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                   Intent Analyzer                            │ │
│  │  • NL Classification    • Entity Extraction                 │ │
│  │  • Constraint Parsing   • Query Expansion                   │ │
│  └──────────────────────────┬──────────────────────────────────┘ │
│                             ▼                                     │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                  Goal Tree Manager                          │ │
│  │  • HTN Decomposition    • AND/OR Trees                      │ │
│  │  • Dependency Graph     • Status Propagation                │ │
│  └──────────────────────────┬──────────────────────────────────┘ │
│                             ▼                                     │
│  ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐ │
│  │ Tactical Planner │ │  Self-Healing    │ │ Strategic Memory │ │
│  │   (MCTS)         │ │    Engine        │ │   (Learning)     │ │
│  │ • Selection      │ │ • Detection      │ │ • Reputation     │ │
│  │ • Simulation     │ │ • Diagnosis      │ │ • Patterns       │ │
│  │ • Pivoting       │ │ • Recovery       │ │ • Deduplication  │ │
│  └────────┬─────────┘ └────────┬─────────┘ └────────┬─────────┘ │
│           └────────────────────┼────────────────────┘           │
│                                ▼                                 │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                   Action Executor                            │ │
│  │  • Parallel Execution   • Rate Limiting                     │ │
│  │  • Timeout Handling     • Result Processing                 │ │
│  └─────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### Basic Usage

```python
import asyncio
from agentic_brain import create_agentic_brain, MissionConfig, ExecutionResult

# Create brain instance
brain = create_agentic_brain()

# Register domain-specific actions
async def search_arxiv(name: str, params: dict) -> ExecutionResult:
    query = params.get("query", "")
    # ... actual implementation
    return ExecutionResult(
        node_id="",
        action_name=name,
        success=True,
        result={"papers": [...]}
    )

brain.register_action(
    "search_arxiv",
    search_arxiv,
    description="Search arXiv for papers",
    estimated_time=10.0,
    success_probability=0.9
)

# Execute a mission
async def main():
    result = await brain.execute_mission(
        "Find recent papers on transformer architectures with code from arxiv"
    )
    
    print(f"Status: {result.status.value}")
    print(f"Progress: {result.progress_percentage:.1f}%")
    print(f"Completed goals: {len(result.completed_nodes)}")

asyncio.run(main())
```

### With Custom Configuration

```python
from pathlib import Path

config = MissionConfig(
    # Execution limits
    max_time_seconds=1800,  # 30 minutes
    max_api_calls=500,
    max_concurrent_actions=10,
    
    # Planning parameters
    mcts_iterations=1000,
    mcts_time_seconds=20.0,
    
    # Self-healing
    auto_heal=True,
    max_recovery_attempts=5,
    
    # Callbacks
    on_progress=lambda state: print(f"Progress: {state.progress_percentage:.1f}%"),
)

brain = create_agentic_brain(
    config=config,
    memory_path=Path("./brain_memory.json")
)
```

### Visualizing Mission Progress

```python
# Get ASCII visualization of goal tree
print(brain.visualize_mission(mission_id))

# Output:
# └── ✅ [AND] Mission: Find papers on transformers
#     ├── ✅ [PAR] Discovery Phase
#     │   ├── ✅ [•] Search arxiv
#     │   └── ✅ [•] Search semantic_scholar
#     ├── 🔄 [SEQ] Filtering Phase
#     │   ├── ✅ [•] Relevance Filter
#     │   └── ⏳ [•] Quality Check
#     └── ⏳ [PAR] Processing Phase
#         └── ⏳ [•] Extract content
```

---

## 📖 Core Components

### Intent Analyzer

Transforms natural language into structured `MissionIntent`:

```python
from agentic_brain import IntentAnalyzer

analyzer = IntentAnalyzer()
intent = analyzer.analyze(
    "Find the top 10 most cited papers on RLHF from 2023"
)

print(intent.intent_type)     # IntentType.RESEARCH
print(intent.primary_goal)    # "FIND: papers (top, cited, 2023)"
print(intent.constraints)     # [Constraint(TEMPORAL, "2023"), Constraint(QUANTITY, 10)]
print(intent.keywords)        # ["rlhf", "reinforcement", "learning", "human", "feedback"]
```

### Goal Tree Manager

Creates hierarchical goal trees with AND/OR semantics:

```python
from agentic_brain import GoalTreeManager, GoalNodeType

manager = GoalTreeManager()
tree = manager.create_tree(intent)

# Tree structure:
# root (AND) - all must succeed
#   ├── discovery (PARALLEL) - execute concurrently
#   │     ├── search_arxiv (LEAF)
#   │     └── search_semantic_scholar (LEAF)
#   ├── filtering (SEQUENCE) - execute in order
#   │     ├── relevance_filter (LEAF)
#   │     └── quality_filter (LEAF)
#   └── synthesis (OR) - any one succeeds
#         ├── combine_results (LEAF)
#         └── fallback_merge (LEAF)
```

### MCTS Tactical Planner

Dynamic action selection with Monte Carlo Tree Search:

```python
from agentic_brain import TacticalPlanner, MCTSConfig

config = MCTSConfig(
    max_iterations=1000,
    exploration_constant=1.414,
    selection_strategy="ucb1",
    simulation_policy="heuristic"
)

planner = TacticalPlanner(config)
plan = planner.create_plan(goal_tree, initial_state={})

for action_id in plan.actions:
    print(f"Execute: {goal_tree.nodes[action_id].name}")
```

### Self-Healing Engine

Automatic failure recovery:

```python
from agentic_brain import SelfHealingEngine, FailureSignature, FailureType

engine = SelfHealingEngine(auto_heal=True)

# Register custom failure patterns
engine.register_failure_signature(FailureSignature(
    failure_type=FailureType.RATE_LIMITED,
    patterns=["quota exceeded", "try again later"],
    error_codes={"429", "RATE_LIMIT"}
))

# Process execution results
success, recovery = await engine.process_result(
    result, node, goal_tree, mission_state
)

if not success:
    print(f"Recovery failed: {recovery.final_error}")
```

### Strategic Memory

Long-term learning from experience:

```python
from agentic_brain import StrategicMemory

memory = StrategicMemory(persistence_path=Path("./memory.json"))

# Get domain reliability rankings
rankings = memory.get_domain_ranking(["arxiv", "semantic_scholar", "github"])
# [("arxiv", 0.95), ("semantic_scholar", 0.87), ("github", 0.72)]

# Get recommended sources for intent
sources = memory.get_recommended_sources(
    IntentType.RESEARCH, 
    "Find papers on attention mechanisms"
)
# ["arxiv", "semantic_scholar"]

# Check for duplicates
is_dup, original = memory.check_duplicate(content, "paper_id_123")

# Get analytics
summary = memory.get_analytics_summary(days=30)
print(f"Success rate: {summary['success_rate']:.1%}")
```

---

## 📊 Goal Node Types

| Type | Symbol | Description |
|------|--------|-------------|
| `AND` | `[AND]` | All children must succeed |
| `OR` | `[OR]` | At least one child must succeed |
| `SEQUENCE` | `[SEQ]` | Children execute in order |
| `PARALLEL` | `[PAR]` | Children execute concurrently |
| `LEAF` | `[•]` | Executable atomic action |

## 📈 Goal Status Types

| Status | Emoji | Description |
|--------|-------|-------------|
| `PENDING` | ⏳ | Not yet started |
| `READY` | 🔵 | Dependencies met, ready to execute |
| `IN_PROGRESS` | 🔄 | Currently executing |
| `COMPLETED` | ✅ | Successfully completed |
| `FAILED` | ❌ | Failed after all retries |
| `SKIPPED` | ⏭️ | Skipped (OR sibling succeeded) |
| `HEALING` | 🔧 | Recovery in progress |
| `BLOCKED` | 🚫 | Waiting for dependency |

---

## 🔌 Integration with Paper Harvester

AgenticBrain is designed to work seamlessly with the Paper Harvester module:

```python
from agentic_brain import create_agentic_brain
from paper_harvester import PaperHarvester

# Create instances
brain = create_agentic_brain()
harvester = PaperHarvester()

# Register harvester actions
async def harvest_papers(name: str, params: dict) -> ExecutionResult:
    papers = await harvester.harvest_by_query(
        query=params.get("query"),
        sources=params.get("sources", ["arxiv"]),
        max_results=params.get("max_results", 50)
    )
    return ExecutionResult(
        node_id="",
        action_name=name,
        success=True,
        result={"papers": papers}
    )

brain.register_action("harvest_papers", harvest_papers)

# Execute research mission
result = await brain.execute_mission(
    "Find, download, and analyze the latest papers on multimodal LLMs"
)
```

---

## 📚 Research Foundations

AgenticBrain draws from state-of-the-art research:

- **Goal Decomposition**: Hierarchical Task Networks (Erol et al., 1994)
- **MCTS Planning**: AlphaZero (Silver et al., 2017), Reflective MCTS (2024)
- **Self-Healing**: Google Vertex AI Agents, Autonomous Remediation (76.5% recovery)
- **Tree of Thoughts**: Wei et al., 2023
- **Agentic Architectures**: Chain-of-Agents (MIT, 2024), PDDL+LLM Planning

---

## 📁 Module Structure

```
agentic_brain/
├── __init__.py           # Module exports & documentation
├── core_types.py         # Type definitions (GoalNode, MissionIntent, etc.)
├── intent_analyzer.py    # NL parsing & intent classification
├── goal_tree.py          # HTN decomposition & tree management
├── tactical_planner.py   # MCTS planning & pivoting
├── self_healing.py       # Failure detection & recovery
├── strategic_memory.py   # Learning & pattern recognition
├── mission_controller.py # Main orchestration layer
└── AGENTIC_BRAIN_ARCHITECTURE.md  # Detailed architecture docs
```

---

## 🔧 Configuration Reference

### MissionConfig

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `max_time_seconds` | float | 3600.0 | Maximum mission duration |
| `max_api_calls` | int | 1000 | Maximum API calls |
| `max_failures` | int | 20 | Maximum failures before abort |
| `max_concurrent_actions` | int | 5 | Parallel execution limit |
| `mcts_iterations` | int | 500 | MCTS search iterations |
| `auto_heal` | bool | True | Enable self-healing |

### MCTSConfig

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `max_iterations` | int | 1000 | Search budget |
| `exploration_constant` | float | 1.414 | UCB1 exploration factor |
| `selection_strategy` | str | "ucb1" | ucb1, ucb1_tuned, puct |
| `simulation_policy` | str | "heuristic" | random, heuristic, neural |
| `discount_factor` | float | 0.99 | Reward discounting |

---

## 📈 Success Metrics

Based on architecture targets:

| Metric | Target | Description |
|--------|--------|-------------|
| Goal Completion Rate | >90% | Successful leaf goal completion |
| Recovery Rate | >75% | Successful failure recovery |
| Deduplication Accuracy | >95% | Semantic duplicate detection |
| Planning Latency | <5s | MCTS planning time |
| Mission Success Rate | >85% | Overall mission success |

---

## 🚧 Future Enhancements

- [ ] Neural policy network for MCTS
- [ ] LLM-based intent parsing
- [ ] Visual progress dashboard
- [ ] Distributed execution
- [ ] Real-time strategy adaptation
- [ ] Human-in-the-loop escalation

---

## 📄 License

Part of ZenithOS - The Sentient Generative Operating System.

---

*Built with ❤️ for autonomous knowledge acquisition*
