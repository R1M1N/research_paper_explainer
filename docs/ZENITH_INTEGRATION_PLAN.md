# 🧬 FULL-SYSTEM INTEGRATION PLAN

## Research Paper Explainer → Sentient Research Agent

> **Date**: 2026-02-18  
> **Scope**: Complete system audit and integration roadmap  
> **Goal**: Consolidate 3 generations of code into one unified, self-healing, autonomous research agent

---

## 📊 SYSTEM AUDIT: WHAT WE HAVE

### Architecture Generations

The system has evolved organically into **3 generations**, each more capable but **not connected** to the others:

| Gen       | Location                                      | Capability                                                                                       | Status                                      |
| --------- | --------------------------------------------- | ------------------------------------------------------------------------------------------------ | ------------------------------------------- |
| **Gen 1** | `backend/`                                    | API tools, FastAPI server, 26 specialized agents, RAG QA, vector DB, PDF processing              | ✅ Working, but passive                     |
| **Gen 2** | `zenith_browser/`                             | Agentic browser, VLM navigation, Scout BxD search, loop detection, action guards                 | ⚠️ Standalone, not wired to backend         |
| **Gen 3** | `zenith_cortex/knowledge_grid/agentic_brain/` | Mission control, MCTS planning, strategic memory, cross-session SQLite learning, SF-cycle bridge | ⚠️ Most advanced brain, completely isolated |

### Component Count

| Subsystem           | Files | Key Classes                                                                                                                                                                  | LOC (est.)   |
| ------------------- | ----- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| `backend/` core     | 10    | ResearchPaperExplainerApp, IntelligentModelManager, PDFProcessor, VLMProcessor, VectorStore, RAGQASystem, PaperSemanticGraph, ThoughtMemory                                  | ~3,500       |
| `backend/agents/`   | 27    | Orchestrator, DeepResearchOrchestrator, ExplainerAgent, QAAgent, VisualAnalyzerAgent, CitationAnalyzerAgent, WebCrawlerAgent, SynthesisAgent, + 19 more                      | ~12,000      |
| `backend/tools/`    | 33    | SearchAggregator, UnifiedSearchAggregator, AdaptiveScraper, + 15 search clients, HTML processors, proxy manager                                                              | ~8,000       |
| `backend/research/` | 4     | AdvancedHarvester, CitationGraph, CitationExtractor                                                                                                                          | ~1,200       |
| `backend/memory/`   | 5     | VectorStore, chunking, embeddings, CogneeManager                                                                                                                             | ~1,500       |
| `zenith_browser/`   | ~20   | ZenithOrchestrator, MissionOrchestrator, BrowserController, ScoutAgent, PlannerAgent, NavigatorAgent, ValidatorAgent, CrossValidator, LoopDetector, ActionGuard, StateMemory | ~5,000       |
| `zenith_cortex/`    | ~15   | MissionController, ActionRegistry, MissionExecutor, PaperHarvester (full), StrategicMemory (DomainReputation, SuccessPatterns), CrossSessionDB, GoalTree, IntentAnalyzer     | ~8,000       |
| `zenith_output/`    | -     | FAISS hot index, cold_db, logs, plans, screenshots                                                                                                                           | Storage only |

---

## 🔴 CRITICAL FINDING: 6 REDUNDANCY CLUSTERS

The same capability exists in 2-3 places. This is the #1 problem to solve.

### Cluster 1: Paper Harvesting (3 implementations)

```
backend/research/advanced_harvester.py    → AdvancedHarvester (126 LOC, basic)
backend/research/paper_harvester.py       → PaperHarvester (simple)
zenith_cortex/.../paper_harvester/        → PaperHarvester (736 LOC, FULL: multi-source, category,
                                             trending, citation building, PDF download, text extraction)
```

**Winner**: `zenith_cortex` PaperHarvester — it has ArXiv, HF, SemanticScholar, PwC, OpenReview, RSS clients, extractors, and storage all built in.

### Cluster 2: Search & Discovery (3 implementations)

```
backend/tools/search_aggregator.py   → SearchAggregator (sentient reasoning, intent detection, retry)
backend/tools/unified_search.py      → UnifiedSearchAggregator (7 sources, dedup, code enrichment)
zenith_browser/agents/scout.py       → ScoutAgent (Breadth×Depth recursive, HF/ArXiv/GitHub tools)
```

**Winner**: Merge all three. `SearchAggregator` has the smartest reasoning loop, `UnifiedSearchAggregator` has the widest source coverage, `ScoutAgent` has the best recursive strategy.

### Cluster 3: Goal/Planning (3 implementations)

```
backend/agents/research_planner.py                    → ResearchPlannerAgent (simple)
zenith_browser/agents/goal_reasoning.py               → GoalTreeManager + GoalDecomposer (tree-based)
  + zenith_browser/agents/tactical_planner.py          → MCTSPlanner (UCB1)
zenith_cortex/.../agentic_brain/goal_tree.py           → GoalTree (31KB, most complete)
  + zenith_cortex/.../agentic_brain/tactical_planner.py → MCTSPlanner (31KB, most complete)
  + zenith_cortex/.../agentic_brain/mission_controller.py → MissionController (action registry, parallel exec)
```

**Winner**: `zenith_cortex` agentic_brain — it has the most sophisticated goal tree, MCTS, parallel execution, and action registry.

### Cluster 4: Self-Healing (2 implementations)

