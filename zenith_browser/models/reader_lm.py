import torch
import gc
from typing import Optional, List, Dict, Any
from transformers import AutoModelForCausalLM, AutoTokenizer
from .base import BaseModelAdapter
from ..config import ModelConfig

READER_SYSTEM_PROMPT = """You are a high-fidelity HTML-to-Markdown parser. 
Extract the core content from the provided HTML, maintaining structure, links, and technical details.
Exclude navigation, footers, and ads.
"""

class ReaderLMAdapter(BaseModelAdapter):
    def __init__(self, config: Optional[ModelConfig] = None):
        if config is None:
            config = ModelConfig(
                name="Zenith-Linguist",
                model_id="jinaai/ReaderLM-v2",
                backend="huggingface",
                role="parser",
                temperature=0.1
            )
        super().__init__(config)
        self.model = None
        self.tokenizer = None

    def load(self):
        if self._loaded:
            return
        print(f"🚀 Loading {self.model_id} (BF16/FP16)...")
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_id)
        self.model = AutoModelForCausalLM.from_pretrained(
            self.model_id,
            torch_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
            trust_remote_code=True,
            device_map="auto",
            low_cpu_mem_usage=True
        )
        self._loaded = True
        print(f"✅ {self.name} loaded.")

    def unload(self):
        if not self._loaded:
            return
        del self.model
        del self.tokenizer
        self.model = None
        self.tokenizer = None
        gc.collect()
        torch.cuda.empty_cache()
        self._loaded = False

    @property
    def is_vision(self) -> bool:
        return False

    def get_text_response(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
    ) -> str:
        if not self._loaded:
            self.load()

        full_prompt = f"{system_prompt or READER_SYSTEM_PROMPT}\n\nHTML Content:\n{prompt}\n\nMarkdown Output:"
        
        inputs = self.tokenizer(full_prompt, return_tensors="pt").to(self.model.device)
        
        with torch.inference_mode():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=4096,
                do_sample=False,
                repetition_penalty=1.1
            )
            
        response = self.tokenizer.decode(outputs[0][inputs.input_ids.shape[1]:], skip_special_tokens=True)
        return response.strip()
