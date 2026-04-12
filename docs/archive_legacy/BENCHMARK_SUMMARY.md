# Hybrid Visual-Graph RAG - Model Benchmark Final Report

## Objective

Identify the best-performing Multimodal LLM (MLLM) for visual reasoning tasks (diagram analysis) on a consumer GPU (12GB VRAM).

## High-Level Summary

Three models were successfully validated. **Qwen3-VL 8B Instruct** is the top recommendation due to its balance of speed, accuracy, and ease of deployment via Ollama. **Intern-S1-mini** is a strong runner-up if a pure Python/Transformers solution is preferred.

## 🏆 Final Ranking

| Rank  | Model                    | Type            | Status         | Time     | Key Strengths                                                              |
| :---- | :----------------------- | :-------------- | :------------- | :------- | :------------------------------------------------------------------------- |
| **1** | **Qwen3-VL 8B Instruct** | Ollama          | ✅ **SUCCESS** | **26s**  | **Recommended.** Fast, accurate, standard instruct format.                 |
| **2** | **Intern-S1-mini**       | HF/Transformers | ✅ **SUCCESS** | ~35s     | Detailed analysis. Requires custom loading script (provided).              |
| **3** | **Moondream3 4-bit**     | HF/Transformers | ✅ **SUCCESS** | **~15s** | Fast, but brief. Great for quick descriptions. Requires `torchao==0.11.0`. |
| **4** | **Qwen3-VL 8B Thinking** | Ollama          | ✅ **SUCCESS** | 121s     | Very detailed Chain-of-Thought (CoT), but slow.                            |
| **-** | **MiniCPM-o 4.5**        | Ollama          | ❌ FAILED      | -        | Incompatible with current Ollama version.                                  |

## Detailed Analysis

### 1. Qwen3-VL 8B Instruct (Winner)

- **Output:** Correctly identified all key Transformer components (Encoder/Decoder, Multi-Head Attention, Embeddings).
- **Performance:** Blazing fast (26s).
- **Usage:** Simple HTTP API via Ollama.

### 2. Intern-S1-mini (Runner Up)

- **Output:** Excellent accuracy. Correctly described the architecture and data flow.
- **Setup:** Required a custom script (`test_benchmark_intern_s1_image.py`) using `AutoProcessor` and 4-bit quantization to work around compatibility issues.
- **Note:** This model is robust for detailed visual reasoning if Ollama is not an option.

### 3. Qwen3-VL 8B Thinking

- **Output:** Extremely verbose and detailed due to "Thinking" process.
- **Trade-off:** significantly slower (2 mins vs 26s). For this specific diagram analysis task, the extra thinking time did not yield significantly better insights than the Instruct version.

## Action Plan

1.  **Adopt Qwen3-VL 8B Instruct** as the primary visual reasoning agent.
2.  (Optional) Use **Intern-S1-mini** as a fallback if specifically needed for scientific papers (its training focus).
3.  **Fix Ollama:** Run `sudo systemctl start ollama` to restore your full model list (OpenBMB server conflict caused missing models).

## Artifacts Created

- `data/benchmarks/qwen3_8b_instruct_page3.md`
- `data/benchmarks/qwen3_8b_thinking_page3.md`
- `data/benchmarks/intern_s1_page3.md`
- `test_benchmark_intern_s1_image.py` (Reproducible script for Intern-S1)
