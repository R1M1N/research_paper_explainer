"""
Schematron Tool — Universal HTML → Structured JSON Extraction

Uses inference-net/Schematron-3B or Schematron-8B to convert raw HTML
into strictly-typed JSON that conforms to a user-defined schema.

This is NOT just for papers — it is a general-purpose "Web-to-JSON" engine
that can extract structured data from any HTML page: articles, product pages,
search results, documentation, blog posts, etc.

Key Features:
  - Schema-first extraction: Define what you want, model extracts it
  - Supports both 3B (fast, ~3GB VRAM) and 8B (quality, ~7GB VRAM)
  - Protected JSON extraction layer (handles LLM output quirks)
  - Pre-built schemas for common use cases (papers, articles, products)
  - HTML pre-cleaning optimized for Schematron's training data (lxml)

Models:
  - inference-net/Schematron-3B (3B params, Llama-3.2-3B base)
  - inference-net/Schematron-8B (8B params, Llama-3.1-8B base)

Reference: https://huggingface.co/inference-net/Schematron-3B
"""

import gc
import json
import logging
import re
import time
from typing import Optional, Dict, Any, List, Union

import torch

from .html_cleaner import lxml_clean, regex_clean, truncate_html, extract_body_content

logger = logging.getLogger(__name__)


# ─── Pre-Built JSON Schemas ──────────────────────────────────────────────

SCHEMA_RESEARCH_PAPER = json.dumps({
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "The title of the research paper"},
        "authors": {
            "type": "array",
            "items": {"type": "string"},
            "description": "List of author full names"
        },
        "abstract": {"type": "string", "description": "The paper's abstract or summary"},
        "year": {"type": "integer", "description": "Publication year"},
        "doi": {"type": "string", "description": "Digital Object Identifier if present"},
        "keywords": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Keywords or topics"
        },
        "venue": {"type": "string", "description": "Conference or journal name"},
        "pdf_url": {"type": "string", "description": "Direct URL to PDF if available"},
        "code_url": {"type": "string", "description": "URL to source code repository if available"},
    },
    "required": ["title", "authors", "abstract"],
}, indent=2)

SCHEMA_ARTICLE = json.dumps({
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "Article headline"},
        "author": {"type": "string", "description": "Article author"},
        "date": {"type": "string", "description": "Publication date"},
        "content": {"type": "string", "description": "Main article text content, summarized"},
        "category": {"type": "string", "description": "Article category or section"},
        "tags": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Tags or topics"
        },
    },
    "required": ["title", "content"],
}, indent=2)

SCHEMA_SEARCH_RESULTS = json.dumps({
    "type": "object",
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "url": {"type": "string"},
                    "snippet": {"type": "string"},
                },
            },
            "description": "List of search result entries"
        },
        "total_results": {"type": "integer", "description": "Total number of results shown"},
    },
    "required": ["results"],
}, indent=2)

SCHEMA_PRODUCT = json.dumps({
    "type": "object",
    "properties": {
        "name": {"type": "string", "description": "Product name"},
        "price": {"type": "string", "description": "Product price with currency"},
        "description": {"type": "string", "description": "Product description"},
        "rating": {"type": "number", "description": "Rating score"},
        "reviews_count": {"type": "integer", "description": "Number of reviews"},
        "features": {
            "type": "array",
            "items": {"type": "string"},
            "description": "List of product features"
        },
    },
    "required": ["name"],
}, indent=2)

# Schema registry for easy lookup
SCHEMAS = {
    "paper": SCHEMA_RESEARCH_PAPER,
    "research_paper": SCHEMA_RESEARCH_PAPER,
    "article": SCHEMA_ARTICLE,
    "blog": SCHEMA_ARTICLE,
    "search_results": SCHEMA_SEARCH_RESULTS,
    "product": SCHEMA_PRODUCT,
}


