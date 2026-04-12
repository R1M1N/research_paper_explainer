#!/bin/bash

# Zenith OS - Model Downloader Script
# Optimized for RTX 4080 (12GB VRAM)
# Downloads ONLY the specific GGUF files needed.

mkdir -p models/gguf

echo "🚀 Starting download of optimized GGUF stack..."

# 1. AgentCPM-Explore (Scout) - Q6 for high precision API calls
huggingface-cli download openbmb/AgentCPM-Explore-GGUF AgentCPM-Explore.Q6_K.gguf --local-dir models/gguf --local-dir-use-symlinks False

# 2. MAI-UI (Navigator) - Q4 + Vision Adapter
huggingface-cli download mradermacher/MAI-UI-8B-GGUF MAI-UI-8B.Q4_K_M.gguf --local-dir models/gguf --local-dir-use-symlinks False
huggingface-cli download mradermacher/MAI-UI-8B-GGUF MAI-UI-8B.mmproj-f16.gguf --local-dir models/gguf --local-dir-use-symlinks False

# 3. MiniCPM-o-4.5 (RPE Parser) - Q4 + Vision Adapter
huggingface-cli download openbmb/MiniCPM-o-4_5-gguf MiniCPM-o-4_5-Q4_K_M.gguf --local-dir models/gguf --local-dir-use-symlinks False
huggingface-cli download openbmb/MiniCPM-o-4_5-gguf vision/MiniCPM-o-4_5-vision-f16.gguf --local-dir models/gguf --local-dir-use-symlinks False

# 4. AgentCPM-Report (RPE Synthesizer)
huggingface-cli download openbmb/AgentCPM-Report-GGUF AgentCPM-Report-Q4_K_M.gguf --local-dir models/gguf --local-dir-use-symlinks False

# 5. GELab-Zero (Validator) - Q6 + Vision Adapter
huggingface-cli download bartowski/stepfun-ai_GELab-Zero-4B-preview-GGUF stepfun-ai_GELab-Zero-4B-preview-Q6_K.gguf --local-dir models/gguf --local-dir-use-symlinks False
huggingface-cli download bartowski/stepfun-ai_GELab-Zero-4B-preview-GGUF mmproj-stepfun-ai_GELab-Zero-4B-preview-f16.gguf --local-dir models/gguf --local-dir-use-symlinks False

# 6. OpenResearcher (30B Expert Brain) - Q4 (Will offload to System RAM)
huggingface-cli download OpenResearcher/OpenResearcher-30B-A3B-GGUF OpenResearcher-30B-A3B-Q4_K_M.gguf --local-dir models/gguf --local-dir-use-symlinks False

echo "✅ All specific GGUF files downloaded to models/gguf/"
echo "Next step: Run 'ollama create' for each to install them."
