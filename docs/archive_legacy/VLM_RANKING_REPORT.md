# 📊 Vision-Language Model (VLM) Ranking Report

**Project:** Research Paper Explainer (Hybrid Visual-Graph RAG)
**Hardware:** Linux / 12GB VRAM RTX GPU
**Last Updated:** 2026-02-10

## 🏆 Final Rankings (Quality & Stability)

| Rank | Model Name                  | Score  | Status      | Primary Use-Case                               |
| :--- | :-------------------------- | :----- | :---------- | :--------------------------------------------- |
| 🥇   | **Qwen3-VL 30B (Thinking)** | 9.5/10 | 🟢 SUCCESS  | Deep architectural reasoning & diagram logic.  |
| 🥈   | **Qwen3-VL 8B (Thinking)**  | 8.8/10 | 🟢 SUCCESS  | Multi-page captioning and technical summaries. |
| 🥉   | **Moondream 3 (2.5B)**      | 7.5/10 | 🟢 SUCCESS  | Fast OCR, simple layout identification.        |
| 4    | **Qwen3-VL 8B (Instruct)**  | 7.0/10 | 🟢 SUCCESS  | High-speed batch processing of simple figures. |
| 5    | **GLM-4.6V-Flash**          | 6.5/10 | 🟡 UNSTABLE | High-res analysis (prone to system crashes).   |
| 6    | **Step3-VL-10B**            | 0/10   | 🔴 FAILED   | N/A (Does not fit 12GB VRAM logic).            |

---

## 🔍 Detailed Verification Summary

### 1. Qwen3-VL Series (via Ollama)

- **Stability:** Rock solid. C++ backend prevents system-wide OOM crashes.
- **Quality:** The "Thinking" versions (8B and 30B) provide step-by-step reasoning that is essential for scientific papers.
- **Result:** Correctly identified _Residual Connections_, _LayerNorm_, and _Positional Encodings_ in the Transformer diagram.

### 2. Moondream 3 (via Transformers)

- **Stability:** High (after patching). Occupies ~4GB VRAM in 4-bit.
- **Quality:** Surprisingly good for its size. Good at identifying "A diagram with boxes and arrows" but less detailed on the mathematical labels.
- **Result:** Fixed the `weights` import bug. Working for native Python integration.

### 3. GLM-4.6V-Flash

- **Stability:** Low. The system crash on 12GB VRAM signifies that simple 4-bit quantization isn't enough for its peak activation spikes.
- **Quality:** High "Thinking" capability, but unusable if it kills the Desktop Environment.

---

## 🚀 Models Pending Testing

These models are currently in your `hf cache` but have not been formally benchmarked for the explainer pipeline:

1.  **Tencent Youtu-Parsing**: Priority for high-precision table/structure extraction.
2.  **OpenBMB AgentCPM**: The designated "Final Synthesis" engine.
3.  **Hcompany Holo2-8B**: To be compared against Qwen 8B.
4.  **UI-TARS-1.5-7B**: Specialized for UI/Layout (helpful for complex PDF parsing).

## 🛠 Action Plan

1.  **Primary Driver:** Standardize on **Qwen3-VL 30B (Ollama)** for all "Visual Reasoning" tasks.
2.  **OCR Driver:** Use **Moondream 3** for low-latency text extraction from images.
3.  **Next Test:** Formalize `Youtu-Parsing` to replace standard OCR for tables.
