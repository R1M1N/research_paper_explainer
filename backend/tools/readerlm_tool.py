"""
ReaderLM Tool — Local HTML → Markdown Conversion

Uses jinaai/ReaderLM-v2 to convert raw HTML into clean, structured Markdown.
This is a LOCAL replacement for Jina Reader API (jina_search.py:read_url()),
with zero API costs, no rate limits, and full offline capability.

ReaderLM-v2 excels at:
  - Preserving document structure (headings, lists, tables)
  - Code fences and syntax highlighting
  - LaTeX equation preservation
  - Nested list handling
  - Table conversion

Model: jinaai/ReaderLM-v2 (1.5B parameters, ~3GB VRAM with FP16)
Context: 256K tokens (practically optimal at 16K-32K)

Reference: https://huggingface.co/jinaai/ReaderLM-v2
"""

import gc
import json
import logging
import time
from typing import Optional, Dict, Any

import torch

from .html_cleaner import regex_clean, truncate_html, extract_body_content

logger = logging.getLogger(__name__)


class ReaderLMTool:
    """
    Local HTML → Markdown converter using ReaderLM-v2.

    Features:
      - Lazy model loading (loads only when first called)
      - Automatic HTML pre-cleaning (script/style/meta removal)
      - HTML truncation for context window safety
      - Supports custom instructions
      - Supports HTML → JSON extraction with a schema
      - Proper VRAM cleanup on unload

    Usage:
        reader = ReaderLMTool()

        # HTML → Markdown
        markdown = reader.html_to_markdown(html_string)

        # HTML → JSON (with schema)
        json_data = reader.html_to_json(html_string, schema)

        # Cleanup
        reader.unload()
    """

    MODEL_ID = "jinaai/ReaderLM-v2"
    DEFAULT_MAX_NEW_TOKENS = 2048
    DEFAULT_TEMPERATURE = 0.0  # Deterministic
    DEFAULT_REPETITION_PENALTY = 1.08  # From official docs
    # Max HTML tokens before truncation (conservative for quality)
    MAX_HTML_TOKENS = 24000

    def __init__(
        self,
        model_id: str = None,
        device: str = "auto",
        use_quantization: bool = False,
        max_new_tokens: int = None,
    ):
        """
        Initialize ReaderLM tool (model loaded lazily on first call).

        Args:
            model_id: HuggingFace model ID (default: jinaai/ReaderLM-v2)
            device: 'auto', 'cuda', or 'cpu'
            use_quantization: Use 4-bit quantization (saves VRAM but slower)
            max_new_tokens: Maximum tokens for generated output
        """
        self.model_id = model_id or self.MODEL_ID
        self.device = device
        self.use_quantization = use_quantization
        self.max_new_tokens = max_new_tokens or self.DEFAULT_MAX_NEW_TOKENS

        # Lazy-loaded
        self._model = None
        self._tokenizer = None
        self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def _load_model(self):
        """Load ReaderLM-v2 model and tokenizer."""
        if self._loaded:
            return

        logger.info(f"Loading ReaderLM model: {self.model_id}")
        start_time = time.time()

        try:
            from transformers import AutoModelForCausalLM, AutoTokenizer

            self._tokenizer = AutoTokenizer.from_pretrained(
                self.model_id,
                trust_remote_code=True,
                local_files_only=True,
            )

            load_kwargs = {
                "trust_remote_code": True,
                "local_files_only": True,
                "torch_dtype": torch.float16,
                "low_cpu_mem_usage": True,
            }

            if self.use_quantization:
                from transformers import BitsAndBytesConfig
                load_kwargs["quantization_config"] = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_use_double_quant=True,
                )
                load_kwargs["device_map"] = "auto"
            else:
                if self.device == "auto":
                    load_kwargs["device_map"] = "auto"
                else:
                    load_kwargs["device_map"] = None

            self._model = AutoModelForCausalLM.from_pretrained(
                self.model_id, **load_kwargs
            )

            # If no device_map and explicit device, move manually
            if self.device != "auto" and "device_map" not in load_kwargs:
                self._model = self._model.to(self.device)

            self._loaded = True
            load_time = time.time() - start_time
            vram_gb = torch.cuda.max_memory_allocated() / 1e9 if torch.cuda.is_available() else 0

            logger.info(
                f"✅ ReaderLM loaded in {load_time:.1f}s "
                f"(VRAM: {vram_gb:.2f}GB)"
            )

        except Exception as e:
            logger.error(f"❌ Failed to load ReaderLM: {e}")
            raise

    def _create_prompt(
        self,
        html: str,
        instruction: str = None,
        schema: str = None,
    ) -> str:
        """
        Create a properly formatted prompt for ReaderLM-v2.
        Uses the official prompt format from HuggingFace docs.

        Args:
            html: Pre-cleaned HTML content
            instruction: Custom instruction (overrides default)
            schema: JSON schema string (switches to JSON extraction mode)

        Returns:
            Formatted prompt string (with chat template applied)
        """
        if not instruction:
            instruction = (
                "Extract the main content from the given HTML "
                "and convert it to Markdown format."
            )

        if schema:
            instruction = (
                "Extract the specified information from the given HTML "
                "and present it in a structured JSON format."
            )
            prompt = (
                f"{instruction}\n"
                f"```html\n{html}\n```\n"
                f"The JSON schema is as follows:"
                f"```json\n{schema}\n```"
            )
        else:
            prompt = f"{instruction}\n```html\n{html}\n```"

        messages = [{"role": "user", "content": prompt}]

        return self._tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )

    def _generate(self, prompt: str) -> str:
        """
        Run inference on the loaded model.

        Args:
            prompt: Formatted prompt string

        Returns:
            Generated text (decoded, prompt removed)
        """
        inputs = self._tokenizer.encode(prompt, return_tensors="pt")

        # Move to model device
        if hasattr(self._model, "device"):
            inputs = inputs.to(self._model.device)

        with torch.no_grad():
            outputs = self._model.generate(
                inputs,
                max_new_tokens=self.max_new_tokens,
                temperature=self.DEFAULT_TEMPERATURE,
                do_sample=False,
                repetition_penalty=self.DEFAULT_REPETITION_PENALTY,
            )

        # Decode only the new tokens (skip the prompt)
        generated = self._tokenizer.decode(
            outputs[0][inputs.shape[1]:],
            skip_special_tokens=True,
        )

        return generated.strip()

    def html_to_markdown(
        self,
        html: str,
        instruction: str = None,
        clean: bool = True,
        extract_body: bool = True,
    ) -> Dict[str, Any]:
        """
        Convert HTML to clean Markdown using ReaderLM-v2.

        Args:
            html: Raw HTML string
            instruction: Custom instruction for the model
            clean: Pre-clean the HTML (remove scripts, styles, etc.)
            extract_body: Extract only <body> content before processing

        Returns:
            Dict with keys:
              - 'markdown': The converted markdown string
              - 'model': Model ID used
              - 'processing_time': Time in seconds
              - 'input_chars': Character count of input HTML
              - 'output_chars': Character count of output markdown
        """
        self._load_model()
        start_time = time.time()

        # Pre-process HTML
        if extract_body:
            html = extract_body_content(html)
        if clean:
            html = regex_clean(html, clean_svg=True, clean_base64=True)

        input_chars = len(html)

        # Truncate if too long
        html = truncate_html(html, max_tokens=self.MAX_HTML_TOKENS)

        # Create and run prompt
        prompt = self._create_prompt(html, instruction=instruction)
        markdown = self._generate(prompt)

        processing_time = time.time() - start_time
        logger.info(
            f"ReaderLM: {input_chars} chars HTML → {len(markdown)} chars MD "
            f"in {processing_time:.2f}s"
        )

        return {
            "markdown": markdown,
            "model": self.model_id,
            "processing_time": processing_time,
            "input_chars": input_chars,
            "output_chars": len(markdown),
        }

    def html_to_json(
        self,
        html: str,
        schema: str,
        clean: bool = True,
        extract_body: bool = True,
    ) -> Dict[str, Any]:
        """
        Extract structured JSON from HTML using ReaderLM-v2.

        Note: For dedicated JSON extraction, prefer SchematronTool.
        ReaderLM's JSON mode is a bonus feature, not its primary strength.

        Args:
            html: Raw HTML string
            schema: JSON Schema string defining the output structure
            clean: Pre-clean the HTML
            extract_body: Extract only <body> content

        Returns:
            Dict with keys:
              - 'data': Parsed JSON object (or None if parsing failed)
              - 'raw': Raw string output from model
              - 'valid_json': Boolean indicating if JSON was parseable
              - 'model': Model ID used
              - 'processing_time': Time in seconds
        """
        self._load_model()
        start_time = time.time()

        # Pre-process
        if extract_body:
            html = extract_body_content(html)
        if clean:
            html = regex_clean(html, clean_svg=True, clean_base64=True)

        html = truncate_html(html, max_tokens=self.MAX_HTML_TOKENS)

        # Create and run prompt
        prompt = self._create_prompt(html, schema=schema)
        raw_output = self._generate(prompt)

        # Protected JSON extraction
        parsed_data, is_valid = _safe_extract_json(raw_output)

        processing_time = time.time() - start_time
        logger.info(
            f"ReaderLM JSON: valid={is_valid} in {processing_time:.2f}s"
        )

        return {
            "data": parsed_data,
            "raw": raw_output,
            "valid_json": is_valid,
            "model": self.model_id,
            "processing_time": processing_time,
        }

    def unload(self):
        """Unload model from VRAM and clean up memory."""
        if self._loaded:
            logger.info("Unloading ReaderLM model...")
            del self._model
            del self._tokenizer
            self._model = None
            self._tokenizer = None
            self._loaded = False
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            logger.info("ReaderLM unloaded, VRAM freed.")

    def __del__(self):
        """Cleanup on garbage collection."""
        try:
            self.unload()
        except Exception:
            pass


