"""
Zenith Browser Agent — Validator Agent
========================================
Checks if actions succeeded. Uses GELab for fast
before/after screenshot comparison.
Inspired by surfer-h-cli's Policy/Localizer/Validator pipeline.

The Validator:
  1. Captures screenshot BEFORE and AFTER action
  2. Asks GELab if the action had the intended effect
  3. Reports success/failure to the Navigator
"""

from typing import Optional
from PIL import Image

from ..models.gelab import GELabAdapter
from ..models.base import BaseModelAdapter


class ValidatorAgent:
    """
    Validates whether browser actions succeeded by comparing
    before/after screenshots using a fast VLM (GELab).
    """

    def __init__(self, model: Optional[BaseModelAdapter] = None):
        self.model = model or GELabAdapter()
        self._before_image: Optional[Image.Image] = None

    def capture_before(self, image: Image.Image):
        """Store the before-action screenshot."""
        self._before_image = image.copy()

    def validate(
        self,
        after_image: Image.Image,
        expected_action: str,
        task: str,
    ) -> dict:
        """
        Validate that the action succeeded.
        
        Args:
            after_image: Screenshot after the action
            expected_action: What action was taken
            task: The overall task goal
            
        Returns:
            {"success": bool, "reason": str, "suggestion": str}
        """
        if self._before_image is None:
            return {
                "success": True,
                "reason": "No before screenshot to compare",
                "suggestion": "",
            }

        if not self.model.is_loaded:
            self.model.load()

        # Use GELab's validate_action method
        if hasattr(self.model, 'validate_action'):
            result = self.model.validate_action(
                before_image=self._before_image,
                after_image=after_image,
                expected_action=expected_action,
                task=task,
            )
        else:
            # Fallback: simple pixel comparison
            result = self._pixel_validate(after_image)

        # Clear before image
        self._before_image = None
        
        return result

    def _pixel_validate(self, after_image: Image.Image) -> dict:
        """Fallback validation using pixel comparison."""
        from ..screenshot import ScreenshotDiffer
        differ = ScreenshotDiffer(threshold=0.02)
        differ._previous = self._before_image
        is_same = differ.is_same(after_image)
        
        return {
            "success": not is_same,
            "reason": "Screenshots identical — action had no effect" if is_same else "Screenshots differ — action likely succeeded",
            "suggestion": "Try a different approach" if is_same else "",
        }
