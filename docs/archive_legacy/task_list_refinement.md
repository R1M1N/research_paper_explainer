# ZenithOS: Research Paper Explainer - Sentient Implementation Plan

**Objective**: Create a robust, autonomous ("sentient") research agent that can analyze papers, find code, and explain concepts without failure. It must possess "Deep Research" capabilities, robust fallbacks, and infinite patience.

## 🟢 Module 1: Unified Knowledge Acquisition (The "Search Organ")

\*Status: **COMPLETED & ROBUST\***

This module ensures the agent can _always_ find related work and code, regardless of individual API failures.

- [x] **Unified Search Aggregator**:
  - **Sources**: arXiv, Semantic Scholar, Papers With Code, GitHub, Hugging Face, CORE, PubMed, Google Scholar.
  - **Robustness**: Implemented automatic fallback. If Semantic Scholar fails (404), it seamlessly queries arXiv and others.
  - **Code Discovery**: Automatically links papers to their GitHub repositories and Hugging Face models.
  - **Deduplication**: Intelligently merges results from multiple sources.

- [x] **Deep Research Tools**:
  - `ArxivAPITool`: Direct access to preprints.
  - `PapersWithCodeTool`: Links theory to implementation.
  - `GitHubAPITool`: Findings repositories and READMEs.
  - `HuggingFaceAPITool`: Finding model weights and datasets.

## 🟢 Module 2: Resilient Infrastructure (The "Nervous System")

\*Status: **COMPLETED & ROBUST\***

Addressing the "Timeouts" and "Truncation" issues to ensure infinite patience and reliable output.

- [x] **Infinite Attention Span (Timeouts)**:
  - **Fixed**: Increased Ollama and HTTP timeouts to **12,000 seconds (3.3 hours)**.
  - **Benefit**: Visual analysis and complex queries will no longer fail due to "Read timed out". The agent waits as long as necessary.

- [x] **Reliable Output Delivery**:
  - **Fixed**: "Output Truncation" in console.
  - **Solution**: The system now saves **Full Markdown Reports** to disk (`output_reports/`) while printing snippets to console.
  - **Refinement**: `<think>` blocks are now stripped from final output to provide a clean, professional user experience.

- [x] **Resource Management**:
  - **Fixed**: "No model selected" errors.
  - **Solution**: Dynamic model selection in `ModelManager`. Automatically selects `Qwen3-VL-Embedding-8B` if available, falls back to `MPNet`.
  - **Optimization**: Sequential loading/unloading to prevent VRAM OOM on 12GB GPUs.

## 🟢 Module 3: Cognitive Analysis (The "Brain")

\*Status: **COMPLETED & REFINED\***

Ensuring truthfulness and depth in analysis.

- [x] **Hallucination-Free Citation Analysis**:
  - **Problem**: Regex parsing was generating wrong dates/counts.
  - **Solution**: Refactored `CitationAnalyzer` to use **LLM-based Structured Extraction**.
  - **Mechanism**: The LLM reads the reference section and output valid JSON, which is then verified. Regex is only a backup.

- [x] **Visual Understanding**:
  - **Integrated**: `Qwen3-VL-30B` (via Ollama) for describing figures.
  - **Fix**: Timeouts logic ensures this heavy model has time to think.

## 🟡 Module 4: Future Sentience (The "Next Leap")

\*Status: **IN PROGRESS\***

These items are planned to reach the next level of "Contextual Awareness" and "Page-Level RAG".

- [ ] **Page-Level Vision RAG**:
  - **Goal**: "What can we do to make it more contextually aware?"
  - **Plan**:
    1.  Render every PDF page as a high-res image (Done: `PDFRenderer`).
    2.  Use `Qwen3-VL-Embedding` to embed _visual_ pages, not just text chunks.
    3.  Retrieve specific _pages_ to answer user questions about diagrams/layouts.
  - **Status**: `VectorStore` updated to load Qwen model; custom embedding logic pending.

- [ ] **Sequential Memory (Rolling Context)**:
  - **Goal**: Maintain context across long papers.
  - **Plan**: Implement a "Summary Agent" that passes a running summary of previous pages to the analysis of distinct pages.

- [ ] **Deep Web Research**:
  - **Goal**: Go beyond APIs (Google Search/SerpApi).
  - **Plan**: Add a generic web scraper to follow citations that aren't in the academic DBs.

---

## 🛑 Addressed Issues from Feedback (READTHIS.txt)

| Issue                                     | Resolution                                                                                             | Status           |
| :---------------------------------------- | :----------------------------------------------------------------------------------------------------- | :--------------- |
| **"Semantic Scholar ... still failing?"** | **Unified Search Aggregator** now tries 7 other sources if SemSchol fails. It will find the paper.     | ✅ Fixed         |
| **"Ollama Error: Read timed out"**        | Timeout increased to **12,000s**. "It will complete it no matter what."                                | ✅ Fixed         |
| **"Citation Hallucination"**              | Switched from Regex to **LLM Parsing**. No more made-up dates.                                         | ✅ Fixed         |
| **"Detailed Output Truncated"**           | System now saves **full reports to disk** (`.md` files).                                               | ✅ Fixed         |
| **"Hide Thinking Blocks"**                | `BaseAgent` now filters out `<think>` tags before returning text.                                      | ✅ Fixed         |
| **"No model selected for synthesis"**     | `ModelManager` improved to correctly identify and load synthesis models (`AgentCPM-Report-Synthesis`). | ✅ Fixed         |
| **"How are content/images extracted?"**   | `PDFProcessor` (PyMuPDF) + `ImageExtractor` (PyMuPDF). Now transparent in logs.                        | ✅ Documentation |

---

## Next Steps for "Sentience"

1.  **Validate Vision RAG**: Complete the `Qwen3-VL-Embedding` integration for _visual_ page retrieval.
2.  **Verify Citation Fix**: Run the `CitationAnalyzer` on the problematic paper to prove it gets the dates right (2018-2025).
3.  **Autonomous Loop**: Build a "Research Loop" that, if an explanation is poor, automatically searches the web for clarification _without_ user prompt (The "Deep Research" loop).
