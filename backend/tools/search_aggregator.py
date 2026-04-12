"""
Search Aggregator - Unified Multi-Engine Search with Automatic Fallback

Provides a single search() interface that tries multiple search engines in
priority order, automatically falling back if one fails or is rate-limited.

Search Chain (priority order):
  1. SearXNG   — Self-hosted, unlimited, Google-quality metasearch
  2. Tavily    — AI-optimized results (~1000 req/month free)
  3. Serper    — Google SERP API (~2500 req one-time free)
  4. Jina      — Neural search with reader API
  5. DuckDuckGo — No API key, HTML scraping (fragile but free)

Usage:
    aggregator = SearchAggregator()
    results = aggregator.search("transformer architecture 2025")
"""

import logging
import os
from dotenv import load_dotenv
from typing import List, Optional, Any, Dict
from ..model_manager import get_model_manager, TaskType

# Load API keys from the centralized .env.keys file
# Trying relative path first
env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../zenith_browser/.env.keys')
if os.path.exists(env_path):
    load_dotenv(env_path)
else:
    # Fallback to default .env if specific file not found
    load_dotenv()

from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class UnifiedSearchResult:
    """Normalized search result from any engine."""
    title: str
    link: str
    snippet: str
    engine: str  # Which engine produced this result
    score: Optional[float] = None
    cluster: str = "General"  # Topic group


