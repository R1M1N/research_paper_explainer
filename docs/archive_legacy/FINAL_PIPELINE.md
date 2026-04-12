# Research Paper Explainer - Final Pipeline Specification

**Last Updated:** 2026-02-11  
**Status:** READY FOR TESTING  
**Hardware Target:** 12GB VRAM (RTX 4080 Laptop)

---

## Pipeline Overview

```
PDF → Phase 1 (Extract) → Phase 2 (Parse) → Phase 3 (Chunk) → Phase 4 (Index/Retrieve/Rerank) → Phase 5 (Synthesize) → Report
```

---

## Phase 1: Extraction (The Pixels)

**Tool:** `pdftoppm` (Poppler utils)

**Action:**

- Convert PDF pages → 4K PNG images (3840x2160)
- Resolution required for VLM to read subscripts, formulas, diagrams

**Command:**

```bash
pdftoppm -png -r 300 input.pdf output_prefix
```

**Output:** High-resolution page images

---

## Phase 2: Parsing (The Eye)

**Model:** MiniCPM-o-4.5 (8B) loaded in 4-bit  
**Loading:** HuggingFace Transformers with BitsAndBytes quantization

**Method:**

- Flow-Master Sequential Batching
- Process 8 pages at a time
- Mandatory VRAM cleanup between batches

**Why:**

- Native image slicing (tiling) reads 4K images without VRAM explosion
- Outputs high-fidelity Markdown with LaTeX preservation

**Implementation:**

- Uses `backend/document_processors.py` → `PDFProcessor`
- VLM processes page images to extract structured text

---

## Phase 3: Chunking (The Hierarchy)

**Model:** Youtu-HiChunk  
**Type:** Hierarchical Document Structuring

**Action:**

- Structural Fusion: groups text by document hierarchy
- Parent-Child structure (e.g., Section 3 → Figure 1)
- Prevents breaking math formulas across chunks

**Why:**

- Better than naive 500-word splits
- Preserves semantic coherence

**Implementation:**

- Integrated into `backend/vector_database.py` → `VectorStore.add_paper()`

---

## Phase 4: Indexing & Retrieval (The Brain)

### 4A: Text Embedding

**Model:** Qwen3-Embedding-0.6B (via Ollama)  
**Purpose:** Semantic text search  
**Endpoint:** `http://localhost:11434/api/embeddings`

### 4B: Vision Embedding

**Model:** Qwen3-VL-Embedding-2B  
**Purpose:** Scans page _images_ for visual content  
**Proven:** 0.70+ confidence for diagram retrieval vs 0.40 text-only

**Path:**

- `/home/siya/.cache/huggingface/hub/models--Qwen--Qwen3-VL-Embedding-2B/snapshots/<snapshot>/`

### 4C: Reranker

**Model:** Qwen3-VL-Reranker-2B  
**Purpose:** Cross-Encoder reranking of top-20 → top-5 results  
**Proven:** Already implemented and tested in `backend/reranker.py`

**Path:**

- `/home/siya/.cache/huggingface/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/9887917432733561ed27603b14ea9968af048678/`

**Workflow:**

1. Query → Text Embedding (Qwen3-0.6B)
2. Retrieve top-20 chunks from vector DB (FAISS/ChromaDB)
3. Rerank with Qwen3-VL-Reranker → top-5
4. Return to synthesis

---

## Phase 5: Synthesis (The Answer)

**Model:** AgentCPM-Report (8B)  
**Framework:** UltraRAG for retrieval integration

**Benchmarks:**

- DeepResearch Bench: 50.11 (beats Gemini-2.5-Pro: 49.71, Qwen3-30B: 46.77)
- Insightfulness: 100.00 (perfect score)

**Why:**

- Purpose-built for deep research report generation
- 8B parameters fits 12GB VRAM
- 40+ retrieval rounds, 100+ CoT steps

**Loading:**

- Model Path: To be configured in `backend/model_manager.py`
- TaskType: `SYNTHESIS` → Priority 1

**Output:**

- Professional academic explanation
- Citation-grounded synthesis
- Structured report format

---

## Implementation Files

### Core Components

1. **backend/document_processors.py**
   - `PDFProcessor`: Phase 1 (pdftoppm) + Phase 2 (MiniCPM-o-4.5)

2. **backend/vector_database.py**
   - `VectorStore`: Phase 3 (Youtu-HiChunk) + Phase 4 (Embeddings)
   - Handles Qwen3-Embedding-0.6B (Ollama)
   - Handles Qwen3-VL-Embedding-2B (HF)

3. **backend/reranker.py**
   - `ContentReranker`: Phase 4C (Qwen3-VL-Reranker-2B)
   - Already implemented and tested

