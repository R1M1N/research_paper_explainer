# 🏗️ Core Architecture & Pipeline Definition

This document is the master technical reference for the Research Paper Explainer (RPE) backend.

---

## 🎯 1. System Overview

The RPE is a high-autonomy system designed to ingest complex multi-modal PDFs and generate Ph.D.-level explanations. Unlike standard RAG systems, it uses **Intent-Centric Design** and **Hardware-Aware Model Selection**.

### Primary Features

1. **Intelligent Model Manager**: Auto-detects VRAM (e.g., RTX 4080 12GB) and selects the best fit model (Qwen, Step3, etc.) using 4-bit quantization.
2. **Multi-Modal OCR**: Vision-Language models (VLMs) process diagrams, tables, and math formatting directly from pixels.
3. **RAG Q&A**: Chunks papers into 500-char pieces with 50-char overlap, using FAISS for high-speed semantic retrieval.
4. **Sentient Autonomy**: A self-correcting loop that monitors its own confidence and triggers web research if the local knowledge is insufficient.

---

## 🏗️ 2. Technical Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   Astro Frontend                        │
│              (Beautiful Dark UI)                        │
└─────────────────┬───────────────────────────────────────┘
                  │ HTTP + WebSocket
┌─────────────────┴───────────────────────────────────────┐
│                  FastAPI Backend                        │
│                                                         │
│  ┌──────────────────────────────────────────────────┐  │
│  │         Intelligent Model Manager                │  │
│  │  - Logic: Selects models based on VRAM/RAM       │  │
│  │  - Action: Loads 4-bit, unloads after execution   │  │
│  └──────────────────────────────────────────────────┘  │
│                                                         │
│  ┌──────────────────────────────────────────────────┐  │
│  │            RAG Q&A System                        │  │
│  │  - Chunks: 500 chars (50 char overlap)           │  │
│  │  - Retrieval: FAISS top-k similarity              │  │
│  └──────────────────────────────────────────────────┘  │
│                                                         │
│  ┌──────────────────────────────────────────────────┐  │
│  │         Document Processing Pipeline             │  │
│  │  - Extractors: PyMuPDF, pdfplumber               │  │
│  │  - Vision: Screenshot-based diagram analyst       │  │
│  └──────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

---

## 🔄 3. The Sentient Research Loop

When triggered, the system follows a recursive discovery process:

1. **Initial Analysis**: Reads the PDF and identifies "Low Confidence" concepts.
2. **Autonomous Querying**: Triggers `SearchAggregator` (SearXNG/Tavily) to find missing context.
3. **Synthesis**: Correlates web findings with PDF text.
4. **Verification**: Checks for engine contradictions and re-ranks evidence based on domain authority (arXiv, GitHub, .edu).

---

## 📁 4. Project Structure (Cleaned)

The project root is kept intentionally clean for production stability.

- **`backend/`**: Master FastAPI logic and tool implementations.
- **`zenith_browser/`**: Camoufox-powered stealth browsing and harvester logic.
- **`searxng/`**: Local configuration for the privacy-respecting search engine.
- **`docs/`**: Consolidated technical documentation (this folder).
- **`legacy/`**: Archive of 150+ prototype scripts and previous iterations.

---

## 🚀 5. Quickstart Terminal Commands

**Backend Environment:**

```bash
conda activate vlm
python start_backend.py
```

**Stealth Crawler Integration:**

```bash
# Uses Camoufox for unblockable web harvesting
python zenith_researcher.py --task "Explain Flash Attention-3"
```

---

## 📄 6. Data Schema

### Vector Store (`data/vector_store/`)

- `faiss.index`: High-speed similarity indices.
- `papers.pkl`: Metadata mapping (authors, titles, DOI).
- `embeddings.npy`: Compressed semantic vectors.

### Processed Artifacts (`data/processed/`)

- Extracted Markdown versions of papers.
- PDF diagram screenshots for VLM re-analysis.
