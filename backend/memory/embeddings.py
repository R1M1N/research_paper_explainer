"""
Zenith Embedding Engine

Provides a unified interface for embedding generation, handling:
- Ollama API Integration (Qwen3-Embedding)
- Batch Processing
- Dimension Standardization (1024 for Qwen3)
"""

import logging
import requests
import numpy as np
from typing import List, Union, Optional

logger = logging.getLogger(__name__)

class EmbeddingEngine:
    def __init__(self, model_name: str = "qwen3-embedding:0.6b", base_url: str = "http://localhost:11434"):
        self.model_name = model_name
        self.base_url = f"{base_url}/api/embeddings"
        self._embedding_dim = 1024  # Standard for Qwen3-0.6B
        logger.info(f"Initialized Ollama Embedding Engine with model: {self.model_name}")

    @property
    def dimension(self) -> int:
        """Return the embedding dimension."""
        return self._embedding_dim

    def embed(self, texts: Union[str, List[str]], batch_size: int = 32) -> np.ndarray:
        """
        Generate embeddings via Ollama API.
        
        Args:
            texts: Single string or list of strings.
            batch_size: Not strictly used for Ollama API which is per-prompt, but handled for compatibility.
            
        Returns:
            Numpy array of embeddings (Shape: [N, D]).
        """
        if isinstance(texts, str):
            texts = [texts]
            
        if not texts:
            return np.array([])

        embeddings_list = []
        for text in texts:
            try:
                response = requests.post(
                    self.base_url,
                    json={"model": self.model_name, "prompt": text},
                    timeout=30
                )
                response.raise_for_status()
                data = response.json()
                embeddings_list.append(data["embedding"])
            except Exception as e:
                logger.error(f"Ollama embedding failed for text: {text[:50]}... Error: {e}")
                # Return zero vector on failure to maintain index integrity
                embeddings_list.append([0.0] * self._embedding_dim)

        return np.array(embeddings_list).astype('float32')

    def unload(self):
        """No-op for API-based embedding."""
        pass

# Singleton instance for global access
_embedding_engine = None

def get_embedding_engine(model_name: str = "qwen3-embedding:0.6b") -> EmbeddingEngine:
    global _embedding_engine
    if _embedding_engine is None:
        _embedding_engine = EmbeddingEngine(model_name)
    return _embedding_engine
