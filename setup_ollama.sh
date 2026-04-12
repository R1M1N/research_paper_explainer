#!/bin/bash

# Zenith OS - Ollama Setup Script
# Creates Ollama models from the downloaded GGUF files.

MODELS_DIR="models/gguf"

create_model() {
    local name=$1
    local gguf=$2
    local mmproj=$3
    local system_prompt=$4
    local ctx_len=$5

    echo "🔨 Creating model: $name..."
    
    # Create temporary Modelfile
    echo "FROM $MODELS_DIR/$gguf" > Modelfile.tmp
    if [ ! -z "$mmproj" ]; then
        echo "ADAPTER $MODELS_DIR/$mmproj" >> Modelfile.tmp
    fi
    if [ ! -z "$system_prompt" ]; then
        echo "SYSTEM \"$system_prompt\"" >> Modelfile.tmp
    fi
    if [ ! -z "$ctx_len" ]; then
        echo "PARAMETER num_ctx $ctx_len" >> Modelfile.tmp
    fi
    
    # Set standard parameters for research tasks
    echo "PARAMETER temperature 0.3" >> Modelfile.tmp
    echo "PARAMETER top_p 0.9" >> Modelfile.tmp
    
    ollama create "$name" -f Modelfile.tmp
    rm Modelfile.tmp
    echo "✅ Model $name created."
}

# 1. Zenith Scout (AgentCPM-Explore)
create_model "zenith-scout" "AgentCPM-Explore.Q6_K.gguf" "" "You are an API Research Scout. Find information by calling APIs (ArXiv, GitHub, HF). Return structured findings." 8192

# 2. Zenith Navigator (MAI-UI)
create_model "zenith-navigator" "MAI-UI-8B.Q4_K_M.gguf" "MAI-UI-8B.mmproj-f16.gguf" "You are a GUI Navigator agent. Look at the screenshot and DOM context to perform actions (CLICK, TYPE, SCROLL) to reach the goal." 8192

# 3. Zenith Parser (MiniCPM-o)
create_model "zenith-parser" "MiniCPM-o-4_5-Q4_K_M.gguf" "vision/MiniCPM-o-4_5-vision-F16.gguf" "You are a high-fidelity document parser. Transcribe text, equations (LaTeX), and describe figures from images." 16384

# 4. Zenith Researcher (AgentCPM-Report)
create_model "zenith-researcher" "AgentCPM-Report-Q4_K_M.gguf" "" "You are a senior research scientist. Synthesize findings into expert-level reports with deep technical analysis." 32768

# 5. Zenith Validator (GELab-Zero)
create_model "zenith-validator" "stepfun-ai_GELab-Zero-4B-preview-Q6_K.gguf" "mmproj-stepfun-ai_GELab-Zero-4B-preview-f16.gguf" "You are an action validator. Compare screenshots before and after an action to confirm if it succeeded." 8192

# 6. Zenith Expert (OpenResearcher 30B)
create_model "zenith-expert" "OpenResearcher-30B-A3B-Q4_K_M.gguf" "" "You are the Zenith Expert Scientist. Combine all research, code, and data into a final sentient-level explanation." 32768

echo "🎉 All Zenith models are now ready in Ollama!"
ollama list | grep zenith