# ─── Protected JSON Extraction ───────────────────────────────────────────

def _safe_extract_json(text: str):
    """
    Safely extract JSON from a model's raw output.
    Handles common LLM quirks:
      - Extra text before/after JSON
      - Markdown code fences (```json ... ```)
      - Trailing garbage (repeated braces, notes)

    Args:
        text: Raw model output string

    Returns:
        Tuple of (parsed_dict_or_none, is_valid_bool)
    """
    if not text:
        return None, False

    # Attempt 1: Direct parse
    try:
        return json.loads(text), True
    except json.JSONDecodeError:
        pass

    # Attempt 2: Extract from markdown code fence
    import re
    fence_match = re.search(r"```(?:json)?\s*\n?(.*?)```", text, re.DOTALL)
    if fence_match:
        try:
            return json.loads(fence_match.group(1).strip()), True
        except json.JSONDecodeError:
            pass

    # Attempt 3: Find first { ... last }
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        candidate = text[first_brace:last_brace + 1]
        try:
            return json.loads(candidate), True
        except json.JSONDecodeError:
            pass

    # Attempt 4: Find first [ ... last ]
    first_bracket = text.find("[")
    last_bracket = text.rfind("]")
    if first_bracket != -1 and last_bracket != -1 and last_bracket > first_bracket:
        candidate = text[first_bracket:last_bracket + 1]
        try:
            return json.loads(candidate), True
        except json.JSONDecodeError:
            pass

    logger.warning(f"Failed to extract valid JSON from output ({len(text)} chars)")
    return None, False


# ─── Singleton Access ─────────────────────────────────────────────────────

_reader_instance: Optional[ReaderLMTool] = None


def get_reader_tool(
    model_id: str = None,
    use_quantization: bool = False,
) -> ReaderLMTool:
    """
    Get a singleton ReaderLM tool instance.
    Lazy-loads the model on first use.

    Args:
        model_id: Override model ID
        use_quantization: Use 4-bit quantization

    Returns:
        ReaderLMTool instance
    """
    global _reader_instance
    if _reader_instance is None:
        _reader_instance = ReaderLMTool(
            model_id=model_id,
            use_quantization=use_quantization,
        )
    return _reader_instance