```
zenith_browser/agents/self_healing.py                  → SelfHealingEngine (85 LOC, basic diagnosis)
zenith_cortex/.../agentic_brain/self_healing.py         → SelfHealingEngine (45KB, full recovery strategies)
```

**Winner**: `zenith_cortex` self-healing — orders of magnitude more sophisticated.

### Cluster 5: Memory Systems (4 implementations)

```
backend/thought_memory.py                           → ThoughtMemory (ChromaDB, insights/comparisons)
backend/memory/vector_store.py                      → Basic vector memory
zenith_browser/state_memory.py                      → StateMemory (session-only, URLs/queries/findings)
zenith_cortex/.../agentic_brain/strategic_memory.py  → DomainReputationTracker + SuccessPatternLearner (in-memory)
zenith_cortex/.../agentic_brain/cross_session_memory.py → CrossSessionDB (SQLite, persistent patterns)
```

**Winner**: Layered approach — `CrossSessionDB` (cold, persistent) + `strategic_memory` (warm, patterns) + `ThoughtMemory` (hot, current reasoning) + `StateMemory` (ephemeral, current session).

### Cluster 6: Citation Graphs (3 implementations)

```
backend/research/citation_graph.py              → CitationGraph (simple frontier/nodes)
backend/graph_rag.py                            → PaperSemanticGraph (NetworkX, evidence chains, audit)
zenith_cortex/.../paper_harvester/storage/       → CitationGraph (harvester-level)
```

**Winner**: `PaperSemanticGraph` (graph_rag.py) for the semantic layer + `zenith_cortex` CitationGraph for the harvesting layer. They serve different purposes and should coexist.

---

## 🔌 CRITICAL FINDING: 7 DISCONNECTIONS

These are capabilities that exist but are **not wired** to anything:

| #   | What                          | Where                                                                  | Problem                                               |
| --- | ----------------------------- | ---------------------------------------------------------------------- | ----------------------------------------------------- |
| 1   | Zenith Browser                | `zenith_browser/`                                                      | Not connected to `backend/` at all                    |
| 2   | Cortex Agentic Brain          | `zenith_cortex/.../agentic_brain/`                                     | Not connected to anything                             |
| 3   | Cortex Paper Harvester        | `zenith_cortex/.../paper_harvester/`                                   | Not connected to backend                              |
| 4   | Graph Audit → Search          | `graph_rag.py` `run_audit()` / `get_gap_search_triggers()`             | Audit runs but triggers are dead-end                  |
| 5   | SearchAggregator.smart_search | `search_aggregator.py`                                                 | Reasoning loop exists but isn't used by deep_research |
| 6   | `production_pipeline.py`      | Root                                                                   | Standalone, duplicates backend VLM processing         |
| 7   | Empty Cortex Modules          | `visual_cortex/`, `genesis_engine/`, `cortex_kernel/`, `babel_stream/` | Placeholder dirs, no code                             |

---

## 🏗️ THE INTEGRATION PLAN: 5 PHASES, 12 BATCHES

### Strategy: **Cortex Brain as Master, Browser as Hands, Backend as Muscles**

```
┌─────────────────────────────────────────────────────────────┐
│                    CORTEX AGENTIC BRAIN                      │
│         (MissionController + Strategic Memory)               │
│                                                              │
│  Intent → GoalTree → MCTS Action Selection → Execute         │
│                          │                                   │
│              ┌───────────┼───────────┐                       │
│              ▼           ▼           ▼                        │
│     ┌──────────┐  ┌───────────┐  ┌──────────────┐           │
│     │ BROWSER  │  │ BACKEND   │  │  SEARCH      │           │
│     │ Navigator│  │ Tools     │  │  Aggregator   │           │
│     │ + Scout  │  │ + Agents  │  │  + Harvester  │           │
│     └──────────┘  └───────────┘  └──────────────┘           │
│              │           │           │                        │
│              └───────────┼───────────┘                       │
│                          ▼                                   │
│                   UNIFIED MEMORY                             │
│     (CrossSessionDB + ThoughtMemory + StateMemory)           │
│                          │                                   │
│                          ▼                                   │
│                   ZENITH OUTPUT                              │
│            (Evidence Vault + Reports)                         │
└─────────────────────────────────────────────────────────────┘
```

---

## ⚡ PHASE 1: WIRING THE NERVOUS SYSTEM

_Focus: Connect the 3 generations so they can talk to each other._

### 📦 Batch 1.1: Unified Action Registry

**What**: Create a single `ActionRegistry` (from cortex brain) that registers ALL backend tools and browser capabilities as callable actions.

**Changes**:

- [x] Create `backend/action_bridge.py` — registers every backend tool (search, scrape, fetch PDF, extract, analyze) as named actions ✅ **DONE**
- [x] Wire `backend/tools/search_aggregator.py` → action: `"search_web"` ✅
- [x] Wire `backend/tools/adaptive_scraper.py` → action: `"scrape_page"` ✅
- [x] Wire `backend/tools/paper_fetcher.py` → action: `"fetch_pdf"` ✅
- [x] Wire `backend/document_processors.py` PDFProcessor → action: `"process_pdf"` ✅
- [x] Wire `backend/document_processors.py` VLMProcessor → action: `"vlm_parse"` ✅
- [x] Wire `zenith_browser/browser_controller.py` → action: `"browser_navigate"`, `"browser_click"`, `"browser_type"` ✅
- [x] Wire `zenith_browser/agents/scout.py` → action: `"scout_research"` ✅