class SearchAggregator:
    """
    Unified search dispatcher with automatic failover.
    
    Tries engines in priority order. If engine N fails or returns
    no results, automatically tries engine N+1.
    
    All engines are lazy-loaded on first use to avoid importing
    unused dependencies.
    """
    
    def __init__(self):
        self._engines = {}  # Lazy-loaded engine instances
        self._model_manager_instance = None
        self._engine_order = [
            "searxng",
            "tavily",
            "serper",
            "google_cse",
            "linkup",
            "exa",
            "jina",
            "duckduckgo",
        ]
        self._current_task_type = None

    def _call_model(self, model_info: Any, prompt: str, system_prompt: Optional[str] = None, max_new_tokens: int = 512) -> str:
        """
        Unified helper to call either Ollama or Local HF models.
        """
        if not model_info:
            return ""

        # Case 1: Ollama Model
        if isinstance(model_info, dict) and model_info.get("type") == "ollama":
            return self._model_manager.call_ollama(
                model_id=model_info["model_id"],
                prompt=prompt,
                system_prompt=system_prompt
            )

        # Case 2: Local HF Model
        if isinstance(model_info, dict) and model_info.get("type") == "hf_local":
            try:
                import torch
                tokenizer = model_info["tokenizer"]
                model = model_info["model"]
                
                messages = []
                if system_prompt:
                    messages.append({"role": "system", "content": system_prompt})
                messages.append({"role": "user", "content": prompt})
                
                text = tokenizer.apply_chat_template(
                    messages,
                    tokenize=False,
                    add_generation_prompt=True
                )
                
                inputs = tokenizer(text, return_tensors="pt")
                if torch.cuda.is_available():
                    inputs = {k: v.to(model.device) for k, v in inputs.items()}
                
                with torch.no_grad():
                    outputs = model.generate(
                        **inputs,
                        max_new_tokens=max_new_tokens,
                        temperature=0.7,
                        do_sample=True,
                        pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id
                    )
                
                input_length = inputs["input_ids"].shape[1]
                generated_tokens = outputs[0][input_length:]
                return tokenizer.decode(generated_tokens, skip_special_tokens=True).strip()
            except Exception as e:
                logger.error(f"Local HF generation failed: {e}")
                return ""
        
        return ""
    
    @property
    def _model_manager(self):
        """Lazy-load the model manager."""
        if self._model_manager_instance is None:
            try:
                from ..model_manager import get_model_manager
                self._model_manager_instance = get_model_manager()
            except Exception as e:
                logger.warning(f"Failed to load ModelManager: {e}")
                return None
        return self._model_manager_instance

    def _get_engine(self, name: str):
        """Lazy-load a search engine by name."""
        if name not in self._engines:
            try:
                if name == "searxng":
                    from .searxng_search import SearXNGTool
                    self._engines[name] = SearXNGTool()
                elif name == "tavily":
                    from .tavily_search import TavilySearchTool
                    self._engines[name] = TavilySearchTool()
                elif name == "serper":
                    from .serper_search import SerperSearchTool
                    self._engines[name] = SerperSearchTool()
                elif name == "google_cse":
                    from .google_cse_search import GoogleCSESearchTool
                    self._engines[name] = GoogleCSESearchTool()
                elif name == "linkup":
                    from .linkup_search import LinkUpSearchTool
                    self._engines[name] = LinkUpSearchTool()
                elif name == "exa":
                    from .exa_search import ExaSearchTool
                    self._engines[name] = ExaSearchTool()
                elif name == "jina":
                    from .jina_search import JinaSearchTool
                    self._engines[name] = JinaSearchTool()
                elif name == "duckduckgo":
                    from .web_search import WebSearchTool
                    self._engines[name] = WebSearchTool()
            except ImportError as e:
                logger.warning(f"Could not load search engine '{name}': {e}")
                self._engines[name] = None
        return self._engines.get(name)
    
    def search(
        self,
        query: str,
        max_results: int = 10,
        preferred_engine: Optional[str] = None,
    ) -> List[UnifiedSearchResult]:
        """
        Search using the best available engine.
        
        Args:
            query: Search query string
            max_results: Maximum results to return
            preferred_engine: Force a specific engine (skip fallback chain)
            
        Returns:
            List of UnifiedSearchResult objects
        """
        engine_order = self._engine_order
        if preferred_engine:
            engine_order = [preferred_engine] + [e for e in self._engine_order if e != preferred_engine]
        
        for engine_name in engine_order:
            engine = self._get_engine(engine_name)
            if engine is None:
                continue
            
            # Check if engine is available (has API key, is reachable, etc.)
            if hasattr(engine, 'is_available') and not engine.is_available():
                logger.debug(f"Skipping {engine_name} — not available")
                continue
            
            try:
                raw_results = engine.search(query, max_results=max_results)
                
                if raw_results:
                    # Normalize results to UnifiedSearchResult
                    results = []
                    for r in raw_results:
                        results.append(UnifiedSearchResult(
                            title=r.title,
                            link=r.link,
                            snippet=r.snippet,
                            engine=engine_name,
                            score=getattr(r, 'score', None),
                        ))
                    
                    logger.info(f"SearchAggregator: '{engine_name}' returned {len(results)} results for '{query}'")
                    return results
                else:
                    logger.warning(f"SearchAggregator: '{engine_name}' returned 0 results, trying next engine...")
                    
            except Exception as e:
                logger.warning(f"SearchAggregator: '{engine_name}' failed ({type(e).__name__}: {e}), trying next...")
                continue
        
        logger.error(f"SearchAggregator: ALL engines failed for query: '{query}'")
        return []
    
    def search_multi(
        self,
        query: str,
        engines: List[str] = None,
        max_results_per_engine: int = 5,
    ) -> List[UnifiedSearchResult]:
        """
        Search across multiple engines simultaneously and merge results.
        
        Useful when you want broader coverage rather than just the first
        engine that works.
        
        Args:
            query: Search query
            engines: List of engine names to query (default: all available)
            max_results_per_engine: Max results from each engine
            
        Returns:
            Merged and deduplicated list of results
        """
        engines = engines or self._engine_order
        all_results = []
        seen_links = set()
        
        for engine_name in engines:
            engine = self._get_engine(engine_name)
            if engine is None:
                continue
            
            if hasattr(engine, 'is_available') and not engine.is_available():
                continue
            
            try:
                raw_results = engine.search(query, max_results=max_results_per_engine)
                for r in raw_results:
                    if r.link not in seen_links:
                        seen_links.add(r.link)
                        all_results.append(UnifiedSearchResult(
                            title=r.title,
                            link=r.link,
                            snippet=r.snippet,
                            engine=engine_name,
                            score=getattr(r, 'score', None),
                        ))
            except Exception as e:
                logger.warning(f"SearchAggregator multi-search: '{engine_name}' failed: {e}")
                continue
        
        logger.info(f"SearchAggregator multi-search: {len(all_results)} total unique results from {len(engines)} engines")
        return all_results
    
    def _deduplicate_and_rank(self, results: List[UnifiedSearchResult], query: str) -> List[UnifiedSearchResult]:
        """
        Sentient Ranking:
        1. Deduplicates by normalized URL.
        2. Boosts authoritative domains (arxiv, github, edu).
        3. Penalizes SEO farms (trivial heuristic).
        """
        seen_urls = set()
        unique_results = []
        
        # Domain Authority Boosts
        high_value_domains = ["arxiv.org", "github.com", "nih.gov", "wikipedia.org", "stackoverflow.com", "semanticscholar.org"]
        
        for r in results:
            # Normalize URL
            clean_link = r.link.split('?')[0].rstrip('/')
            
            if clean_link in seen_urls:
                continue
                
            seen_urls.add(clean_link)
            
            # Simple Scoring
            score = 1.0
            if any(d in r.link for d in high_value_domains):
                score *= 1.5
            
            # Penalize very short snippets
            if len(r.snippet) < 50:
                score *= 0.8
                
            r.score = score
            unique_results.append(r)
            
        # Sort by score descending
        unique_results.sort(key=lambda x: x.score, reverse=True)
        return unique_results

    def _detect_intent(self, query: str) -> str:
        """
        Categorize the search intent to select optimal engine routing.
        """
        query_lower = query.lower()
        if any(w in query_lower for w in ["paper", "arxiv", "study", "research", "citation", "conference", "journal"]):
            return "academic"
        if any(w in query_lower for w in ["how to", "code", "implementation", "library", "github", "tutorial", "error"]):
            return "technical"
        if any(w in query_lower for w in ["news", "latest", "event", "happened", "stock", "price"]):
            return "news"
        return "general"

    def _reason(self, query: str, state: str = "initial", context_data: str = "") -> str:
        """
        Sentient reasoning step to expand or refine the search query.
        Uses a local reasoning model (DeepSeek-R1 or AgentCPM) via ModelManager.
        
        Args:
            query: The original or current query.
            state: The state of the search cycle (e.g., "initial", "low_signal_retry").
            context_data: Optional data from previous attempts to avoid duplication or extract entities.
        """
        prompt = f"""You are a search query optimizer for a Sentient Research Agent.
Current Query: {query}
Cycle State: {state}
Discovery Context (Previous Findings/Failures): {context_data}

Task: Generate a single, optimized search query that maximizes information signal.
- If the state is 'low_signal_retry', focus on missing entities or specific technical keywords identified in Discovery Context.
- If the context is research, use academic terminology and likely database identifiers (e.g., 'DOI', 'arXiv:').
- If the context is code, include likely function names, library keywords, or specific error strings.

Response Format: Just the refined query string.
"""
        try:
            model_info = self._model_manager.load_model_for_task(TaskType.REASONING)
            refined = self._call_model(model_info, prompt)
            if not refined.strip() or "Error" in refined:
                return query
            return refined.strip().strip('"').strip("'")
            
            return query
        except Exception as e:
            logger.warning(f"Sentient reasoning failed (resuming with raw query): {e}")
            return query

    def _verify_results(self, query: str, results: List[UnifiedSearchResult], cross_check: bool = False) -> Dict[str, Any]:
        """
        Sentient verification and cross-engine analysis.
        Checks for relevance and contradictions between different engines.
        """
        if not results:
            return {"satisfactory": False, "reason": "No results found", "entities": []}
            
        # Group result summaries for LLM evaluation
        summaries = []
        for r in results[:5]:
            summaries.append(f"[{r.engine.upper()}] {r.title}: {r.snippet[:200]}")
        
        context = "\n".join(summaries)
        
        prompt = f"""Evaluate these search results for the query: '{query}'
        
Results:
{context}

Tasks:
1. Relevance: Are these results high-signal and relevant? (YES/NO)
2. Contradiction: Do different engines provide conflicting information? (YES/NO)
3. Entities: Extract 3-5 key technical entities or missing keywords to explore next.

Format your response as valid JSON:
{{
  "relevant": boolean,
  "contradiction": boolean,
  "found_entities": ["str", "str"],
  "synthesis_reasoning": "short explanation"
}}
"""
        try:
            model_info = self._model_manager.load_model_for_task(TaskType.REASONING)
            response = self._call_model(model_info, prompt)
            
            if not response or "Error" in response:
                return {"satisfactory": True, "entities": []} # Optimistic fallback
                
            # Simple JSON extraction (we could use a more robust helper)
            import json
            try:
                # Find first { and last }
                start = response.find('{')
                end = response.rfind('}') + 1
                data = json.loads(response[start:end])
                
                return {
                    "satisfactory": data.get("relevant", True) and not data.get("contradiction", False),
                    "contradiction": data.get("contradiction", False),
                    "reason": data.get("synthesis_reasoning", ""),
                    "entities": data.get("found_entities", [])
                }
            except Exception:
                return {"satisfactory": "YES" in response.upper(), "entities": []}
                    
            return {"satisfactory": True, "entities": []} 
        except Exception:
            return {"satisfactory": True, "entities": []}

    async def smart_search(self, query: str, context: str = "general") -> List[UnifiedSearchResult]:
        """
        Sentient Search Interface:
        1. Reflective Reasoning: Expands query to fill information gaps.
        2. Adaptive Multi-Routing: Simultaneously queries scholarly and general engines.
        3. Self-Correction Cycle: Verifies results, checks for contradictions, and retries with Discovery Context.
        """
        logger.info(f"🚀 Sentient Search initiated for: '{query}'")
        
        # 1. Intent Detection & Routing
        intent = self._detect_intent(query)
        logger.info(f"🎯 Detected Intent: {intent.upper()}")
        
        # Select Engine Strategy (Adaptive Routing)
        if intent == "academic":
            primary_engines = ["searxng", "exa", "google_cse"]
            secondary_engines = ["serper", "jina"]
        elif intent == "technical":
            primary_engines = ["tavily", "searxng", "serper"]
            secondary_engines = ["exa", "linkup"]
        else:
            primary_engines = ["searxng", "tavily", "serper"]
            secondary_engines = ["duckduckgo", "jina"]
            
        # 2. First Pass: Reflective Expansion
        refined_query = self._reason(query, state="initial")
        logger.info(f"🧠 Refined Query: '{refined_query}'")
        
        # 3. Multi-Engine Fetch
        results = self.search_multi(refined_query, engines=primary_engines, max_results_per_engine=5)
        
        # 4. Sentient Verification & Cross-Checking
        verification = self._verify_results(refined_query, results)
        is_satisfactory = verification.get("satisfactory", True)
        has_contradiction = verification.get("contradiction", False)
        discovered_entities = verification.get("entities", [])
        
        # 5. Self-Correction Cycle (Cross-Verification & Discovery Context)
        if not is_satisfactory or has_contradiction or len(results) < 3:
            state = "contradiction_retry" if has_contradiction else "low_signal_retry"
            logger.warning(f"⚠️ {state.replace('_', ' ').capitalize()} detected. Triggering Self-Correction...")
            
            # Build Discovery Context from found entities and reasoning
            discovery_context = f"Found entities: {', '.join(discovered_entities)}. Reasoning: {verification.get('reason', '')}"
            
            # Corrective Rewrite
            remedial_query = self._reason(query, state=state, context_data=discovery_context)
            logger.info(f"🔄 Corrective Query: '{remedial_query}'")
            
            # Tie-breaker / Broadening search
            retry_engines = secondary_engines + (["searxng"] if "searxng" not in secondary_engines else [])
            alt_results = self.search_multi(remedial_query, engines=retry_engines, max_results_per_engine=8)
            results.extend(alt_results)
            
        # 6. Deduplicate & Sentient Ranking
        final_results = self._deduplicate_and_rank(results, refined_query)
        
        # 7. Information Clustering
        self._cluster_results(final_results)
        
        logger.info(f"✅ Sentient Search complete. {len(final_results)} unique signals discovered.")
        return final_results

    def _cluster_results(self, results: List[UnifiedSearchResult]):
        """
        Group results by basic keyword heuristics to create 'Information Clusters'.
        """
        for r in results:
            text = (r.title + " " + r.snippet).lower()
            if any(w in text for w in ["benchmark", "performance", "speed", "latency"]):
                r.cluster = "Benchmarks"
            elif any(w in text for w in ["architecture", "impl", "code", "layer", "structure"]):
                r.cluster = "Technical/Architecture"
            elif any(w in text for w in ["paper", "arxiv", "study", "research", "methodology"]):
                r.cluster = "Academic/Research"
            elif any(w in text for w in ["review", "opinion", "critique", "controversy"]):
                r.cluster = "Community/Review"
            else:
                r.cluster = "General Information"
    
    def get_available_engines(self) -> List[str]:
        """Return list of currently available search engines."""
        available = []
        for name in self._engine_order:
            engine = self._get_engine(name)
            if engine is None:
                continue
            if hasattr(engine, 'is_available'):
                if engine.is_available():
                    available.append(name)
            else:
                available.append(name)  # Assume available if no check
        return available


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    agg = SearchAggregator()
    
    print("Available engines:", agg.get_available_engines())
    print()
    
    results = agg.search("latest developments in solid state batteries")
    for r in results:
        print(f"[{r.engine}] {r.title}")
        print(f"  {r.link}")
        print(f"  {r.snippet[:100]}...")
        print()
