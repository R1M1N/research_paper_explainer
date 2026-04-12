"""
Zenith Browser Agent — MAI-UI Model Adapter
=============================================
Primary browser navigator. Loads MAI-UI-8B via Ollama.
Best at: strategic search queries, time filtering, site: operator
Now supports hybrid Vision + DOM indexing.
"""

import base64
import io
import ollama
from typing import Optional, List, Dict, Any
from PIL import Image

from .base import BaseModelAdapter
from ..config import ModelConfig


# MAI-UI system prompt with DOM support
MAI_UI_SYSTEM_PROMPT = """You are a GUI agent. You are given a task and your action history, with screenshots AND a DOM snippet. You need to perform the next action to complete the task.

## Output Format
<thinking> Your reasoning here </thinking>
<tool_call>
{{"name": "action", "arguments": {{"action": "ACTION_TYPE", ...}}}}
</tool_call>

## Action Space
1. click: {{"action": "click", "element_index": N}} — Click element with index N from the DOM context.
   Fallback: {{"action": "click", "coordinate": [x, y]}} — Click at coordinates (0-1000 range) if index is not clear.
2. type: {{"action": "type", "text": "content", "element_index": N}} — Type text into element N.
3. swipe: {{"action": "swipe", "coordinate": [x1, y1], "direction": "up/down/left/right"}} — Scroll
4. wait: {{"action": "wait"}} — Wait for page to load
5. terminate: {{"action": "terminate", "status": "success/failure"}} — Task complete
6. answer: {{"action": "answer", "text": "answer"}} — Provide answer

## Rules
- Today is {date}.
- You are running on a Desktop Browser (Chrome).
- **CRITICAL**: Use "element_index" whenever possible based on the [INDEX] labels in the DOM context.
- Coordinates are in [0, 1000] range where (0,0) is top-left.
- Write a small plan and finally summarize your next action in <thinking></thinking>.
- Return the correct json object within <tool_call></tool_call> XML tags.

{context}
"""


class MAIUIAdapter(BaseModelAdapter):
    """
    MAI-UI-8B adapter using Ollama.
    Supports vision and DOM context.
    """

    def __init__(self, config: Optional[ModelConfig] = None):
        if config is None:
            from ..config import MODELS
            config = MODELS["mai_ui"]
        super().__init__(config)

    def load(self):
        """Ollama handles loading automatically."""
        self._loaded = True
        print(f"✅ {self.name} ready (Ollama: {self.model_id}).")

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
        """Get next action from MAI-UI via Ollama."""
        # Convert PIL Image to bytes for Ollama
        buffered = io.BytesIO()
        image.save(buffered, format="PNG")
        img_bytes = buffered.getvalue()

        # Build prompt
        from datetime import date
        sys_prompt = (system_prompt or MAI_UI_SYSTEM_PROMPT).format(
            date=date.today().isoformat(),
            context=context,
        )

        prompt = f"Task: {task}"
        if history:
            prompt += f"\n\nAction History:\n{history}"
        
        prompt += "\n\nAnalyze the current screen and DOM context. What is the next action?"

        response = ollama.chat(
            model=self.model_id,
            messages=[
                {'role': 'system', 'content': sys_prompt},
                {'role': 'user', 'content': prompt, 'images': [img_bytes]},
            ],
            options={
                'temperature': self.config.temperature,
                'num_predict': self.config.max_tokens,
            },
        )
        
        return response['message']['content']
