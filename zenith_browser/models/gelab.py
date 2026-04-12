"""
Zenith Browser Agent — GELab Model Adapter
============================================
Fast validator/verifier via Ollama. GELab-Zero-4B runs
in Ollama for instant inference (~1s per step).

Best at: Speed, structured output format, task completion signals
Weakness: Hallucinations (mitigated by using as validator, not primary)
"""

import base64
from typing import Optional
from PIL import Image
from io import BytesIO

from .base import BaseModelAdapter
from ..config import ModelConfig


GELAB_SYSTEM_PROMPT = """You are a GUI-Agent Validator.
Date: {date}.
Coordinate system: Top-left is (0,0), x-axis right, y-axis down, range 0-1000.

Your job is to VALIDATE whether the previous action succeeded by looking at the current screenshot.

Actions you can take:
1. CLICK: action:CLICK\tpoint:x,y
2. TYPE: action:TYPE\tvalue:content\tpoint:x,y
3. SCROLL: action:SCROLL\tdirection:down
4. COMPLETE: action:COMPLETE\treturn:result

Format:
<THINK> Reasoning contents </THINK>
explain:explanation\taction:action\tsummary:summary

{context}
"""


class GELabAdapter(BaseModelAdapter):
    """
    GELab-Zero-4B via Ollama. Extremely fast inference.
    Used primarily as the Validator agent.
    """

    def __init__(self, config: Optional[ModelConfig] = None):
        if config is None:
            from ..config import MODELS
            config = MODELS["gelab"]
        super().__init__(config)

    def load(self):
        """Verify Ollama model is available."""
        if self._loaded:
            return
        try:
            import ollama
            # Check if model is pulled
            models = ollama.list()
            available = [m.model for m in models.models] if hasattr(models, 'models') else []
            if not any(self.model_id in m for m in available):
                print(f"⚠️ {self.model_id} not found in Ollama. Pull it with: ollama pull {self.model_id}")
            self._loaded = True
            print(f"✅ {self.name} ready (Ollama).")
        except ImportError:
            print("❌ ollama package not installed. Run: pip install ollama")
        except Exception as e:
            print(f"⚠️ Ollama check: {e}. Will try anyway.")
            self._loaded = True

    def unload(self):
        """Force Ollama to unload the model from VRAM."""
        if not self._loaded:
            return
        try:
            import ollama
            ollama.chat(model=self.model_id, messages=[], keep_alive=0)
            self._loaded = False
            print(f"📥 {self.name} unloaded from VRAM.")
        except Exception as e:
            print(f"⚠️ Failed to unload {self.name}: {e}")

    def get_action(
        self,
        image: Image.Image,
        task: str,
        history: str = "",
        context: str = "",
        system_prompt: Optional[str] = None,
    ) -> str:
        """Get action from GELab via Ollama."""
        import ollama

        # Convert image to bytes
        buffered = BytesIO()
        image.save(buffered, format="PNG")
        img_bytes = buffered.getvalue()

        from datetime import date
        prompt = (system_prompt or GELAB_SYSTEM_PROMPT).format(
            date=date.today().isoformat(),
            context=context,
        )
        prompt += f"\nTask: {task}"
        if history:
            prompt += f"\nHistory: {history}"
        prompt += "\nCurrent Screenshot:"

        response = ollama.chat(
            model=self.model_id,
            messages=[{
                'role': 'user',
                'content': prompt,
                'images': [img_bytes],
            }],
            options={
                'temperature': self.config.temperature,
                'num_predict': self.config.max_tokens,
            },
        )
        return response['message']['content']

    def validate_action(
        self,
        before_image: Image.Image,
        after_image: Image.Image,
        expected_action: str,
        task: str,
    ) -> dict:
        """
        Validate whether an action succeeded by comparing before/after screenshots.
        Returns {"success": bool, "reason": str, "suggestion": str}.
        """
        import ollama

        # Convert both images to bytes
        buf_before = BytesIO()
        before_image.save(buf_before, format="PNG")
        bytes_before = buf_before.getvalue()

        buf_after = BytesIO()
        after_image.save(buf_after, format="PNG")
        bytes_after = buf_after.getvalue()

        prompt = f"""You are validating a browser action.

Task: {task}
Action taken: {expected_action}

Image 1 (BEFORE action):
Image 2 (AFTER action):

Did the action succeed? Look for changes between the two screenshots.
Reply in this exact format:
SUCCESS: yes/no
REASON: brief explanation
SUGGESTION: what to do next"""

        response = ollama.chat(
            model=self.model_id,
            messages=[{
                'role': 'user',
                'content': prompt,
                'images': [bytes_before, bytes_after],
            }],
            options={'temperature': 0.0, 'num_predict': 256},
        )
        
        text = response['message']['content']
        
        # Parse response
        success = "yes" in text.lower().split("SUCCESS:")[-1].split("\n")[0] if "SUCCESS:" in text else False
        reason = text.split("REASON:")[-1].split("\n")[0].strip() if "REASON:" in text else text
        suggestion = text.split("SUGGESTION:")[-1].strip() if "SUGGESTION:" in text else ""
        
        return {
            "success": success,
            "reason": reason,
            "suggestion": suggestion,
            "raw": text,
        }
