# Hybrid Visual-Graph Research Paper Explainer: Strategy & Execution Plan

## 1. Objective

To upgrade the Research Paper Explainer from a simple text-RAG system to a **Sentient, Multimodal Engine**.
The system must "see" diagrams, tables, and layouts (Visual) and understand logical entity relationships (Graph) to generate expert-level scientific reports.

## 2. The Architecture (Hybrid Visual-Graph RAG)

| Step  | Component            | Model / Tool                                    | Role                                                                                                         |
| :---- | :------------------- | :---------------------------------------------- | :----------------------------------------------------------------------------------------------------------- |
| **1** | **Extraction**       | `PyMuPDF` (fitz)                                | **Main Extractor:** Extracts raw text & **High-Res Page Images (PNGs)**.                                     |
| **2** | **Visual Reasoning** | **`qwen3-vl:30b-a3b-thinking-q4_K_M`** (Ollama) | **Vision Agent:** "Reads" every page image (charts, diagrams) and generates detailed text captions.          |
| **3** | **Embeddings**       | `Qwen3-VL-Embedding-8B` (HF)                    | **Vectorization:** Encodes Text + Visual Captions into the vector space.                                     |
| **4** | **Knowledge Graph**  | **`glm-4.7-flash`** (Ollama)                    | **Graph Agent (NER):** Extracts Entities (Nodes) and Relationships (Edges) from text to build a logic graph. |
| **5** | **Indexing**         | `FAISS` + `NetworkX`                            | **Hybrid Memory:** Stores Vectors for similarity search and Graph for structural traversal.                  |
| **6** | **Retrieval**        | Hybrid Search                                   | **Recall:** Retrieves relevant vector chunks AND traverses graph edges for context.                          |
| **7** | **Reranking**        | `Qwen3-VL-Reranker-8B` (HF)                     | **Precision:** Sorts the mixed context (Text/Captions/Graph) by relevance.                                   |
| **8** | **Synthesis**        | **`MiroThinker-30B`** / `AgentCPM`              | **Expert Agent:** Generates the final scientific report using the rich, structured context.                  |

---

## 3. Revised Execution Plan (Sequential Tasks)

We will build and verify each component **individually** before integration.

### **Phase 1: Input Processing**

- [ ] **Task 1: Valid Image Extraction** (`test_01_extract_images.py`)
  - **Goal:** Extract all PDF pages as high-quality PNG images to `data/papers/<id>/images/`.
  - **Verification:** Check file existence and resolution.

- [ ] **Task 2: Visual Captioning** (`test_02_visual_captioning.py`)
  - **Goal:** Use `qwen3-vl:8b` via Ollama to describe the diagrams in Page 5 (Methodology).
  - **Verification:** Check if the caption accurately describes "Figure 2".

### **Phase 2: Knowledge Construction**

- [ ] **Task 3: Graph NER** (`test_03_graph_ner.py`)
  - **Goal:** Use `glm-4.7-flash` to extract entities (e.g., "HiChunk", "RAG") from the Abstract.
  - **Verification:** Check JSON output for `{source, relation, target}` triples.

- [ ] **Task 4: Hybrid Indexing** (`test_04_hybrid_index.py`)
  - **Goal:** Embed the text + visual captions into FAISS and save the Graph structure.
  - **Verification:** Confirm Vector Count > 0 and Node Count > 0.

### **Phase 3: Retrieval & Synthesis**

- [ ] **Task 5: Hybrid Search** (`test_05_hybrid_retrieve.py`)
  - **Goal:** Query "How does the hierarchical chunking work?" and get results from both Vector (Text/Image) and Graph.
  - **Verification:** Check if context includes details about Figure 2.

- [ ] **Task 6: Final Report** (`test_06_final_report.py`)
  - **Goal:** Feed the hybrid context to `MiroThinker`/`AgentCPM`.
  - **Verification:** Receive a comprehensive, expert-level report.

---

## 4. NEXT SESSION PROMPT (Copy/Paste this to start)

```text
I am resuming the Research Paper Explainer project. We have pivoted to a "Hybrid Visual-Graph RAG" strategy to properly handle scientific papers with diagrams and complex logic.

We have finalized the architecture and execution plan in the file:
`HYBRID_VISUAL_GRAPH_PLAN.md`

**Current Status:**
- PDF Text Processing is verified (Passed).
- We are starting FRESH with the "Revised Execution Plan" in Section 3 of the plan file.

**Your Goal:**
Start immediately with **Phase 1, Task 1: Valid Image Extraction**.
1. Read `HYBRID_VISUAL_GRAPH_PLAN.md` to understand the architecture.
2. Create the script `test_01_extract_images.py` to extract high-res PNGs from the PDF.
3. Run it and verify the output folder contains valid images.

Do not run the old pipeline. Stick strictly to the modular tasks defined in the plan.
```
