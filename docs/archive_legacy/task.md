# 🦅 Zenith Deep-Scan Protocol (ZDP) - The "Judge & Jury"

## 🧠 Core Philosophy
We do not just "categorize" repos. We **harvest** distinct, high-value DNA (code patterns) to build the ultimate ZenithOS. We use a **Panel of Judges** (Multiple LLMs) to analyze, debate, and synthesize the best code.

## 🏗️ The 3-Tier Architecture

### Tier 1: The "Digital Cortical Stack" (Vector DB)
*   **Action**: Ingest EVERYTHING (Markdown, Python, Rust, C++).
*   **Tech**: Local **ChromaDB** or **LanceDB**.
*   **Why**: LLMs have small context windows. We need to query: *"Show me all `Graph-RAG` implementations that use `NetworkX`"* across 600 projects instantly.

### Tier 2: The "Tribunal of Judges" (Model Roles)
Based on your benchmarks on the RTX 4080:

1.  **The Scout (RNJ-1:8b / Devstral-24b)**
    *   *Speed*: <10s - 30s.
    *   *Role*: **Filtering**. Reads the README/FileTree. Tags the repo (e.g., "AI Agent", "SLAM"). Fast rejection of garbage.
2.  **The Architect (GLM-4.7-Flash / Qwen3-Coder:30b)**
    *   *Speed*: 1-3 mins.
    *   *Role*: **Deep Analysis**. Reads the *actual* `core.py`.
    *   *Prompt*: *"Analyze the hand-tracking loop. Is it NMS-free? Rate O-notation efficiency. Compare with Repo B."*

### Tier 3: The "Permutation Engine" (Synthesizer)
*   **The "SF-Cycle" Logic**:
    *   Take **Repo A**'s Memory System (GraphRAG).
    *   Take **Repo B**'s UI (TUI w/ Ratatui).
    *   **Prompt**: *"Rewrite Repo A's memory class to fit into Repo B's UI pattern."*
    *   This creates **New DNA** for ZenithOS.

---

## 📅 Execution Roadmap
- [ ] **Step 1**: **Ingestion Script** (`zenith_ingest.py`). Walks 600 folders, chunk code, load into ChromaDB.
- [ ] **Step 2**: **The Tribunal Script**. Python script to orchestrate the "Judge" models via Ollama API.
- [ ] **Step 3**: **The "Mixer"**. Interactive CLI where you ask: *"Find me the best PDF parser"* and it surveys the database.
