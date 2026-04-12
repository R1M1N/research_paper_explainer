# ZenithOS: Feature Synthesis Engine (The Great Awakening)

This document outlines the high-intelligence pipeline for extracting, deduplicating, and synthesizing the "Champions of Code" from the 1.5M indexed nodes.

## Phase 1: Semantic Sculpting (Clustering)

### 1. AST-Based Pre-Filtering
- **Action:** Use Abstract Syntax Tree (AST) to filter for meaningful constructs (Functions, classes, methods).
- **Goal:** Ensure the engine is analyzing "Skills," not license headers or raw data strings.

### 2. UMAP Dimensionality Reduction
- **Action:** Convert 384-dim embeddings to 50-dim.
- **Goal:** Speed up clustering while preserving the semantic "shape" of the code.

### 3. HDBSCAN Dynamic Clustering
- **Action:** Allow the algorithm to find the natural number of clusters (skills).
- **Noise Management:** Outliers are marked as `Cluster -1`. 
- **The Salvage Loop:** All `Cluster -1` entries are sent to the LLM for a "Second Opinion" to identify rare, unique logic before discarding.

---

## Phase 2: The Hall of Champions (Selection & Fusion)

### 1. The Panel of Judges (PoLL)
We utilize a panel of 3 LLMs running sequentially (to respect the 32GB RAM limit):
1. **Model A:** `qwen3-coder:30b` (Primary Logic & Structure)
2. **Model B:** `devstral-small-2:24b` (Efficiency & Error Handling)
3. **Model C:** `glm-4.7-flash` (Edge Cases & Verification)

### 2. Surgical Fusion (The Merge)
For high-value clusters, we don't just pick one. We **Synthesize**:
- **Strategy:** The LLM is tasked with creating a "God-Tier" version of the function by extracting the best architecture, error handling, and performance logic from the TOP 5 candidates in the cluster.
- **Result:** Code that is often better than any single version found in the 365GB library.

---

## Phase 3: Translation & Documentation

### 1. Universal Pythonization
- **Action:** Any non-Python "Champion" (C++, Rust, Go, JS) is translated into high-performance Python.
- **Speed Boost:** Use `JAX` or `Numba` decorators for computationally heavy functions (like vision math or trading signals).

### 2. Precise Documentation
- **Action:** Every skill is documented with technical precision:
  - **Functionality:** Exact purpose.
  - **Inputs/Outputs:** Type-hinted data structures.
  - **Usage Example:** Real-world code snippet.
  - **Legacy Source:** Proof of origin from the 1.5M nodes.

---

## Execution Constraints
- **RAM:** Capped at 28GB for model loading.
- **VRAM:** 12GB available for GPU acceleration.
- **Workflow:** 
  1. Cluster (Stage 1)
  2. Judge/Merge (Stage 2)
  3. Translate (Stage 3)
  4. Document (Stage 4)

**Status:** Awaiting manual approval of this Synthesis Strategy.
