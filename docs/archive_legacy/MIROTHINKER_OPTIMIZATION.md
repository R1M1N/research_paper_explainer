# MiroThinker-v1.5-30B Optimization Strategy

## Why It Loads Recently Fast (~11 mins -> 1 min?)

**Update:** The user noted model loading taking "11 mins" in a previous context, but recent logs show it loading in seconds.

- **Initial Download:** The first time any model is used, it must download 60GB+ of weights. This takes time (10-30 mins depending on internet).
- **Cached Loading:** Subsequent runs (like your benchmark) load from the local HF cache.
- **Quantization Speedup:** Loading in 4-bit means reading 4x less data into RAM, significantly speeding up the `from_pretrained` step.

## Applied Optimizations for 12GB VRAM

We are running a **30 Billion Parameter Model** (which normally requires ~60GB VRAM in FP16) on a single **12GB GPU**. This is achieved via:

### 1. 4-Bit NormalFloat Quantization (NF4)

- **Technique:** `BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4")`
- **Effect:** Compresses weights from 16-bit to 4-bit.
- **Memory Footprint:** Reduces model size from ~60GB to **~16-18GB**.

### 2. CPU Offloading (`auto` Device Map)

- **Technique:** `device_map="auto"` + `llm_int8_enable_fp32_cpu_offload=True`
- **Mechanism:**
  - The first ~10GB of layers (approx 60%) are loaded onto the **GPU (VRAM)**.
  - The remaining ~6-8GB of layers are forced onto **System RAM (CPU)**.
- **Trade-off:** Inference is slower because data must travel over the PCIe bus (RAM <-> GPU) during generation for every token.

### 3. Compute Precision (`float16`)

- **Technique:** `bnb_4bit_compute_dtype=torch.float16`
- **Effect:** While storage is 4-bit, calculations happen in rapid FP16 on the GPU tensor cores.

### 4. Aggressive VRAM Management

- **Technique:** Explicit `gc.collect()` and `torch.cuda.empty_cache()` before loading.
- **Effect:** Prevents "CUDA Out of Memory" errors by continually defragmenting the small 12GB VRAM space.

## Summary Status

- **It Works:** The model runs successfully despite being 3x larger than your VRAM capacity.
- **Performance:** You will see "bursty" generation where it generates tokens quickly (GPU layers) then pauses (CPU swap), resulting in lower tokens/sec than a native small model like Fara-7B.
