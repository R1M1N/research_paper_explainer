"""
Zenith Browser Agent — Base Model Adapter
==========================================
Abstract interface that all model adapters must implement.
Supports both VLM (vision) and text-only models.
"""

from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
from PIL import Image

from ..config import ModelConfig


class BaseModelAdapter(ABC):
    """
    Abstract base for all model adapters.
    Each adapter wraps a specific model (HuggingFace, Ollama, vLLM)
    and provides a unified interface.
    """

    def __init__(self, config: ModelConfig):
        self.config = config
        self.name = config.name
        self.model_id = config.model_id
        self._loaded = False

    @abstractmethod
    def load(self):
        """Load the model into memory. Called once at startup."""
        pass

    @abstractmethod
    def unload(self):
        """Unload the model from memory."""
        pass

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    @property
    def is_vision(self) -> bool:
        """Whether this model accepts image input."""
        return True  # Override in text-only models

    # ─── Vision Model Interface ────────────────────────────────

    @abstractmethod
    def get_action(
        self,
        image: Image.Image,
        task: str,
        history: str = "",
        context: str = "",
        system_prompt: Optional[str] = None,
    ) -> str:
        """
        Given a screenshot and context, return the raw model output
        containing the next action.
        
        Args:
            image: Current screenshot as PIL Image
            task: The user's task/goal
            history: Action history text
            context: State memory context
            system_prompt: Optional override system prompt
            
        Returns:
            Raw model output string (to be parsed by ActionParser)
        """
        pass

    # ─── Text Model Interface ─────────────────────────────────

    def get_text_response(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
    ) -> str:
        """
        For text-only models (like AgentCPM-Explore).
        Override in text-only adapters.
        """
        raise NotImplementedError(f"{self.name} doesn't support text-only queries")

    # ─── Tool Calling Interface ────────────────────────────────

    def call_with_tools(
        self,
        prompt: str,
        tools: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        For models that support tool/function calling.
        Override in models that support this.
        """
        raise NotImplementedError(f"{self.name} doesn't support tool calling")

    def __repr__(self):
        status = "loaded" if self._loaded else "not loaded"
        return f"<{self.__class__.__name__}({self.name}, {status})>"
