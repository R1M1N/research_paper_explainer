# MiroThinker Loading Analysis: The 11-Minute Bottleneck

## CURRENT STATUS: It IS Slow Again (3+ mins for 69%)

The logs confirm:
`Loading checkpoint shards:  69%|██ | 9/13 [03:20<03:17, 49.42s/it]`
This suggests the total load time will indeed be around **7-10 minutes**.

## Why Is It Slow? (It's NOT downloading)

You are absolutely right. The 11-minute wait is PURE LOADING time, and here is exactly why:

### 1. The "CPU Offload" Shuffle

- **The Problem:** You have 12GB VRAM. This model is 30B parameters (~60GB FP16, ~18GB INT4).
- **The Process:**
  1. `accelerate` reads a shard (e.g., 5GB) from disk into System RAM.
  2. It checks "Does this fit on GPU?" -> No (or partially).
  3. It allocates space on GPU for _some_ layers.
  4. It forces the rest to stay in System RAM.
  5. **The Bottleneck:** This constant negotiation and mapping of 36+ layers across devices (GPU vs CPU) for a model that _barely_ fits in your total system memory (RAM + VRAM) is excruciatingly slow.

### 2. Disk I/O vs. Decompression

- The model is stored as `safetensors`.
- Loading 13 shards of ~4GB each means reading 50GB+ from disk.
- If your disk is an HDD (not NVMe SSD) or if the system is low on RAM (causing swap usage), this read speed plummets.

### 3. "Expandable Segments" Fragmentation

- We set `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`.
- While this _prevents_ OOM crashes, it can make memory allocation slower as it constantly resizes memory blocks during the loading process.

## Conclusion

The 11-minute load time is the **cost of running a 30B model on 12GB VRAM**. It is the "feature" that allows it to run at all. Without offloading (which causes the slow load), it would simply crash instantly with OOM.
