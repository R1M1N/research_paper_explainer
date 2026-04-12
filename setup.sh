#!/bin/bash

# ZenithOS Agent Layer Setup Script

echo "Initializing ZenithOS Agent Layer..."

# 1. Update and Install System Dependencies
echo "Installing system dependencies..."
sudo apt update
sudo apt install -y python3 python3-pip python3-venv git curl pulseaudio portaudio19-dev xclip xsel rofi dmenu libqt6widgets6

# 2. Setup Python Virtual Environment
echo "Setting up Python virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "Virtual environment created."
else
    echo "Virtual environment already exists."
fi

# 3. Activate and Install Python Packages
source venv/bin/activate

echo "Installing Python libraries..."
# Core AI libs
pip install mcp anthropic-mcp speechrecognition pyaudio requests

# GUI libs
pip install PyQt6

echo "Setup complete! Active your venv with: source venv/bin/activate"
