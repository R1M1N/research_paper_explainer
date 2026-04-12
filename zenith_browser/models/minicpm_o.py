import io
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

PARSER_SYSTEM_PROMPT = """You are a high-fidelity document parser. 
Your goal is to extract ALL content from this image accurately.

## Rules
1. **Transcription**: Transcribe all text, preserving headings and layout.
2. **Equations**: Convert all mathematical formulas into LaTeX format (e.g., $E=mc^2$).
3. **Graphics**: Describe any diagrams, tables, or plots in detail.
4. **Citations**: Preserve all citations (e.g., [12]).

Output in clean Markdown format.
"""

class MiniCPMOAdapter(BaseModelAdapter):
    def __init__(self, config: Optional[ModelConfig] = None):
        if config is None:
            # Fallback for manual init
            config = ModelConfig(
                name="Zenith-Parser",
                model_id="openbmb/MiniCPM-o-4.5",
                backend="huggingface",
                role="parser",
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
        
        # Format prompt
        sys_msg = system_prompt or PARSER_SYSTEM_PROMPT
        prompt = f"Parse this page: {task}"

        messages = [
            {"role": "system", "content": [{"type": "text", "text": sys_msg}]},
            {"role": "user", "content": [
                {"type": "image", "image": image},
                {"type": "text", "text": prompt}
            ]}
        ]

        text = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.processor(text=[text], images=[image], padding=True, return_tensors="pt").to(self.model.device)

        with torch.inference_mode():
            generated_ids = self.model.generate(
                **inputs,
                max_new_tokens=2048,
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
