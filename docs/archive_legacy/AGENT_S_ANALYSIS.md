# 🧠 Agent-S Project Analysis & Breakdown

This document provides a detailed breakdown of the `Agent-S` repository, organized by series (S1, S2, S2.5, S3). Each section describes the purpose, core components, and functionality of the files.

---

## 🏛️ 1. SERIES 1: The Foundation (S1)

**Location**: `gui_agents/s1/`
**Purpose**: The original hierarchical agent framework designed for cross-platform GUI interaction using accessibility trees and multi-modal models.

### 🧩 1.1 Core Logic (`gui_agents/s1/core/`)

| File                  | Role                            | Key Functions                                                                             |
| :-------------------- | :------------------------------ | :---------------------------------------------------------------------------------------- |
| `AgentS.py`           | Main entry point for S1 agents. | `GraphSearchAgent`: Uses hierarchical planning. `predict()`: Orchestrates Manager/Worker. |
| `Manager.py`          | High-level planner.             | `plan()`: Breaks down instructions into subtasks.                                         |
| `Worker.py`           | Subtask executor.               | `execute()`: Predicts atomic GUI actions for a given subtask.                             |
| `Knowledge.py`        | Long-term memory interface.     | `search()`: Retrieves relevant past experiences/documentation.                            |
| `ProceduralMemory.py` | Action-level memory.            | Stores and retrieves successful GUI action sequences.                                     |
| `BaseModule.py`       | Abstract base for modules.      | Defines the interface for Manager, Worker, etc.                                           |

### 🛠️ 1.2 ACI - Agent Computer Interface (`gui_agents/s1/aci/`)

| File              | Role                    | Key Functionality                                                               |
| :---------------- | :---------------------- | :------------------------------------------------------------------------------ |
| `ACI.py`          | Abstract Base Class.    | Defines basic GUI interaction methods and UI tree linearization.                |
| `LinuxOSACI.py`   | Linux Implementation.   | Uses `AT-SPI` (Accessibility) and `pyautogui`. Supports OCR element extraction. |
| `MacOSACI.py`     | macOS Implementation.   | Uses `Appscript` and `AxUIElement` for macOS accessibility.                     |
| `WindowsOSACI.py` | Windows Implementation. | Uses `pywinauto` or similar for Windows UI Automation.                          |

---

## 🚀 2. SERIES 2: Compositional Generalist-Specialist (S2 & S2.5)

**Location**: `gui_agents/s2/`, `gui_agents/s2_5/`
**Purpose**: Enhanced architecture focusing on separating general reasoning from specialized GUI handling.

### 🧩 2.1 S2 Components

- `agents/agent_s.py`: Revised main agent with improved state management.
- `core/engine.py`: Unified execution engine for S2.
- `memory/procedural_memory.py`: Refined memory storage for S2 specific trajectories.

### 🧩 2.2 S2.5 Simplification

- S2.5 (found in `s2_5/`) is a "simpler, better, faster" iteration that optimizes the grounding loop and reduces latency in OSWorld-Verified benchmarks.

---

## 🏆 3. SERIES 3: Surpassing Human Performance (S3)

**Location**: `gui_agents/s3/`
**Purpose**: The current SOTA (State of the Art). Introduces "Behavior Best-of-N" (bBoN) and a more robust vision-grounding loop.

### 🧩 3.1 Core S3 Components

- `agents/agent_s.py`: The `AgentS3` class. A streamlined, non-hierarchical agent that uses a single `Worker` for high-speed GUI interaction.
- `agents/grounding.py`: `OSWorldACI`. A sophisticated grounding logic that:
  - Translates abstract agent actions into precise OS-level commands.
  - Uses vision-based coordinate generation (`generate_coords`).
  - Integrates a `CodeAgent` for complex technical tasks (solving "long-horizon" data problems).
- `agents/worker.py`: Handles the main execution loop, generating the next action based on visual history and instructions.
- `utils/local_env.py`: Provides a `LocalEnv` for `CodeAgent` to execute Python/Bash code locally (with 30s timeouts).

### 🧩 3.2 Behavior Best-of-N (bBoN)

This is the core "scaling" innovation in S3 that allows it to surpass human performance.

- `bbon/behavior_narrator.py`: `BehaviorNarrator` class.
  - Analyzes action trajectories.
  - Compares "before" and "after" screenshots using zoomed-in crops.
  - Generates "Fact Captions" (textual evidence of what happened).
- `bbon/comparative_judge.py`: `ComparativeJudge` class.
  - Takes multiple rollouts for the same task.
  - Evaluates them collectively using initial/final states and fact captions.
  - Selects the optimal trajectory (the "Best-of-N").
- `bbon/facts_generator.py`: (Found in `osworld_setup/s3/bbon`) Aggregates the narrated facts.

---

## 🧪 4. Evaluation & Setup

- `osworld_setup/`: Scripts and documentation for running the OSWorld benchmark (`run.py`, `lib_run_single.py`).
- `test_all.json`: Comprehensive test suite for benchmarking.
- `requirements.txt`: Project dependencies.

---

_This document is a living guide for processing the Agent-S codebase._
