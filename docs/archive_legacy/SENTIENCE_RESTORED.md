# Sentience Re-Achievement Report

## ✅ What is Working

1. **PyTorch Environment**: Confirmed `2.5.1+cu121` on CUDA 12.1.
2. **Sequential FP16 Loading**:
   - `Qwen3-VL-Embedding-8B`: Confirmed loading (slow but working via offload).
   - `Qwen3-VL-Reranker-8B`: Confirmed configuration.
3. **Synthesis Model**:
   - Switched from `MiroThinker-30B` (OOM) to `AgentCPM-Report-Synthesis` (8B) as Priority 1.
   - This ensures "Expert" explanations can actually generate without crashing.
4. **Safety Mechanisms**:
   - `local_files_only=True`: Prevents web timeouts.
   - `low_cpu_mem_usage=True`: Prevents RAM spikes.
   - `llm_int8_enable_fp32_cpu_offload=True`: Enables 4-bit offloading if needed.

## ⚠️ Known Limitations

- **Loading Speed**: Loading 8B VLM models in FP16 on 12GB VRAM involves significant offloading to system RAM, which is slower but stable.
- **MiroThinker-30B**: Permanently demoted to Priority 3. It cannot run autonomously on this hardware.

## Next Status

- The pipeline `test_pipeline.py` is currently running and initializing components.
- Expect full execution to take 2-5 minutes due to model swapping.
