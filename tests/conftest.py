"""
Test configuration and fixtures for the Research Paper Explainer.
"""

import pytest
import asyncio
from typing import Generator
from unittest.mock import MagicMock, AsyncMock
from fastapi.testclient import TestClient

# Add backend to path
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_paper():
    """Create a mock Paper object for testing."""
    from backend.models import Paper
    
    return Paper(
        id="test-paper-123",
        title="Attention Is All You Need",
        authors=["Vaswani, A.", "Shazeer, N.", "Parmar, N."],
        abstract="The dominant sequence transduction models are based on complex recurrent or convolutional neural networks...",
        text="Full paper text here...",
        sections={
            "introduction": "We propose a new architecture...",
            "methodology": "The Transformer follows an encoder-decoder structure...",
            "results": "Experiments show our model achieves state-of-the-art..."
        },
        figures=[],
        equations=["E = mc^2", "\\frac{\\partial L}{\\partial w}"],
        references=[]
    )


@pytest.fixture
def mock_model_manager():
    """Mock the model manager to avoid loading actual models in tests."""
    manager = MagicMock()
    manager.load_model_for_task.return_value = (MagicMock(), MagicMock())
    manager.unload_model.return_value = None
    return manager


@pytest.fixture
def api_client():
    """Create FastAPI test client."""
    from backend.main_v2 import PaperExplainerAPI
    
    api = PaperExplainerAPI()
    return TestClient(api.app)


@pytest.fixture
def sample_latex():
    """Sample LaTeX equations for testing."""
    return [
        r"E = mc^2",
        r"\frac{d}{dx}f(x) = \lim_{h \to 0}\frac{f(x+h) - f(x)}{h}",
        r"\sum_{i=1}^{n} x_i = x_1 + x_2 + \ldots + x_n",
        r"P(A|B) = \frac{P(B|A)P(A)}{P(B)}"
    ]


@pytest.fixture
def sample_mermaid():
    """Sample Mermaid diagrams for testing."""
    return """
    graph TD
        A[Input] --> B[Processing]
        B --> C[Output]
    """
