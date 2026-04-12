# Research Analysis: The "Sentient" Research Strategy

This analysis details the technical reasoning, benchmark comparisons, and strategic choices for Phase 1 of the Research Paper Explainer (RPE) upgrade.

## 1. The "Nervous System": Reasoning Model Selection

We are comparing three primary candidates for the **Research Orchestrator** (the brain that plans, critiques, and synthesizes).

### Comparison Matrix

| Metric               | Nemotron-Cascade-14B-Thinking         | DeepSeek-R1-Distill-Qwen-14B        | AgentCPM-Explore             |
| :------------------- | :------------------------------------ | :---------------------------------- | :--------------------------- |
| **Math (AIME 2024)** | **89.7%** (Silver Medal Level)        | 69.7%                               | ~40-50% (est)                |
| **Coding (LCB v6)**  | **Leading** (Surpasses DeepSeek 671B) | 53.1%                               | High (Specialized for Tools) |
| **Context Window**   | 90K Tokens                            | **128K Tokens**                     | 32K Tokens                   |
| **Specialization**   | Competitive Coding/Math/SWE           | General-purpose Distilled Reasoning | Agentic API/Tool Usage       |

### Detailed Pros & Cons

#### **A. Nemotron-Cascade-14B-Thinking**

- **Pros**:
  - **Highest Reasoning Ceiling**: Currently the most capable 14B model for logical deduction and complex synthesis.
  - **SWE Mastery**: Its lead in LiveCodeBench makes it superior for analyzing paper methodologies and code implementations.
  - **Cascaded RL**: Designed specifically to handle long-chain reasoning tasks without drifting.
- **Cons**:
  - **VRAM Constraints**: 14B is a tight fit for 12GB. Requires 4-bit NF4 quantization + KV cache compression.
  - **New Infrastructure**: Requires specific prompt templates to trigger "thinking" mode effectively.

#### **B. DeepSeek-R1-Distill-Qwen-14B**

- **Pros**:
  - **Stability**: Highly mature ecosystem support (Ollama/HF/RAGFlow).
  - **Massive Context**: 128K is ideal for ingesting multiple 30-page papers simultaneously.
- **Cons**:
  - **Benchmark Deficit**: Significant gap in math and code reasoning compared to Nemotron-Cascade.
  - **Generic Reasoning**: Less optimized for the "agentic" part of the loop (planning searches vs. answering questions).

#### **C. AgentCPM-Explore**

- **Pros**:
  - **Tool Native**: Specifically fine-tuned to use APIs and navigate web structures.
  - **Speed**: Extreme throughput for low-latency scouting.
- **Cons**:
  - **Shallow Synthesis**: Lacks the technical depth required to write a PhD-level literature review.

**Recommendation**: Use **Nemotron-Cascade-14B-Thinking** as the "Brain" for final synthesis and high-level strategy, while using **AgentCPM-Explore** as the "Scout" for initial web exploration.

---

## 2. The "Senses": Scraping & Search Infrastructure

Based on the audit of `log.txt`, the following tools have been selected for the "Senses" layer.

### Discovery: SearXNG (Port 8888)

- **Why**: Unlike DuckDuckGo or Google Search APIs, SearXNG is a **metasearch aggregator**.
- **Reasoning**: It pulls from 70+ sources (including academic engines). Standardizing on **Port 8888** (via the local Docker script) ensures we aren't rate-limited by external providers.

### Scraping Escalation Ladder

We will implement a tiered "Senses" strategy to ensure 0% failure rate:

1.  **ScrapeGraphAI**: Our **Primary Adaptive Engine**.
    - _Reason_: It uses LLMs to calculate CSS selectors on the fly. When a site like ArXiv or Nature changes its layout, ScrapeGraphAI self-heals the scraper.
2.  **Scrapling**: Our **Stealth Engine**.
    - _Reason_: High-performance "undetection" for bypassing Cloudflare/bot-guards (Ghost in the Shell).
3.  **Schematron**: Our **Structured Parser**.
    - _Reason_: Replaces fragile Regex/Firecrawl markdown for PDFs. It specializes in transforming PDF layouts into valid, structured JSON.

---

## 3. The "Memory": Cognitive Graph

### Cognee & Neo4j

- **Why**: Traditional vector search (FAISS/Chroma) suffers from the "lost in the middle" problem.
- **Reasoning**: By porting **Cognee**, the system builds a Concept-Graph. It doesn't just know "this text is about AI"; it knows "this paper by Author X contradicts the findings of Author Y on Topic Z."

---

## 4. Phase 1 Implementation Plan (Revised)

If approved, the implementation will follow this sequence:

1.  **Nervous System**: Integrate **Nemotron-Cascade-14B-Thinking** via Ollama/HF for the `DeepResearchOrchestrator`.
2.  **WebSearch Bridge**: Connect `SearchAggregator` to local **SearXNG** on port 8888.
3.  **Adaptive Scraping**: Build `backend/tools/adaptive_scraper.py` integrating **ScrapeGraphAI** and **Scrapling**.
4.  **Structured Extraction**: Replace basic PDF tools with **Schematron**-native parsing.

**Do you approve this strategy, or should we adjust the model selection (e.g., sticking to DeepSeek-R1 for stability)?**
