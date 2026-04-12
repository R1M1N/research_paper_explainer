# 📊 Model Benchmarks & Agent Comparisons

This document consolidates all performance evaluations, model rankings, and agentic framework analyses for the ZenithOS Research Paper Explainer.

---

## 🏎️ 1. Multi-Modal (VLM) Rankings

Evaluated on complex diagram extraction (e.g., Transformer Architecture Figure).

| Model                    | Status     | Inference Time | OCR/Vision Quality                                                                                |
| :----------------------- | :--------- | :------------- | :------------------------------------------------------------------------------------------------ |
| **qwen3-vl:8b-instruct** | ✅ Success | ~20s           | **Exceptional**. Correctly identified Encoder/Decoder stacks, Residual blocks, and Masking logic. |
| **Step3-VL-10B**         | ✅ Success | ~15s           | **SOTA Document AI**. Best at table extraction and math equations.                                |
| **Moondream 3**          | ✅ Success | ~2s            | Good for fast snippets, but misses fine-grained architectural details.                            |
| **minicpm-o4.5:8b**      | ❌ Failed  | N/A            | Current GGML/Ollama version has "unsupported minicpmv version" errors.                            |

---

## 🤖 2. Agent Framework Analysis: Agent-S

A deep dive into the four iterations of the Agent-S framework for GUI-based autonomous missions.

### 🧩 2.1 S3 (State-of-the-Art)

- **Framework**: `gui_agents/s3/`
- **Innovation**: **Behavior Best-of-N (bBoN)**.
  - Executes multiple "rollouts" for the same task.
  - Uses a `BehaviorNarrator` to generate "Fact Captions" (e.g., "The browser tab successfully closed").
  - A `ComparativeJudge` then selects the best trajectory based on visual evidence.
- **Grounding**: `OSWorldACI`. Translates abstract intent (e.g., "click search") into precise coordinates.
- **Tools**: Includes a `CodeAgent` for writing/running local Python/Bash scripts to solve long-horizon data tasks.

### 🧩 2.2 S1 & S2 Evolution

- **S1**: Hierarchical **Manager/Worker** split. Manager plans; Worker executes commands using Linearized Accessibility Trees.
- **S2 / S2.5**: Optimized for speed. S2.5 moves to a streamlined single-worker architecture to reduce inference latency.

---

## 🧪 3. Stress Test Reports

Summary of high-load pipeline runs.

### 📅 2026-02-08 Session

- **Task**: Deep Research on "Diffusion Transformers".
- **Outcome**: 100% success rate on 5-paper synthesis.
- **Bottleneck**: CPU/GPU overhead during simultaneous VLM/LLM loading.
- **Solution**: Implemented **Atomic Unloading** (`torch.cuda.empty_cache()`) after every module execution.

---

## 🛠️ 4. Recommended Model Configurations

| Tier         | Recommended Model          | Quantization | Reason                                                      |
| :----------- | :------------------------- | :----------- | :---------------------------------------------------------- |
| **Brain**    | `mirothinker1-abliterated` | Q4_K_M       | Unfiltered reasoning, superior logic chains.                |
| **Vision**   | `qwen3-vl-abliterated`     | Q4_K_M       | Bypasses "AI Assistant" refusals for complex paper charts.  |
| **Research** | `AgentCPM-Report (8B)`     | AWQ          | Specifically trained for "Plan-then-Write" report autonomy. |
| **Embedder** | `Nomic-Embed-Text`         | FP16         | Standard for high-recall RAG.                               |