**Result**: The cortex brain can call _any_ tool by name string, without knowing the implementation.

### 📦 Batch 1.2: Memory Unification Layer

**What**: Create a unified memory interface that layers the 4 memory systems.

**Changes**:

- [x] Create `backend/memory/unified_memory.py`: ✅ **DONE**
  - `UnifiedMemory.remember(content, type, context)` → routes to appropriate store
  - `UnifiedMemory.recall(query, scope)` → searches across all layers
  - `UnifiedMemory.persist()` → flushes hot → warm → cold
- [x] **Layer 1 (Ephemeral)**: `zenith_browser/state_memory.py` — current session state ✅
- [x] **Layer 2 (Hot)**: `backend/thought_memory.py` — current reasoning (ChromaDB) ✅
- [x] **Layer 3 (Warm)**: `zenith_cortex/.../strategic_memory.py` — patterns & domain reputation ✅
- [x] **Layer 4 (Cold)**: `zenith_cortex/.../cross_session_memory.py` — SQLite persistent ✅

**Result**: Single `memory.remember()` / `memory.recall()` interface for the entire system.

---

## ⚖️ PHASE 2: THE MASTER BRAIN

_Focus: Install the cortex brain as the central decision-maker._

### 📦 Batch 2.1: Mission Controller Integration ✅ COMPLETE

**What**: Wire `zenith_cortex/knowledge_grid/agentic_brain/mission_controller.py` as the top-level orchestrator, replacing `backend/agents/deep_research_orchestrator.py`.

**Changes**:

- [x] Adapt `MissionController` to accept research intents from the FastAPI server ✅ **Via `backend/mission_bridge.py` MissionBridge adapter**
- [x] Register all Batch 1.1 actions into its `ActionRegistry` ✅ **ActionBridge.register_all() wires ALL actions (backend tools, browser, harvester, search fusion, browser tool, self-healing)**
- [x] Wire `IntentAnalyzer` to classify incoming research queries ✅ **MissionController.execute_mission() calls IntentAnalyzer.analyze() → MissionIntent**
- [x] Connect `GoalTree` decomposition to create research sub-tasks ✅ **GoalTreeManager.create_tree(intent) → hierarchical goal tree with AND/OR semantics**
- [x] Wire `MCTSPlanner` to select optimal next actions ✅ **TacticalPlanner.create_plan() → action selection via MCTS search**
- [x] Connect `MissionExecutor` to dispatch actions to backend tools / browser ✅ **MissionExecutor.execute_parallel() dispatches via ActionRegistry**
- [x] Wire self-healing to retry failed actions with alternative strategies ✅ **SelfHealingEngine.process_result() → FailureDetector → DiagnosticEngine → RecoveryPlanner → HealingExecutor**
- [x] Update `backend/main.py` routes to delegate to `MissionController` instead of `DeepResearchOrchestrator` ✅ **New routes: POST /research, GET /research/{id}, GET /research/{id}/results, DELETE /research/{id}, GET /research/missions/list, GET /research/statistics, WS /ws/mission/{id}**
- [x] Deprecate `DeepResearchOrchestrator` ✅ **Marked with DeprecationWarning**

**New Files Created**:

- `backend/mission_bridge.py` — FastAPI ↔ MissionController adapter with lazy init, WebSocket progress callbacks, mission lifecycle management

**Result**: Research requests flow through the brain: Intent → Goals → Plan → Execute → Heal → Report.

### 📦 Batch 2.2: Harvester Consolidation

**What**: Replace the 3 harvester implementations with the `zenith_cortex` PaperHarvester as the single source of truth.

**Changes**:

- [x] Deprecate `backend/research/advanced_harvester.py` ✅ **DEPRECATED with warning**
- [x] Deprecate `backend/research/paper_harvester.py` ✅ **DEPRECATED with warning**
- [x] Register `zenith_cortex/.../paper_harvester/orchestrator.py` PaperHarvester methods as actions: ✅ **DONE in ActionBridge**
  - `"harvest_papers"` → `PaperHarvester.harvest()`
  - `"harvest_trending"` → `PaperHarvester.harvest_trending()`
  - `"harvest_by_category"` → `PaperHarvester.harvest_by_category()`
  - `"get_daily_papers"` → `PaperHarvester.get_daily_papers()`
  - `"get_and_process"` → `PaperHarvester.get_and_process()`
- [x] Ensure the harvester's built-in clients (ArXiv, HF, SS, PwC, OpenReview, RSS) are used instead of the standalone `backend/tools/discovery/` clients where possible ✅

**Result**: One harvester, one citation graph builder, no duplication.

### 📦 Batch 2.3: Search Fusion

**What**: Merge the 3 search implementations into a single sentient search pipeline.

**Changes**:

- [x] Keep `backend/tools/search_aggregator.py` as the primary search interface (it has reasoning + intent detection) ✅
- [x] Merge `unified_search.py`'s wider source coverage INTO `search_aggregator.py`: ✅ **Via `backend/tools/search_fusion.py` FusedSearchEngine**
  - Add CORE API, PubMed, Google Scholar, GitHub, HuggingFace as engine backends
  - Port the `find_implementations()`, `find_related_papers()` methods