class SchematronTool:
    """
    Universal HTML → JSON extractor using Schematron.

    Supports:
      - Pre-built schemas: 'paper', 'article', 'search_results', 'product'
      - Custom JSON schemas conforming to JSON Schema standard
      - Automatic model selection (3B fast / 8B quality)
      - Protected JSON extraction with multi-strategy parsing
      - Pydantic-compatible output

    Usage:
        extractor = SchematronTool(quality="fast")  # 3B

        # Using a pre-built schema
        result = extractor.extract(html, schema="paper")

        # Using a custom schema
        custom_schema = '{"type": "object", "properties": {...}}'
        result = extractor.extract(html, schema=custom_schema)

        # Cleanup
        extractor.unload()
    """

    MODELS = {
        "fast": "inference-net/Schematron-3B",
        "quality": "inference-net/Schematron-8B",
        "3b": "inference-net/Schematron-3B",
        "8b": "inference-net/Schematron-8B",
    }

    # Optimal truncation limits (Schematron prefers shorter context)
    MAX_HTML_TOKENS = {
        "fast": 6000,    # 3B: keep it tight for speed and quality
        "quality": 12000, # 8B: can handle larger HTML
    }

    DEFAULT_MAX_NEW_TOKENS = 1024
    DEFAULT_TEMPERATURE = 0.0  # Deterministic — official recommendation

    def __init__(
        self,
        quality: str = "fast",
        model_id: str = None,
        use_quantization: bool = True,
        max_new_tokens: int = None,
    ):
        """
        Initialize Schematron tool.

        Args:
            quality: 'fast' (3B) or 'quality' (8B)
            model_id: Override model ID (ignores quality setting)
            use_quantization: Use 4-bit quantization (recommended for 8B)
            max_new_tokens: Maximum output tokens
        """
        self.quality = quality
        self.model_id = model_id or self.MODELS.get(quality, self.MODELS["fast"])
        self.use_quantization = use_quantization
        self.max_new_tokens = max_new_tokens or self.DEFAULT_MAX_NEW_TOKENS
        self.max_html_tokens = self.MAX_HTML_TOKENS.get(quality, 6000)

        # Lazy-loaded
        self._model = None
        self._tokenizer = None
        self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def _load_model(self):
        """Load Schematron model with 4-bit quantization."""
        if self._loaded:
            return

        logger.info(f"Loading Schematron model: {self.model_id} (quality={self.quality})")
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
                "device_map": "auto",
            }

            if self.use_quantization:
                from transformers import BitsAndBytesConfig
                load_kwargs["quantization_config"] = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_use_double_quant=True,
                )

            self._model = AutoModelForCausalLM.from_pretrained(
                self.model_id, **load_kwargs
            )

            self._loaded = True
            load_time = time.time() - start_time
            vram_gb = torch.cuda.max_memory_allocated() / 1e9 if torch.cuda.is_available() else 0

            logger.info(
                f"✅ Schematron ({self.quality}) loaded in {load_time:.1f}s "
                f"(VRAM: {vram_gb:.2f}GB)"
            )

        except Exception as e:
            logger.error(f"❌ Failed to load Schematron: {e}")
            raise

    def _construct_messages(self, schema: str, html: str) -> list:
        """
        Construct the message array for Schematron.
        Uses the EXACT official prompt format from HuggingFace.

        Args:
            schema: JSON Schema string
            html: Pre-cleaned HTML string

        Returns:
            List of message dicts (system + user)
        """
        user_prompt = (
            "You are going to be given a JSON schema following the standardized "
            "JSON Schema format. You are going to be given a HTML page and you are "
            "going to apply the schema to the HTML page however you see it as "
            "applicable and return the results in a JSON object. The schema is "
            "as follows:\n\n"
            f"{schema}\n\n"
            "Here is the HTML page:\n\n"
            f"{html}\n\n"
            "MAKE SURE ITS VALID JSON."
        )

        return [
            {"role": "system", "content": "You are a helpful assistant"},
            {"role": "user", "content": user_prompt},
        ]

    def _generate(self, messages: list) -> str:
        """
        Run inference using the chat template.

        Args:
            messages: List of message dicts

        Returns:
            Generated text (decoded, prompt removed)
        """
        prompt = self._tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )

        inputs = self._tokenizer.encode(prompt, return_tensors="pt")
        if hasattr(self._model, "device"):
            inputs = inputs.to(self._model.device)

        with torch.no_grad():
            outputs = self._model.generate(
                inputs,
                max_new_tokens=self.max_new_tokens,
                temperature=self.DEFAULT_TEMPERATURE,
                do_sample=False,
                # No repetition_penalty for Schematron (JSON needs exact repeats)
            )

        generated = self._tokenizer.decode(
            outputs[0][inputs.shape[1]:],
            skip_special_tokens=True,
        )

        return generated.strip()

    def extract(
        self,
        html: str,
        schema: Union[str, dict] = "paper",
        clean: bool = True,
        extract_body: bool = True,
        validate: bool = True,
    ) -> Dict[str, Any]:
        """
        Extract structured JSON from HTML using Schematron.

        Args:
            html: Raw HTML string
            schema: Either a schema name ('paper', 'article', 'product',
                    'search_results') or a JSON Schema string/dict.
            clean: Pre-clean the HTML (lxml for Schematron training match)
            extract_body: Extract only <body> content first
            validate: Validate extracted JSON against schema

        Returns:
            Dict with keys:
              - 'data': Parsed JSON object (or None if parsing failed)
              - 'raw': Raw string output from model
              - 'valid_json': Boolean indicating if JSON was parseable
              - 'schema_used': The schema that was applied
              - 'model': Model ID used
              - 'quality': Quality level ('fast' or 'quality')
              - 'processing_time': Time in seconds
        """
        self._load_model()
        start_time = time.time()

        # Resolve schema
        if isinstance(schema, dict):
            schema_str = json.dumps(schema, indent=2)
        elif schema in SCHEMAS:
            schema_str = SCHEMAS[schema]
        else:
            # Assume it's a raw JSON schema string
            schema_str = schema

        # Pre-process HTML
        if extract_body:
            html = extract_body_content(html)
        if clean:
            # lxml is recommended for Schematron (matches training data)
            html = lxml_clean(html)

        input_chars = len(html)

        # Truncate for context safety
        html = truncate_html(html, max_tokens=self.max_html_tokens)

        # Construct messages and generate
        messages = self._construct_messages(schema_str, html)
        raw_output = self._generate(messages)

        # Protected JSON extraction
        parsed_data, is_valid = _safe_extract_json(raw_output)

        processing_time = time.time() - start_time

        status_icon = "✅" if is_valid else "⚠️"
        logger.info(
            f"{status_icon} Schematron ({self.quality}): "
            f"{input_chars} chars HTML → {'valid' if is_valid else 'invalid'} JSON "
            f"in {processing_time:.2f}s"
        )

        return {
            "data": parsed_data,
            "raw": raw_output,
            "valid_json": is_valid,
            "schema_used": schema if isinstance(schema, str) else "custom",
            "model": self.model_id,
            "quality": self.quality,
            "processing_time": processing_time,
        }

    def batch_extract(
        self,
        pages: List[Dict[str, str]],
        schema: Union[str, dict] = "paper",
    ) -> List[Dict[str, Any]]:
        """
        Extract structured JSON from multiple HTML pages.

        Args:
            pages: List of dicts with 'html' (and optionally 'url') keys
            schema: Schema to apply to all pages

        Returns:
            List of extraction results
        """
        results = []
        for i, page in enumerate(pages):
            html = page.get("html", "")
            url = page.get("url", f"page_{i}")

            try:
                result = self.extract(html, schema=schema)
                result["url"] = url
                results.append(result)
            except Exception as e:
                logger.error(f"Extraction failed for {url}: {e}")
                results.append({
                    "data": None,
                    "raw": "",
                    "valid_json": False,
                    "url": url,
                    "error": str(e),
                })

        valid_count = sum(1 for r in results if r.get("valid_json"))
        logger.info(
            f"Batch extraction: {valid_count}/{len(results)} valid JSON "
            f"from {len(pages)} pages"
        )
        return results

    def unload(self):
        """Unload model from VRAM and clean up memory."""
        if self._loaded:
            logger.info(f"Unloading Schematron ({self.quality})...")
            del self._model
            del self._tokenizer
            self._model = None
            self._tokenizer = None
            self._loaded = False
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            logger.info("Schematron unloaded, VRAM freed.")

    def __del__(self):
        try:
            self.unload()
        except Exception:
            pass


