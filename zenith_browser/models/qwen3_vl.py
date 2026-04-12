"""
Zenith Browser Agent — Qwen3-VL Thinking Adapter
==================================================
Planner model via Ollama. Qwen3-VL-8B-Thinking has the
best reasoning quality but inconsistent output format.
Used as the Planner: decides WHAT to do, not HOW.

Best at: Strategic planning, creative navigation ideas
Weakness: Essay-length output, format inconsistency (we only use it for planning text)
"""

import base64
from typing import Optional
from PIL import Image
from io import BytesIO

from .base import BaseModelAdapter
from ..config import ModelConfig


PLANNER_SYSTEM_PROMPT = """You are a browser task PLANNER. Your job is to decide WHAT to do, not HOW.

Given a task and the current browser state, create a step-by-step plan.

## Rules
- Today is {date}.
- Output a numbered plan. Use as many steps as necessary.
- Each step should be a clear, actionable instruction.
- If you've tried something that failed (see context), suggest a DIFFERENT approach.
- Focus on STRATEGY, not coordinates or UI elements.

## Example Output
PLAN:
1. Navigate to HuggingFace models page
2. Filter by author "facebook" and task "image-to-3d"
3. Sort by "recently updated" to find this month's models
4. Check each result's model card for release date
5. Compile list of all matching models

{context}
"""


class Qwen3VLAdapter(BaseModelAdapter):
    """
    Qwen3-VL-8B Thinking via Ollama.
    Used as the Planner agent — generates strategic plans.
    """

    def __init__(self, config: Optional[ModelConfig] = None):
        if config is None:
            from ..config import MODELS
            config = MODELS["qwen3_vl"]
        super().__init__(config)

    def load(self):
        """Verify Ollama model is available."""
        if self._loaded:
            return
        try:
            import ollama
            self._loaded = True
            print(f"✅ {self.name} ready (Ollama).")
        except ImportError:
            print("❌ ollama package not installed.")

    def unload(self):
        """Force Ollama to unload the model from VRAM."""
        if not self._loaded:
            return
        try:
            import ollama
            # Setting keep_alive to 0 forces immediate unload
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
        """Get a strategic PLAN from Qwen3-VL (not direct actions)."""
        import ollama

        buffered = BytesIO()
        image.save(buffered, format="PNG")
        img_bytes = buffered.getvalue()

        from datetime import date
        prompt = (system_prompt or PLANNER_SYSTEM_PROMPT).format(
            date=date.today().isoformat(),
            context=context,
        )
        prompt += f"\n\nTask: {task}"
        if history:
            prompt += f"\n\nPrevious attempts:\n{history}"
        prompt += "\n\nLook at the current screenshot and create a plan (MUST start with 'PLAN:'):"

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

    def create_plan(
        self,
        task: str,
        current_url: str,
        page_title: str,
        context: str = "",
        image: Optional[Image.Image] = None,
    ) -> str:
        """
        Create a strategic plan for a task. Can work with or without screenshots.
        """
        import ollama

        from datetime import date
        prompt = PLANNER_SYSTEM_PROMPT.format(
            date=date.today().isoformat(),
            context=context,
        )
        prompt += f"\n\nTask: {task}"
        prompt += f"\nCurrent URL: {current_url}"
        prompt += f"\nPage title: {page_title}"
        prompt += "\n\nCreate a step-by-step plan (MUST start with 'PLAN:'):"

        messages = [{'role': 'user', 'content': prompt}]
        
        # Add image if available
        if image:
            buffered = BytesIO()
            image.save(buffered, format="PNG")
            img_bytes = buffered.getvalue()
            messages[0]['images'] = [img_bytes]

        response = ollama.chat(
            model=self.model_id,
            messages=messages,
            options={
                'temperature': self.config.temperature,
                'num_predict': self.config.max_tokens,
            },
        )
        content = response['message']['content']
        if not content.strip():
            print(f"   ⚠️ [DEBUG] Ollama returned empty content for {self.model_id}. Response object: {response}")
        return content