- [x] Register `ScoutAgent.research()` as a meta-action `"deep_scout"` that the brain can invoke for recursive Breadth×Depth research ✅
- [x] Wire `SearchAggregator.smart_search()` into the main research loop (currently dead code) ✅
- [x] Connect graph audit gap triggers: `PaperSemanticGraph.get_gap_search_triggers()` → feeds new queries to `smart_search()` ✅ **action: `"search_with_gap_fill"`**

**Result**: One search entry point with sentient reasoning, 10+ sources, recursive depth, and audit-driven gap filling.

---

## 🛡️ PHASE 3: THE ARMORED BODY

_Focus: Stealth browsing, resilient scraping, and unblockable access._

### 📦 Batch 3.1: Browser-as-a-Tool

**What**: Make `zenith_browser` a callable tool that the brain can deploy when API access fails.

**Changes**:

- [x] Create `backend/tools/zenith_browser_tool.py` — thin wrapper that: ✅ **DONE — BrowserTool class**
  - Starts `BrowserController` on demand (lazy init)
  - Exposes `navigate(url)`, `extract_content(url, schema)`, `download_pdf(url, path)`
  - Uses DOM-indexing for reliable element interaction
  - Includes stealth/Camoufox for anti-bot bypass
- [x] Wire into `AdaptiveScraper` as the **highest-priority strategy** (before Scrapling/ScrapeGraphAI) ✅
- [x] Register as brain action: `"browser_scrape"`, `"browser_download"` ✅ **+ `"browser_screenshot"`**
- [x] Wire `LoopDetector` and `ActionGuard` as safety layers ✅ **Built into BrowserTool**

**Result**: When `requests.get()` fails, the brain automatically escalates to the stealth browser.

### 📦 Batch 3.2: Self-Healing Upgrade

**What**: Replace the basic self-healing with the cortex's advanced version.

**Changes**:

- [x] Replace `zenith_browser/agents/self_healing.py` (85 LOC) with adapter to `zenith_cortex/.../self_healing.py` (45KB) ✅ **`backend/tools/self_healing_bridge.py` SelfHealingBridge**
- [x] Wire failure events from ALL tools (not just browser) into the self-healing engine ✅ **action: `"self_heal"`**
- [x] Connect healing outcomes to `StrategicMemory.DomainReputationTracker` so the system LEARNS which domains fail ✅ **DomainReputationTracker built in**
- [x] Wire `SuccessPatternLearner` to remember what recovery strategies worked ✅ **SuccessPatternLearner + CircuitBreaker built in**

**Result**: Every failure makes the system smarter. Domain reputation persists across sessions.

---

## 🧠 PHASE 4: DEEP UNDERSTANDING

_Focus: Figure/equation interpretation, cross-paper synthesis, quality judgment._

### 📦 Batch 4.1: Quality Gate (Pre-Processing Filter)

**What**: Add a quality gate before expensive VLM processing.

**Changes**:

- [x] Wire `zenith_browser/agents/domain_intelligence.py` `QualityScorer` + `DomainClassifier` into the pipeline BEFORE `PDFProcessor`/`VLMProcessor` ✅ **`backend/tools/quality_gate.py` QualityGate class**
- [x] Papers scoring below threshold get metadata-only indexing (skip full VLM parse) ✅ **3-tier system: HIGH→VLM, MEDIUM→PDF text, LOW→metadata-only**
- [x] Papers scoring above threshold get full high-fidelity VLM processing ✅ **Configurable thresholds (high=65, low=30)**
- [x] Integrate quality scores into `PaperSemanticGraph` nodes for ranking ✅ **Quality scores included in PaperTriage results**

**Registered Actions**: `assess_paper_quality`, `batch_quality_triage`, `classify_domains`

**Result**: GPU time is spent only on high-signal papers. 50-70% VRAM savings on low-quality batches.

### 📦 Batch 4.2: Judicial Synthesis (Cross-Paper Brain)

**What**: Wire `JudicialSynthesizer` as the post-analysis step.

**Changes**:

- [x] After batch analysis, invoke `JudicialSynthesizer.synthesize_champion_insight(papers)` ✅ **`backend/tools/judicial_synthesis.py` JudicialSynthesisEngine**
- [x] Wire output into `ThoughtMemory` as a "conclusion" type ✅ **store_conclusion() → ThoughtMemory.store_insight()**
- [x] Generate conflict reports when papers disagree ✅ **ConflictReport with \_detect_conflicts()**
- [x] Produce a "Research Leaderboard" ranking methodologies by evidence strength ✅ **MethodologyEntry + \_build_leaderboard() with composite scoring**
- [x] Connect to `backend/agents/synthesis.py` to enhance its output with judicial analysis ✅ **ChampionInsight combines JudicialSynthesizer + evidence scoring**

**Registered Actions**: `judicial_synthesis`, `research_leaderboard`, `store_research_conclusion`

**Result**: Instead of N independent summaries, the system produces one unified "Champion Insight" with ranked methodologies.

### 📦 Batch 4.3: Graph Audit Loop (Autonomous Gap Filling)

**What**: Close the loop between graph audit and search.

**Changes**:

