#!/usr/bin/env python
"""
Start script for Research Paper Explainer Backend
"""
import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

# Now run the main application
from backend.main import app
import uvicorn

if __name__ == "__main__":
    print("🚀 Starting Research Paper Explainer Backend...")
    print("📍 API will be available at: http://localhost:8000")
    print("📚 API Docs available at: http://localhost:8000/docs")
    print("")
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        reload=False,  # Set to True for development
        log_level="info"
    )