4. **backend/agents/explainer.py**
   - `ExplainerAgent`: Phase 5 (AgentCPM-Report)
   - Calls ModelManager for SYNTHESIS task

5. **backend/model_manager.py**
   - `IntelligentModelManager`: Model selection and loading
   - Priority routing for TaskType.SYNTHESIS → AgentCPM-Report

6. **test_pipeline.py**
   - End-to-end test orchestration
   - Updated to match this pipeline

---

# Zenith OS: Autonomous Research & Navigation Pipeline v3.0 (2026)

## 🏗️ 1. The Multi-Model Brain Stack

The system uses a tiered architecture to manage VRAM (12GB) and CPU (32GB) constraints while maintaining elite autonomous performance.

| Role          | Primary Model             | Alternative 1       | Alternative 2       | Purpose                                                                                   |
| :------------ | :------------------------ | :------------------ | :------------------ | :---------------------------------------------------------------------------------------- |
| **Planner**   | **AgentCPM-Explore (4B)** | Intern-S1-mini (8B) | Nemotron-Cascade-8B | **The General**: Breaks goals into sub-tasks. CPM is the SOTA agentic planner (97% GAIA). |
| **Navigator** | **Fara-7B (4-bit)**       | UI-Venus-1.5-8B     | MAI-UI-8B           | **The Pilot**: Sees the screen and moves the mouse via normalized coordinates.            |
| **Verifier**  | **MiniCPM-o-4.5 (4-bit)** | ZwZ-8B              | Step3-VL-10B        | **The Eye**: Confirms if actions worked. Breaks loops by detecting if the screen changed. |
| **Linguist**  | **ReaderLM-v2 (1.5B)**    | Schematron-8B       | Qwen3-Coder-32B     | **The Translator**: Extracts clean data from messy HTML/Screenshots.                      |

---

## ⚡ 2. The "Fast-Track" Tier (Latency Optimization)

For simple queries (Weather, Time, Stock prices), the pipeline bypasses the Planet and Navigator to use high-throughput reasoning models.

| Use Case               | Recommended Model        | Backend           |
| :--------------------- | :----------------------- | :---------------- |
| Instant Fact Retrieval | **Ouro-2.6B-Thinking**   | HF (Transformers) |
| On-Device Efficiency   | **LFM2.5-1.2B-Thinking** | LiquidAI Native   |
| General Quick Search   | **Nanbeige4.1-3B**       | HF (Transformers) |
| Local Offline Fallback | **rnj-1:8b**             | Ollama            |

---

## 🛠️ 3. Execution Infrastructure

### **A. Loop Prevention (Verification Layer)**

- **Screenshot Fingerprinting**: After every action, the Verifier (`MiniCPM-o-4.5`) takes a delta screenshot.
- **State Conflict Detection**: If the screen hasn't changed despite a "Click" action, the Navigator is flagged with a `STATE_STUCK` signal.
- **Nudge Policy**: Instead of retrying the same click, the model must scroll or refresh before attempting a secondary target.

### **B. Data Integrity (Reader Layer)**

- **Jina ReaderLM-v2**: Instead of simple text extraction, we use `ReaderLM-v2` to convert high-fidelity HTML into Markdown.
- **Context Window**: 512K tokens allowed for skimming massive research lists.

---

## 📋 4. Performance Goals

- **Initial Load**: < 60 seconds (using parallel model pre-loading).
- **Cycle Latency**: < 3.5 seconds per step (Screenshot -> Brain -> Action).
- **Accuracy**: > 90% Success on WebVoyager & GAIA benchmarks.
  gingFace - already cached)

4. Qwen3-VL-Reranker-2B (HuggingFace - already cached)
5. AgentCPM-Report (HuggingFace: `openbmb/AgentCPM-Report`)

---

## Performance Targets

- **PDF Processing:** ~30 seconds for 15-page paper
- **Embedding:** ~2 minutes for full paper indexing
- **Retrieval:** <1 second for top-20 results
- **Reranking:** ~5 seconds for top-5 refinement
- **Synthesis:** ~3-5 minutes for expert explanation

**Total:** ~10 minutes for complete analysis of a research paper

---

## Next Steps

1. Update `backend/model_manager.py` to prioritize AgentCPM-Report for SYNTHESIS
2. Verify Qwen3-VL-Embedding-2B path in `backend/vector_database.py`
3. Test `pdftoppm` extraction in `backend/document_processors.py`
4. Run `test_pipeline.py` with the "Attention is All You Need" paper
5. Monitor VRAM usage throughout the pipeline
6. Validate output quality

---

**Status:** Pipeline specification complete. Ready for implementation testing.
