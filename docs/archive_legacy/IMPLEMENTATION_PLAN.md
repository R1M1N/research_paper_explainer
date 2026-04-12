# 🏗️ ZENITH BROWSER AGENT — Implementation Plan

**Status:** 🟡 IN PROGRESS  
**Start:** Feb 13, 2026

---

## 📋 TASK LIST

### PHASE 1: Core Framework (Foundation)

- [x] **Task 1:** Create project structure (`zenith_browser/`)
- [x] **Task 2:** Build Config system (model settings, paths, API endpoints)
- [x] **Task 3:** Build Browser Controller (Playwright wrapper, page load wait, screenshot management)
- [x] **Task 4:** Build Action System (unified action parser + executor)

### PHASE 2: Safety Systems (Framework Fixes)

- [x] **Task 5:** Build Loop Detector (detect repeated actions, force strategy changes)
- [x] **Task 6:** Build State Memory (visited URLs, tried queries, action history)
- [x] **Task 7:** Build Screenshot Diff Detector (detect identical screenshots)

### PHASE 3: Model Adapters

- [x] **Task 8:** Build Base Model Adapter (abstract interface)
- [x] **Task 9:** Build MAI-UI Adapter (primary VLM, HuggingFace 4-bit)
- [x] **Task 10:** Build GELab Adapter (fast VLM via Ollama)
- [x] **Task 11:** Build Qwen3-VL Adapter (thinking model via Ollama)
- [x] **Task 12:** Build AgentCPM-Explore Adapter (text-only API scout)

### PHASE 4: Multi-Agent System

- [x] **Task 13:** Build Planner Agent (decides WHAT to do — uses Qwen3-VL)
- [x] **Task 14:** Build Navigator Agent (executes HOW — uses MAI-UI)
- [x] **Task 15:** Build Validator Agent (checks results — uses GELab)
- [x] **Task 16:** Build API Scout Agent (text-only research — uses AgentCPM)

### PHASE 5: Intelligence Layer

- [x] **Task 17:** Build Plan Gallery (save/load successful plans)
- [x] **Task 18:** Build API Tools (HuggingFace, ArXiv, GitHub)

### PHASE 6: Orchestrator & CLI

- [x] **Task 19:** Build Main Orchestrator (ties everything together)
- [x] **Task 20:** Build CLI Interface (command-line entry point)
- [x] **Task 21:** Build Reporter (markdown report generation)

---

## 🏛️ Architecture

```
zenith_browser/
├── __init__.py              # Package init
├── config.py                # All configuration
├── browser.py               # Playwright browser controller
├── actions.py               # Unified action parser + executor
├── loop_detector.py         # Loop/stuck detection + breaker
├── state_memory.py          # State tracking (URLs, queries, actions)
├── screenshot.py            # Screenshot capture + diff detection
├── models/
│   ├── __init__.py
│   ├── base.py              # Abstract model adapter
│   ├── mai_ui.py            # MAI-UI-8B (HuggingFace, 4-bit)
│   ├── gelab.py             # GELab-Zero-4B (Ollama)
│   ├── qwen3_vl.py          # Qwen3-VL-8B Thinking (Ollama)
│   └── agentcpm.py          # AgentCPM-Explore-4B (Ollama)
├── agents/
│   ├── __init__.py
│   ├── planner.py           # Planner agent (WHAT to do)
│   ├── navigator.py         # Navigator agent (HOW to do it)
│   ├── validator.py         # Validator agent (DID it work?)
│   └── scout.py             # API Scout agent (text-only research)
├── tools/
│   ├── __init__.py
│   ├── huggingface.py       # HuggingFace API
│   ├── arxiv.py             # ArXiv API
│   └── github_api.py        # GitHub API
├── plan_gallery.py          # Save/load successful plans
├── orchestrator.py          # Main orchestrator
├── reporter.py              # Report generation
└── cli.py                   # CLI entry point
```
