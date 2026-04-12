# Sentient Module Architecture Plan

## 🎯 Global Objective

Transform each modular unit from a reactive script into an autonomic, sentient "organ" that performs reflection, self-correction, and goal-directed discovery without external intervention or quota-limited failures.

---

## 1. SearchAggregator (Discovery Organ)

**Current State:** Upgraded with `smart_search`. Basic reflection and retry logic implemented.
**Sentience Requirements:**

- [ ] **Adaptive Routing**: Dynamically select engine (SearXNG vs Tavily) based on the _intent_ of the query, not just random fallback.
- [ ] **Cross-Verification**: Compare outputs from two different engines. If they contradict, trigger a third "Tie-breaker" search.
- [ ] **Implicit Entity Extraction**: Extract keywords from previous failed searches to build a "Discovery Context" that persists across retries.
      **Status**: 80% Complete.

## 2. WebCrawlerAgent (Harvesting Organ)

**Current State:** Ported logic, basic sentient search bridge added.
**Sentience Requirements:**

- [ ] **Autonomous Pivot**: If a search for a specific paper fails, autonomously search for the _authors' homepage_ or _GitHub_ to find the PDF.
- [ ] **Stealth Adaptation**: If a block is detected (403/CAPTCHA), autonomously switch scraping strategy (e.g., ReaderLM -> Camoufox -> Jina Reader).
- [ ] **Relevance Filtering**: Real-time LLM-based scoring of search snippets before attempting to download.
      **Status**: 40% Complete (Still largely linear).

## 3. DeepResearchOrchestrator (The Nervous System)

**Current State:** Coordinates agents but lacks long-range foresight.
**Sentience Requirements:**

- [ ] **MCTS Foresight**: Fully leverage the `tactical_planner.py` to simulate research paths before executing.
- [ ] **Dynamic Re-Prioritization**: If a new "breakthrough" finding is discovered in source A, pause sources B/C and redirect all discovery efforts to the breakthrough concept.
- [ ] **Hallucination Guard**: Cross-reference the executive summary against the vector store (Cognee) automatically before finalization.
      **Status**: 30% Complete.

## 4. CogneeManager (Cognitive Memory)

**Current State:** Basic paper indexing into graph.
**Sentience Requirements:**

- [ ] **Autonomous Linking**: Periodically audit the graph to find nodes (concepts) that lack edges and trigger "Gap Discovery" searches to connect them.
- [ ] **Semantic Versioning**: Track how concepts evolve as more papers are read (e.g., "Transformer" in 2017 vs "Transformer" in 2025).
      **Status**: 50% Complete.

---

## 🛠️ Step 1: Environment Sanitation

1.  Verify all dependencies in `velli` env.
2.  Uninstall injected packages from `base` env.
3.  Lock `velli` with a clean `requirements.lock`.

## 🛠️ Step 2: Quota Removal

1.  Audit `SearchAggregator` to ensure every paid API (Tavily, Serper) has a 100% equivalent local fallback (SearXNG).
2.  Hard-code local fallbacks for "Quota Exceeded" errors to prevent interruption.
