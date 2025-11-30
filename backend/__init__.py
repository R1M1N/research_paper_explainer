"""
Research Paper Explainer Backend
Complete implementation for AI-powered paper analysis and comparison
"""

__version__ = "1.0.0"
__author__ = "MiniMax Agent"

from .main import app
from .models import Paper, AnalysisResult, ComparisonResult, ExplanationResult
from .agents import SimpleExplainerAgent, TechnicalExplainerAgent, VLMAnalysisAgent, ComparisonAgent, QAAgent
from .document_processors import PDFProcessor, ImageExtractor
from .vector_database import VectorStore

__all__ = [
    "app",
    "Paper",
    "AnalysisResult", 
    "ComparisonResult",
    "ExplanationResult",
    "SimpleExplainerAgent",
    "TechnicalExplainerAgent", 
    "VLMAnalysisAgent",
    "ComparisonAgent",
    "QAAgent",
    "PDFProcessor",
    "ImageExtractor",
    "VectorStore"
]