# ─── Protected JSON Extraction ───────────────────────────────────────────

def _safe_extract_json(text: str):
    """
    Safely extract JSON from Schematron's raw output.

    Handles common LLM quirks:
      - Extra text before/after JSON
      - Markdown code fences (```json ... ```)
      - Trailing garbage (repeated braces like `} } } }`)
      - Explanatory notes appended after the JSON

    Strategy (ordered by reliability):
      1. Direct parse
      2. Extract from ```json``` code fence
      3. Greedy match: first { to last }
      4. Array match: first [ to last ]
      5. Progressive truncation of trailing braces

    Args:
        text: Raw model output string

    Returns:
        Tuple of (parsed_object_or_none, is_valid_bool)
    """
    if not text:
        return None, False

    # Strategy 1: Direct parse
    try:
        return json.loads(text), True
    except json.JSONDecodeError:
        pass

    # Strategy 2: Extract from markdown code fence
    fence_match = re.search(r"```(?:json)?\s*\n?(.*?)```", text, re.DOTALL)
    if fence_match:
        try:
            return json.loads(fence_match.group(1).strip()), True
        except json.JSONDecodeError:
            pass

    # Strategy 3: Greedy brace match (first { to last })
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        candidate = text[first_brace:last_brace + 1]
        try:
            return json.loads(candidate), True
        except json.JSONDecodeError:
            # Strategy 5: Progressive truncation of trailing repeated braces
            # Handles the "} } } } } }" pattern from Llama-3.1 models
            while candidate.endswith("  }") or candidate.endswith(" }"):
                # Remove the last redundant closing brace
                last = candidate.rfind("}")
                second_last = candidate.rfind("}", 0, last)
                if second_last == -1:
                    break
                candidate = candidate[:last].rstrip()
                try:
                    return json.loads(candidate), True
                except json.JSONDecodeError:
                    continue

    # Strategy 4: Array match (first [ to last ])
    first_bracket = text.find("[")
    last_bracket = text.rfind("]")
    if first_bracket != -1 and last_bracket != -1 and last_bracket > first_bracket:
        candidate = text[first_bracket:last_bracket + 1]
        try:
            return json.loads(candidate), True
        except json.JSONDecodeError:
            pass

    logger.warning(
        f"Failed to extract valid JSON from Schematron output "
        f"({len(text)} chars). First 200: {text[:200]}"
    )
    return None, False


# ─── Singleton Access ─────────────────────────────────────────────────────

_schematron_instances: Dict[str, SchematronTool] = {}


def get_schematron_tool(
    quality: str = "fast",
    use_quantization: bool = True,
) -> SchematronTool:
    """
    Get a singleton Schematron tool instance by quality level.

    Args:
        quality: 'fast' (3B) or 'quality' (8B)
        use_quantization: Use 4-bit quantization

    Returns:
        SchematronTool instance
    """
    global _schematron_instances
    if quality not in _schematron_instances:
        _schematron_instances[quality] = SchematronTool(
            quality=quality,
            use_quantization=use_quantization,
        )
    return _schematron_instances[quality]