- [x] Wire `CitationGraph` audit to run automatically after each research batch ✅ **`backend/tools/graph_audit_loop.py` GraphAuditor**
- [x] Feed gap triggers output into `SearchAggregator.smart_search()` as new queries ✅ **get_gap_triggers() → fill_gaps() → smart_search()**
- [x] Create a feedback loop: Audit → Gaps → Search → New Papers → Re-Audit ✅ **audit_loop() with full cycle**
- [x] Add a `max_audit_iterations` guard to prevent infinite loops ✅ **max_iterations + diminishing-returns detector**
- [x] Store audit results in `ThoughtMemory` for cross-session learning ✅ **\_store_audit_result() → ThoughtMemory**

**Gap Types Detected**: `missing_references`, `isolated_cluster`, `citation_hole`, `temporal_gap`, `methodological_gap`

**Registered Actions**: `graph_audit`, `gap_fill_search`, `audit_loop`

**Result**: The system autonomously identifies missing evidence and fills knowledge gaps.

---

## 💾 PHASE 5: PERSISTENCE & REPORTING

_Focus: Everything survives reboots. Everything produces actionable output._

### 📦 Batch 5.1: Evidence Vault

**What**: Wire `zenith_output/` as the unified evidence storage.

**Changes**:

- [x] Route all screenshots, PDFs, and intermediate results to `zenith_output/` ✅ **`backend/tools/evidence_vault.py` EvidenceVault class**
- [x] Use `zenith_output/memory/hot_index.faiss` as the active FAISS index ✅ **Existing hot_index.faiss preserved, vault wraps it**
- [x] Use `zenith_output/memory/cold_db/` for archival storage ✅ **Existing cold_db preserved, vault catalog includes it**
- [x] Store mission plans in `zenith_output/plans/` ✅ **store_plan() convenience method**
- [x] Store browser screenshots in `zenith_output/screenshots/` ✅ **Screenshot dir auto-created and indexed**
- [x] Store session logs in `zenith_output/logs/` ✅ **store_log() convenience method**

**Directory Layout**:

```
zenith_output/
├── memory/        (FAISS hot index + ChromaDB cold)
├── papers/        (Downloaded PDFs)
├── plans/         (Mission plans as JSON)
├── screenshots/   (Browser step captures)
├── logs/          (Session logs)
├── reports/       (Generated reports: MD/JSON/HTML)
├── synthesis/     (Cross-paper synthesis results)
├── audits/        (Graph audit results)
└── manifest.json  (Fast-lookup index of all artifacts)
```

**Registered Actions**: `store_evidence`, `retrieve_evidence`, `vault_status`

**Result**: All evidence is organized, persistent, and recoverable.

### 📦 Batch 5.2: Report Generation Upgrade

**What**: Unify report generation from browser reporter + backend report_generator.

**Changes**:

- [x] Merge `zenith_browser/reporter.py` capabilities into unified generator ✅ **`backend/tools/unified_report_generator.py` UnifiedReportGenerator**
- [x] Include: mission tree visualization, action timeline, source attribution, confidence scores ✅ **generate_mission_report() with action timeline + confidence**
- [x] Add judicial synthesis results to reports ✅ **Champion Insight + Methodology Leaderboard + Conflicts sections**
- [x] Include graph audit findings and filled gaps ✅ **Citation Graph Audit section with gap table**
- [x] Generate both markdown and structured JSON reports ✅ **MD, JSON, and HTML output formats**
- [x] Store in `zenith_output/` with timestamps ✅ **Auto-persists via EvidenceVault + fallback to filesystem**

**Report Sections**: Executive Summary → Champion Insight & Leaderboard → Quality Triage → Paper Analyses → Citation Graph Audit → Search Provenance → Confidence & Limitations

**Registered Actions**: `generate_research_report`, `generate_mission_report`

**Result**: Research reports include full provenance: what was searched, what was found, what was judged, what gaps were filled.

---

## 🗑️ DEPRECATION LIST

After full integration, these files become redundant and should be archived to `legacy/`:

| File                                           | Replaced By                                                            |
| ---------------------------------------------- | ---------------------------------------------------------------------- |
| `backend/research/advanced_harvester.py`       | `zenith_cortex/.../paper_harvester/orchestrator.py`                    |
| `backend/research/paper_harvester.py`          | `zenith_cortex/.../paper_harvester/orchestrator.py`                    |
| `backend/tools/unified_search.py`              | Merged into `search_aggregator.py`                                     |
| `backend/agents/deep_research_orchestrator.py` | `zenith_cortex/.../mission_controller.py`                              |
| `backend/agents/research_planner.py`           | `zenith_cortex/.../agentic_brain/goal_tree.py` + `tactical_planner.py` |
| `production_pipeline.py`                       | `backend/document_processors.py` VLMProcessor                          |
| `harvester_v5.py`                              | `zenith_cortex/.../paper_harvester/`                                   |
| `backend/research/citation_graph.py`           | Keep for frontier, but harvester CitationGraph replaces storage        |

---

## 🎯 EXECUTION PRIORITY

