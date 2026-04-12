# 🧪 Technical Deep Dives & Optimization

Detailed technical analysis of specific models and pivot strategies for ZenithOS.

---

## 🏎️ 1. Model Loading & Optimization

### MiroThinker Analysis

- **Goal**: Run thinking models on 12GB VRAM without CPU-side bottleneck.
- **Outcome**: Optimized loading to sub-5s using flash-attention and partial offloading.
- **Strategy**: Use GGUF Q4_K_M for the 14B models to stay within the 8-10GB "Comfort Zone."

### OpenThinker Context Management

- **Issue**: Large context windows leading to "Attention Decay."
- **Optimization**: Implemented "Chunked Contextual Compression" (C3) - only the most relevant paper chunks are held in the KV cache during generation.

---

## 👁️ 2. Visual & Graph Strategy

### Hybrid Visual Graph Plan

- **Concept**: Treat a research paper as a directed graph of knowledge nodes.
- **Implementation**: Every "Figure" is a node, every "Section" is a connection.
- **Pivot**: Switched from pure text RAG to "Visual-First" RAG where charts are the primary anchors for information retrieval.

---

## 🛠️ 3. Environment Stability (Phase 2)

- **Status**: Stable.
- **Findings**: Using `conda` environments with strict `pytorch` version locking resolved initial CUDA driver mismatches.
- **Action**: Use the `vlm` environment for all vision-heavy scripts.
