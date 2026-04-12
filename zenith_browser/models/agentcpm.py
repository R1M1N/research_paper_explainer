import torch
import gc
from typing import Optional, List, Dict, Any
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from datetime import date

from .base import BaseModelAdapter
from ..config import ModelConfig

SCOUT_SYSTEM_PROMPT = """You are an API Research Scout. You find information by calling APIs.
DO NOT OUTPUT REASONING. OUTPUT ONLY TOOL CALLS OR RESULTS.

Available tools:
1. huggingface_search(query, author, task, sort_by, limit)
   - sort_by: "lastModified", "downloads", "likes" (default: lastModified)
   - limit: max results (default: 20)
2. arxiv_search(query, max_results)
3. github_search(query, language)

## Rules
- Today is {date}.
- Return structured results as JSON.
- Use multiple API calls to cross-validate findings.
- NO conversational text. NO thinking steps.

## Output Format
TOOL_CALL: tool_name(arg1="value1", arg2="value2")
OR
RESULT: {{ ... }}
"""

class AgentCPMAdapter(BaseModelAdapter):
    def __init__(self, config: Optional[ModelConfig] = None):
        if config is None:
            config = ModelConfig(
                name="Zenith-Scout",
                model_id="openbmb/AgentCPM-Explore",
                backend="huggingface",
                role="scout",
                temperature=0.3
            )
        super().__init__(config)
        self.tokenizer = None
        self.model = None

    @property
    def is_vision(self) -> bool:
        return False

    def load(self):
        if self._loaded:
            return
        print(f"🚀 Loading {self.model_id} via Transformers...")
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_id, trust_remote_code=True)
        if self.config.quantization == "4bit":
            quant_config = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_compute_dtype=torch.float16,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
            )
            print(f"   (Using 4-bit quantization)")
        else:
            quant_config = None

        # Check for safetensors override in extra config
        use_safetensors = self.config.extra.get("use_safetensors", True)

        try:
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_id,
                torch_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
                quantization_config=quant_config,
                trust_remote_code=True,
                device_map="auto",
                low_cpu_mem_usage=True,
                use_safetensors=use_safetensors
            )
        except (KeyError, RuntimeError, ValueError) as e:
            # Fallback for models like Ouro that fail with device_map="auto" OR ToolMind failing with safetensors
            error_str = str(e)
            
            if "safetensors" in error_str.lower() and use_safetensors:
                print(f"   ⚠️ Safetensors load failed. Retrying with use_safetensors=False...")
                self.model = AutoModelForCausalLM.from_pretrained(
                    self.model_id,
                    torch_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
                    quantization_config=quant_config,
                    trust_remote_code=True,
                    device_map="auto",
                    low_cpu_mem_usage=True,
                    use_safetensors=False
                )
            elif "default" in error_str or "KeyError" in error_str:
                print(f"   ⚠️ 'device_map=\"auto\"' failed ({e}). Retrying with device_map=None & low_cpu_mem_usage=False...")
                self.model = AutoModelForCausalLM.from_pretrained(
                    self.model_id,
                    torch_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
                    quantization_config=quant_config,
                    trust_remote_code=True,
                    device_map=None,
                    low_cpu_mem_usage=False,
                    use_safetensors=use_safetensors
                )
                if torch.cuda.is_available():
                    self.model.to("cuda")
            else:
                raise e
        self._loaded = True
        print(f"✅ {self.name} loaded.")

    def unload(self):
        if not self._loaded:
            return
        print(f"📥 Unloading {self.name}...")
        del self.model
        del self.tokenizer
        self.model = None
        self.tokenizer = None
        gc.collect()
        torch.cuda.empty_cache()
        self._loaded = False

    def get_action(self, image, task, history="", context="", system_prompt=None) -> str:
        return self.get_text_response(f"Task: {task}\nContext: {context}", system_prompt)

    def get_text_response(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        if not self._loaded:
            self.load()

        sys = (system_prompt or SCOUT_SYSTEM_PROMPT).format(
            date=date.today().isoformat()
        )
        
        full_prompt = f"{sys}\n\nUser: {prompt}\nAssistant:"
        inputs = self.tokenizer(full_prompt, return_tensors="pt").to(self.model.device)

        with torch.inference_mode():
            try:
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=2048,
                    temperature=self.config.temperature,
                    do_sample=True if self.config.temperature > 0 else False
                )
            except Exception as e:
                print(f"   ⚠️ Generation failed ({e}). Retrying with use_cache=False...")
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=512, 
                    temperature=self.config.temperature,
                    do_sample=True if self.config.temperature > 0 else False,
                    use_cache=False
                )
        
        response = self.tokenizer.decode(outputs[0][inputs.input_ids.shape[1]:], skip_special_tokens=True)
        
        # Post-processing for Ouro / Thinking models
        if system_prompt and "numbered plan" in system_prompt:
             # Strip <thought> tags if present
             import re
             response = re.sub(r'<thought>.*?</thought>', '', response, flags=re.DOTALL)
             
             # Take only the first block that looks like a list
             lines = response.split("\n")
             cleaned_lines = []
             found_start = False
             for line in lines:
                 line = line.strip()
                 if re.match(r'^\d+\.', line):
                     found_start = True
                     cleaned_lines.append(line)
                 elif found_start and not line:
                     # Keep going through empty lines in case of list spacing
                     continue
                 elif found_start:
                     # Stop if we hit a non-list line after starting
                     break
                     
             if cleaned_lines:
                 return "\n".join(cleaned_lines)

             # Fallback: take first decent block
             blocks = [b.strip() for b in response.split("\n\n") if b.strip()]
             for b in blocks:
                 if any(c.isdigit() for c in b[:5]):
                     return b
        
        return response.strip()

    def create_plan(
        self,
        task: str,
        current_url: str = "",
        page_title: str = "",
        context: str = "",
        image: Optional[Any] = None,
    ) -> str:
        """
        Specialized method for the Cleaner (Planner) role.
        """
        prompt = f"""Task: {task}
Current URL: {current_url}
Page Title: {page_title}
History/Context: {context}

Mission: Create a detailed, numbered plan to achieve the task. Use as many steps as necessary to be comprehensive.
FORMAT:
1. Step one
2. Step two
...
N. Step N

RULES:
- NO conversational filler (e.g. "Here is the plan", "But", "Thus").
- NO reasoning blocks (unless part of a think block, but output the final plan clearly).
- NO markdown formatting (just numbered lines).
"""
        return self.get_text_response(prompt, system_prompt="You are a strategic web planner. Output ONLY the numbered list. Do not explain.")

    def research(self, query: str, tools_available: List[str], previous_findings: str = "") -> str:
        prompt = f"Query: {query}\nTools: {tools_available}\nPrevious: {previous_findings}"
        # Pass explicit system prompt to reinforce rules
        return self.get_text_response(prompt, system_prompt=SCOUT_SYSTEM_PROMPT)
