"""
Research Paper Explainer Backend v2.0
New agentic architecture with multi-level explanations
"""

__version__ = "2.0.0"
__author__ = "Research Paper Explainer"

# Core models
from .models import Paper, AnalysisResult, ComparisonResult, ExplanationResult

# Document processing
from .document_processors import PDFProcessor, ImageExtractor

# Vector database
from .vector_database import VectorStore

# Model manager
from .model_manager import get_model_manager, TaskType, IntelligentModelManager

# New agentic architecture
from .agents import (
    BaseAgent,
    ExplainerAgent,
    ComplexityLevel,
    QAAgent,
    Orchestrator,
)

# Tools
from .tools import (
    RetrievalTool,
    PaperFetcher,
)

__all__ = [
    # Version
    "__version__",
    # Models
    "Paper",
    "AnalysisResult", 
    "ComparisonResult",
    "ExplanationResult",
    # Document processing
    "PDFProcessor",
    "ImageExtractor",
    # Vector DB
    "VectorStore",
    # Model manager
    "get_model_manager",
    "TaskType",
    "IntelligentModelManager",
    # Agents
    "BaseAgent",
    "ExplainerAgent",
    "ComplexityLevel",
    "QAAgent",
    "Orchestrator",
    # Tools
    "RetrievalTool",
    "PaperFetcher",
]