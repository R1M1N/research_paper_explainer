import io
import math
import torch
import gc
from typing import Optional, List, Dict, Any
from PIL import Image
from transformers import (
    AutoModelForVision2Seq, 
    AutoProcessor, 
    BitsAndBytesConfig
)

from .base import BaseModelAdapter
from ..config import ModelConfig

FARA_SYSTEM_PROMPT = """You are a web automation agent.
Function Signatures:
<tool_code>
{{
  "type": "function",
  "function": {{
    "name": "computer_use",
    "parameters": {{
      "properties": {{
        "action": {{
          "enum": ["type", "left_click", "scroll", "visit_url", "web_search", "wait", "terminate"],
          "type": "string"
        }},
        "text": {{"type": "string"}},
        "coordinate": {{"type": "array"}},
        "pixels": {{"type": "number"}},
        "url": {{"type": "string"}},
        "query": {{"type": "string"}},
        "time": {{"type": "number"}}
      }},
      "required": ["action"],
      "type": "object"
    }}
  }}
}}
</tool_code>
Return tool call in <tool_call> tags.
"""

class FaraAdapter(BaseModelAdapter):
    def __init__(self, config: Optional[ModelConfig] = None):
        if config is None:
            # Fallback for manual init
            config = ModelConfig(
                name="Zenith-Fara",
                model_id="microsoft/Fara-7B",
                backend="huggingface",
                role="navigator",
                temperature=0.1,
                quantization="4bit"
            )
        super().__init__(config)
        self.model = None
        self.processor = None

    def load(self):
        if self._loaded:
            return
            
        print(f"🚀 Loading {self.model_id} via Transformers (4-bit)...")
        
        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True
        )

        self.model = AutoModelForVision2Seq.from_pretrained(
            self.model_id,
            quantization_config=bnb_config,
            trust_remote_code=True,
            device_map="auto",
            low_cpu_mem_usage=True
        )
        self.processor = AutoProcessor.from_pretrained(self.model_id, trust_remote_code=True)
        self._loaded = True
        print(f"✅ {self.name} loaded on GPU.")

    def unload(self):
        if not self._loaded:
            return
        print(f"📥 Unloading {self.name}...")
        del self.model
        del self.processor
        self.model = None
        self.processor = None
        gc.collect()
        torch.cuda.empty_cache()
        self._loaded = False

    def _smart_resize(self, image: Image.Image, max_pixels: int = 640*640) -> Image.Image:
        w, h = image.size
        factor = 28
        h_bar = max(factor, round(h / factor) * factor)
        w_bar = max(factor, round(w / factor) * factor)
        if h_bar * w_bar > max_pixels:
            beta = math.sqrt((h * w) / max_pixels)
            h_bar = math.floor(h / beta / factor) * factor
            w_bar = math.floor(w / beta / factor) * factor
        return image.resize((w_bar, h_bar))

    def get_action(
        self,
        image: Image.Image,
        task: str,
        history: str = "",
        context: str = "",
        system_prompt: Optional[str] = None,
    ) -> str:
        if not self._loaded:
            self.load()

        # Prep image
        image = image.convert("RGB")
        resized_img = self._smart_resize(image)
        w, h = resized_img.size

        # Format prompt
        sys_msg = (system_prompt or FARA_SYSTEM_PROMPT).format(width=w, height=h)
        prompt = f"Task: {task}\nHistory:\n{history}\n\nWhat is the next action?"

        messages = [
            {"role": "system", "content": [{"type": "text", "text": sys_msg}]},
            {"role": "user", "content": [
                {"type": "image", "image": resized_img},
                {"type": "text", "text": prompt}
            ]}
        ]

        text = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.processor(text=[text], images=[resized_img], padding=True, return_tensors="pt").to(self.model.device)

        with torch.inference_mode():
            generated_ids = self.model.generate(
                **inputs,
                max_new_tokens=512,
                do_sample=False,
                num_beams=1
            )

        # Trim inputs
        input_len = inputs.input_ids.shape[1]
        response_ids = generated_ids[:, input_len:]
        response = self.processor.batch_decode(
            response_ids, skip_special_tokens=True, clean_up_tokenization_spaces=False
        )[0]

        return response.strip()
