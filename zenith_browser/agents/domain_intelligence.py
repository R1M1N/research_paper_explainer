"""
🧠 RPE Domain Intelligence & Quality Scoring
===========================================

This module provides two core capabilities ported from ZenithOS:
1. Domain Classification (The Organic Map): Categorizing research topics into functional domains.
2. Quality Scoring: Evaluating the "health" of associated research repositories.
"""

import os
from typing import Dict, List, Optional
from pathlib import Path

# THE ORGANIC MAP (Ported from ZenithOS global_organ_sorter.py)
ORGANIC_MAP = {
    "knowledge_grid": {
        "label": "🕸️ Knowledge Grid (Browsing/Extraction)",
        "keywords": ["scraping", "crawling", "automation", "proxy", "stealth", "headless", "browser", "playwright", "selenium"]
    },
    "visual_cortex": {
        "label": "👁️ Visual Cortex (Computer Vision)",
        "keywords": ["yolo", "opencv", "segmentation", "detection", "ocr", "vision", "cnn", "resnet", "vlm", "clip"]
    },
    "genesis_engine": {
        "label": "🌌 Genesis Engine (Physics/Math)",
        "keywords": ["physics", "simulation", "math", "numpy", "scipy", "matrix", "gravity", "geometry", "rdkit"]
    },
    "generative_ui": {
        "label": "🎨 Generative UI (Interface)",
        "keywords": ["react", "svelte", "dashboard", "frontend", "css", "canvas", "webgl", "d3", "visualization"]
    },
    "babel_stream": {
        "label": "🗣️ Babel Stream (Audio/Speech)",
        "keywords": ["audio", "speech", "tts", "stt", "whisper", "voice", "synthesis", "spectral"]
    },
    "cortex_kernel": {
        "label": "🧠 Cortex Kernel (Logic/LLM)",
        "keywords": ["llm", "transformer", "attention", "agent", "reasoning", "prompt", "mcts", "planning", "memory", "retrieval"]
    }
}

class DomainClassifier:
    """Classifies research snippets into organic domains."""
    
    @staticmethod
    def classify(content: str) -> List[str]:
        """Classify content based on keyword density."""
        content_lower = content.lower()
        matched_domains = []
        
        for domain, info in ORGANIC_MAP.items():
            if any(key in content_lower for key in info["keywords"]):
                matched_domains.append(info["label"])
                
        return matched_domains if matched_domains else ["Unknown (General)"]

class QualityScorer:
    """Evaluates the health and quality of research-associated repositories."""
    
    @staticmethod
    def calculate_repo_score(repo_data: Dict) -> int:
        """
        Calculate a health score (0-100) based on repository metadata.
        Ported from ZenithOS harvester.py health-check logic.
        """
        score = 0
        
        # 1. Documentation presence (+40)
        if repo_data.get("has_readme"): score += 20
        if repo_data.get("has_docs_folder"): score += 20
        
        # 2. Project structure (+30)
        if repo_data.get("has_tests"): score += 15
        if repo_data.get("has_setup"): score += 15 # setup.py, pyproject.toml, etc.
        
        # 3. Activity/Popularity (+30)
        stars = repo_data.get("stars", 0)
        if stars > 1000: score += 15
        elif stars > 100: score += 10
        elif stars > 10: score += 5
        
        forks = repo_data.get("forks", 0)
        if forks > 100: score += 15
        elif forks > 10: score += 10
        elif forks > 0: score += 5
        
        return min(100, score)

    @staticmethod
    def assess_paper_quality(paper: Dict) -> Dict:
        """Assess the quality of a paper object."""
        assessment = {
            "score": 0,
            "flags": [],
            "verdict": "Unknown"
        }
        
        score = 0
        citation_count = paper.get("citation_count", 0)
        
        # Scale score based on citations (logarithmic-ish)
        if citation_count > 1000: score += 50
        elif citation_count > 100: score += 30
        elif citation_count > 10: score += 15
        
        # Check for venue (Peer review surrogate)
        venue = paper.get("venue", "").lower()
        if any(v in venue for v in ["cvpr", "nips", "neurips", "icml", "arxiv"]):
            score += 20
            
        # Check for code links
        if paper.get("code_urls"):
            score += 30
            assessment["flags"].append("Has Implementation")
            
        assessment["score"] = min(100, score)
        
        if score > 70: assessment["verdict"] = "High Quality / Influential"
        elif score > 40: assessment["verdict"] = "Academic / Verified"
        else: assessment["verdict"] = "Emerging / Pre-print"
        
        return assessment