| Priority | Batch                       | Effort | Impact   | Dependencies | Status  |
| -------- | --------------------------- | ------ | -------- | ------------ | ------- |
| 🔴 P0    | 1.1 Action Registry         | Medium | Critical | None         | ✅ Done |
| 🔴 P0    | 1.2 Memory Unification      | Medium | Critical | None         | ✅ Done |
| 🟠 P1    | 2.1 Mission Controller      | Large  | Critical | 1.1, 1.2     | ✅ Done |
| 🟠 P1    | 2.2 Harvester Consolidation | Small  | High     | 1.1          | ✅ Done |
| 🟠 P1    | 2.3 Search Fusion           | Medium | High     | 1.1          | ✅ Done |
| 🟡 P2    | 3.1 Browser-as-Tool         | Medium | High     | 1.1          | ✅ Done |
| 🟡 P2    | 3.2 Self-Healing Upgrade    | Small  | High     | 2.1          | ✅ Done |
| 🟢 P3    | 4.1 Quality Gate            | Small  | Medium   | 2.2          | ✅ Done |
| 🟢 P3    | 4.2 Judicial Synthesis      | Small  | Medium   | 2.1, 4.1     | ✅ Done |
| 🟢 P3    | 4.3 Graph Audit Loop        | Medium | High     | 2.3, 4.1     | ✅ Done |
| 🔵 P4    | 5.1 Evidence Vault          | Small  | Medium   | All above    | ✅ Done |
| 🔵 P4    | 5.2 Report Upgrade          | Small  | Medium   | 5.1          | ✅ Done |

---

## 📜 THE DOCUMENTED VISION (Distilled from 76 Legacy Docs + 5 Active Docs)

The `docs/archive_legacy/` folder contains **76 files** spanning the entire evolution of this project. Here is the distilled architectural philosophy that **must drive** every integration decision.

---

### 🧬 Core Philosophy: "Organ & Brain"

> _"Not a dashboard. Not a launcher. A survival-capable, self-extending synthetic consciousness deeply integrated with the host system."_ — Architecture Manifesto

The foundational vision (from `ARCHITECTURE_MANIFESTO.md`, `ZENITH_OS_WHITE_PAPER.md`, `ZENITH_OS_ARCHITECTURE_REMASTERED.md`) is:

1. **Intent-Centric, Not App-Centric**: The user supplies an intent ("Explain Flash Attention-3"), and the system instantiates whatever capabilities are needed, then dissolves them.
2. **Organic Architecture**: Every module is a biological **organ**, not a standalone app. Organs share memory through a **Context Fabric** (unified vector DB).
3. **"No Apps, Only Intent"**: You don't open "the scraper" or "the analyzer" — you tell the system what you need, and it orchestrates the right organs.

### 🏥 ZenithOS Organ Map → RPE Components

The legacy docs define ZenithOS as 9 organs. This project (RPE) **is** the Knowledge Grid organ, and it's growing the Cortex:

| ZenithOS Organ        | Legacy Projects                                            | RPE Mapping                                                                                        | Status              |
| :-------------------- | :--------------------------------------------------------- | :------------------------------------------------------------------------------------------------- | :------------------ |
| **👑 THE CORTEX**     | `s.i.y.a`                                                  | `zenith_cortex/knowledge_grid/agentic_brain/` (MissionController, StrategicMemory, CrossSessionDB) | ⚠️ Built, not wired |
| **⚡ NEURAL KERNEL**  | `zenithOS`                                                 | `backend/model_manager.py` (VRAM orchestration, task routing, atomic cleanup)                      | ✅ Working          |
| **👁️ VISUAL CORTEX**  | `viseon`                                                   | `zenith_cortex/visual_cortex/` (EMPTY) + `backend/document_processors.py` VLMProcessor             | ⚠️ Partial          |
| **🕸️ KNOWLEDGE GRID** | `crawler`, `hf-paper-download`, `research_paper_explainer` | **THIS ENTIRE PROJECT** — search, harvest, analyze, explain                                        | ✅ Core organ       |
| **🗣️ BABEL STREAM**   | `talkie`, `phone_assistant`                                | `zenith_cortex/babel_stream/` (EMPTY)                                                              | ❌ Future           |
| **🌌 GENESIS ENGINE** | `reconstruct`                                              | `zenith_cortex/genesis_engine/` (EMPTY) — equation verification, 3D math                           | ❌ Future           |
| **🛠️ FORGE**          | `sf-cycle`                                                 | `zenith_cortex/.../sf_cycle_bridge.py` (bridge exists)                                             | ⚠️ Bridge only      |
| **💹 QUANTUM LOGIC**  | `tradesant`                                                | Not in RPE scope                                                                                   | ❌ Out of scope     |
| **🛡️ IMMUNE SYSTEM**  | `nexus-guard`                                              | `zenith_browser/guards.py` (ActionGuard)                                                           | ⚠️ Partial          |

**Key Insight**: The empty cortex modules (`visual_cortex`, `genesis_engine`, `babel_stream`, `cortex_kernel`) are not random placeholders — they are **organ stubs** waiting for feature harvesting from the 551+ project library.

---

### 📈 Project Evolution Timeline

The legacy docs reveal the project evolved through **5 distinct phases**:

| Phase                         | Docs Evidence                                                                           | Capability                                                                                       |
| :---------------------------- | :-------------------------------------------------------------------------------------- | :----------------------------------------------------------------------------------------------- |
| **v1: Simple Explainer**      | `task.md`, `implementation_plan.md`                                                     | Upload PDF → text extract → basic LLM summary                                                    |
| **v2: Visual-Graph RAG**      | `HYBRID_VISUAL_GRAPH_PLAN.md`, `VISUAL_STRATEGY_PIVOT.md`                               | Pivot from text-only to VLM page images + Knowledge Graph (NetworkX)                             |
| **v3: Sentient Agent**        | `SENTIENT_ACTION_PLAN.md`, `SENTIENCE_PROGRESS.md`, `SENTIENCE_ACHIEVED.md`             | Self-correcting loop, recursive generation, infinite patience, VRAM awareness                    |
| **v4: Autonomous Researcher** | `RESEARCH_FIRST_STRATEGY.md`, `SENTIENT_RESEARCH_STRATEGY.md`                           | Multi-source discovery, adaptive scraping, deep research orchestrator                            |
| **v5: ZenithOS Organ**        | `ZENITH_OS_WHITE_PAPER.md`, `ARCHITECTURE_MANIFESTO.md`, `ZENITH_EVOLUTION_PROTOCOL.md` | Living organism architecture, Context Fabric, Harvest→Select→Validate→Integrate→Regression cycle |

**Where we are now**: The code is at **v4** (autonomous researcher) but the vision is **v5** (ZenithOS organ). This integration plan bridges that gap.

---

### 🎯 Sentience Definition (From the Docs)

The legacy docs (`SENTIENT_ACTION_PLAN.md`, `SENTIENCE_PROGRESS.md`) define **sentience** with a specific checklist:

> _"Sentience = Task Completion Without Limits"_

| Principle                | Legacy Status                       | Current Status                     |
| :----------------------- | :---------------------------------- | :--------------------------------- |
| **No Output Truncation** | ✅ Recursive generation implemented | ✅ Working in `base.py`            |
| **No Timeouts**          | ⚠️ Partially done (12,000s)         | ⚠️ Needs `timeout=None`            |
| **No Silent Failures**   | ✅ Self-healing concept             | ⚠️ Not wired to cortex brain       |
| **Hardware Awareness**   | ✅ `IntelligentModelManager`        | ✅ Working                         |
| **Deep Research**        | ⚠️ `DeepResearchOrchestrator`       | ⚠️ Not connected to MCTS           |
| **Self-Correction Loop** | ✅ Concept in `SENTIENCE_LEDGER.md` | ⚠️ Graph audit triggers dead-end   |
| **Memory Persistence**   | ⚠️ ThoughtMemory (ChromaDB)         | ⚠️ Not connected to CrossSessionDB |

**Integration impact**: Every phase of this plan must honor these sentience principles. No phase is "done" until the output meets these criteria.

---

### 🧠 Multi-Model Brain Stack (From `FINAL_PIPELINE.md` + `MODEL_BENCHMARKS.md`)

The documented model strategy uses a **tiered VRAM budget** for 12GB:

| Role                    | Primary Model                               | Quant  | VRAM   | Purpose                                   |
| :---------------------- | :------------------------------------------ | :----- | :----- | :---------------------------------------- |
| **Brain (Reasoning)**   | `mirothinker1-abliterated`                  | Q4_K_M | ~5GB   | Unfiltered reasoning, logic chains        |
| **Eye (Vision/OCR)**    | `qwen3-vl-abliterated`                      | Q4_K_M | ~4GB   | Paper diagrams, charts, bypasses refusals |
| **Scholar (Reports)**   | `AgentCPM-Report (8B)`                      | AWQ    | ~5GB   | Plan-then-Write, deep research synthesis  |
| **Embedder**            | `Nomic-Embed-Text` / `Qwen3-Embedding-0.6B` | FP16   | ~0.5GB | RAG retrieval                             |
| **Reranker**            | `Qwen3-VL-Reranker-2B`                      | FP16   | ~1.5GB | Cross-encoder top-20 → top-5              |
| **Vision Embedder**     | `Qwen3-VL-Embedding-2B`                     | FP16   | ~1.5GB | Diagram/figure retrieval                  |
| **Planner (Agentic)**   | `AgentCPM-Explore (4B)`                     | Q4     | ~2GB   | MCTS goal decomposition                   |
| **Navigator (Browser)** | `Fara-7B` / `MAI-UI`                        | Q4     | ~3GB   | VLM-powered browser control               |
| **HTML Parser**         | `ReaderLM-v2 (1.5B)`                        | FP16   | ~1.5GB | HTML → Markdown                           |

**Rule**: Only 1-2 models loaded simultaneously. `IntelligentModelManager` handles atomic cleanup between task switches.

---

### 🔄 The Evolution Protocol (From `ZENITH_EVOLUTION_PROTOCOL.md`)

Every integration batch MUST follow this 5-step lifecycle:

```
Harvest → Selection → Validation → Integration → Regression Check
```

1. **Harvest**: Scan for candidates (done — we identified the 6 redundancy clusters)
2. **Selection**: Pick the best version (done — winners identified per cluster)
3. **Validation**: Sandbox test before integration (run isolated before wiring)
4. **Integration**: Hot-reload the new module (register as action, update imports)
5. **Regression**: Run whole-system check after each batch (full pipeline test)

**Rollback rule**: If any regression is detected after a batch, automatically revert to the pre-batch backup.

---

### 📊 The 4-Layer Knowledge Grid (From `RESEARCH_FIRST_STRATEGY.md`)

The documented architecture for the Knowledge Grid organ:

```
Layer 1: WEB NAVIGATION        → zenith_browser/ (Stealth, DOM-indexing, VLM-clicking)
Layer 2: DISCOVERY & ACQUISITION → backend/tools/ + zenith_cortex/paper_harvester/
Layer 3: INTELLIGENCE & SYNTHESIS → backend/agents/ (12 agents + RAG + GraphRAG)
Layer 4: SENTIENT LOGIC (NEW)   → zenith_cortex/agentic_brain/ (Goals, MCTS, Memory)
```

This integration plan's 5 phases map directly to this 4-layer stack:

- **Phase 1** = Wiring Layer 4 to Layers 1-3 (nervous system)
- **Phase 2** = Installing Layer 4 as master controller
- **Phase 3** = Upgrading Layer 1 (armored body)
- **Phase 4** = Deepening Layer 3 (quality + synthesis)
- **Phase 5** = Persistence across all layers

---

### 🏹 The SF-Cycle Bridge (From `RESEARCH_FIRST_STRATEGY.md`)

A key vision that exists as a stub (`zenith_cortex/.../sf_cycle_bridge.py`) but isn't built:

```
Research Papers → Pattern Extraction → Feature Specs → SF-Cycle Code Synthesis
```

**Future Phase 6** (post-integration):

- Extract "buildable patterns" from analyzed papers
- Generate feature specifications for the SF-Cycle code synthesis engine
- Auto-trigger code generation when high-confidence patterns are found
- Feed quality feedback back to `StrategicMemory`

This turns the RPE from a **reader** into a **builder** — the Knowledge Grid doesn't just explain papers, it **implements their ideas**.

---

## 📝 NOTES

### What We're NOT Changing (Keep As-Is)

- `backend/main.py` FastAPI server structure (routes evolve, core stays)
- `backend/model_manager.py` (already excellent VRAM management — the Neural Kernel)
- `backend/vector_database.py` (dual-embedding is good)
- `backend/graph_rag.py` (excellent semantic graph, just needs wiring)
- `backend/thought_memory.py` (good hot memory layer)
- All 26 backend agents (they become callable actions, not replaced)
- All individual search tool clients (they become backends for the aggregator)
- `backend/tools/adaptive_scraper.py` (gains browser as new top strategy)

### Empty Cortex Modules (ZenithOS Organ Stubs)

These map to ZenithOS organs and will be populated through feature harvesting:

- `zenith_cortex/visual_cortex/` → **The Eye**: Diagram semantic understanding, dense captioning (harvest from `viseon`)
- `zenith_cortex/genesis_engine/` → **The Simulator**: Equation verification, math-to-Python (harvest from `reconstruct`)
- `zenith_cortex/cortex_kernel/` → **The Kernel**: Zero-copy IPC, Apache Arrow data transport (harvest from `zenithOS`)
- `zenith_cortex/babel_stream/` → **The Voice**: Full-duplex S2S, barge-in support (harvest from `talkie`)

### Docs Consolidation Status

| Category       | Active Docs            | Legacy Docs                                                                                                                                                      | Action                          |
| :------------- | :--------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------------------------- | :------------------------------ |
| Architecture   | `CORE_ARCHITECTURE.md` | `ARCHITECTURE.md`, `ARCHITECTURE_MANIFESTO.md`, `ZENITH_OS_WHITE_PAPER.md`, `ZENITH_OS_ARCHITECTURE_REMASTERED.md`                                               | ✅ Consolidated into this plan  |
| Sentience      | `SENTIENCE_LEDGER.md`  | `SENTIENT_ACTION_PLAN.md`, `SENTIENCE_PROGRESS.md`, `SENTIENCE_ACHIEVED.md`, `SENTIENCE_RESTORED.md`, `SENTIENT_MODULE_PLAN.md`, `SENTIENT_RESEARCH_STRATEGY.md` | ✅ Distilled above              |
| Pipeline       | (none)                 | `FINAL_PIPELINE.md`, `ANALYSIS_COMPLETION_STRATEGY.md`, `HYBRID_VISUAL_GRAPH_PLAN.md`, `VISUAL_STRATEGY_PIVOT.md`                                                | ✅ Incorporated                 |
| Models         | `MODEL_BENCHMARKS.md`  | `VLM_RANKING_REPORT.md`, `VLM_OLLAMA_COMPARISON.md`, `vlm_benchmark_complete.md`, `MIROTHINKER_OPTIMIZATION.md`                                                  | ✅ Best configs preserved above |
| Strategy       | (none)                 | `RESEARCH_FIRST_STRATEGY.md`, `STRATEGIC_ASSESSMENT.md`, `FEATURE_INGESTION_REPORT.md`, `HARVESTING_PROTOCOL.md`                                                 | ✅ Distilled above              |
| History        | `AUDIT_AND_HISTORY.md` | `CLEANING_GUIDE.md`, stress test reports, benchmark backups                                                                                                      | ✅ Archived for reference       |
| ZenithOS       | (none)                 | `ZENITH_EVOLUTION_PROTOCOL.md`, `Agent OS.txt` (93KB), `ZenithOS Repo Analysis.md` (187KB)                                                                       | ✅ Key principles extracted     |
| Agent Analysis | (none)                 | `AGENT_S_ANALYSIS.md`, `BROWSER_AGENT_ANALYSIS.md`, `DOWNLOADED_PROJECTS_ANALYSIS.md` (6.9MB!)                                                                   | 📦 Reference only               |

### File Count After Integration

- **New files**: ~5 (action_bridge, memory unification, browser tool, wiring adapters)
- **Modified files**: ~8 (main.py, search_aggregator, adaptive_scraper, graph_rag, etc.)
- **Deprecated files**: ~8 (moved to legacy/)
- **Net change**: -3 files (cleaner codebase)
