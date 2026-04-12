"""
🧬 Action Bridge — The Nervous System
======================================

Central adapter that connects ALL backend tools and browser capabilities
to the Cortex Brain's ActionRegistry.

DESIGN PRINCIPLES:
    1. LAZY INITIALIZATION — No tool is imported until it's needed.
       If a dependency is missing, that specific action gracefully degrades.
    2. UNIFORM CONTRACT — Every action conforms to:
           async def action(name: str, params: Dict[str, Any]) -> ExecutionResult
       This is the ActionCallback type from core_types.py.
    3. TOTAL EXCEPTION ISOLATION — Every wrapper catches ALL exceptions
       and converts them to ExecutionResult(success=False, error=...).
       The brain never sees raw exceptions from tools.
    4. BIDIRECTIONAL — Tools can be called by the brain (forward),
       and results flow back as structured ExecutionResult objects.

REGISTERED ACTIONS:
    Backend Tools:
        - search_web         → SearchAggregator (sync search + async smart_search)
        - scrape_page        → AdaptiveScraper (async, multi-strategy)
        - fetch_pdf          → PaperFetcher (sync, arXiv + URL)
        - process_pdf        → PDFProcessor (sync, text + metadata extraction)
        - vlm_parse          → VLMProcessor (async, high-fidelity VLM parsing)

    Browser Capabilities:
        - browser_navigate   → BrowserController.goto (async)
        - browser_click      → BrowserController.click_element (async)
        - browser_type       → BrowserController.type_into_element (async)
        - browser_extract    → BrowserController.get_text_content / get_page_info (async)

    Meta-Agents:
        - scout_research     → ScoutAgent.research (async, BxD recursive)

    Phase 4: Deep Understanding:
        - assess_paper_quality   → QualityGate (pre-processing filter, paper triage)
        - batch_quality_triage   → QualityGate (batch triage into quality tiers)
        - classify_domains       → DomainClassifier (ZenithOS organ classification)
        - judicial_synthesis     → JudicialSynthesisEngine (cross-paper champion insight)
        - research_leaderboard   → Methodology ranking by evidence strength
        - store_research_conclusion → Store synthesis results in ThoughtMemory
        - graph_audit            → CitationGraph structural gap detection
        - gap_fill_search        → SearchAggregator gap-filling search
        - audit_loop             → Autonomous audit→gap→search→re-audit cycle

    Phase 5 & 6: Persistence, Reporting & Intelligence:
        - store_evidence             → EvidenceVault (store any artifact)
        - retrieve_evidence          → EvidenceVault (retrieve by ID/category/tags)
        - vault_status               → EvidenceVault (statistics & health)
        - generate_research_report   → UnifiedReportGenerator (full-provenance report)
        - generate_mission_report    → UnifiedReportGenerator (mission execution summary)
        - harvest_huggingface        → HFHarvester (build the local intelligence cache)

Usage:
    from backend.action_bridge import ActionBridge

    bridge = ActionBridge()
    bridge.register_all(mission_controller)
    # Now the brain can call any tool by name string:
    # await mission_controller._execute_action("search_web", {"query": "transformers"})
"""

from __future__ import annotations

import asyncio
import logging
import time
import traceback
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TYPE_CHECKING

# Import the contract types from cortex brain
import sys
import os

# Ensure the project root is in the path for cross-package imports
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from zenith_cortex.knowledge_grid.agentic_brain.core_types import (
    ExecutionResult,
    ActionCallback,
)

if TYPE_CHECKING:
    from zenith_cortex.knowledge_grid.agentic_brain.mission_controller import (
        MissionController,
    )

logger = logging.getLogger(__name__)


# =============================================================================
# LAZY TOOL SINGLETONS
# =============================================================================

class _LazyTools:
    """
    Holds lazy references to tool instances.
    Each tool is created on first access.
    If a dependency is missing, the getter returns None
    and the corresponding action wrapper will return a graceful error.
    """

    def __init__(self):
        self._search_aggregator = None
        self._adaptive_scraper = None
        self._paper_fetcher = None
        self._pdf_processor = None
        self._vlm_processor = None
        self._browser_controller = None
        self._scout_agent = None
        self._paper_harvester = None

        # Track initialization attempts to avoid repeated failures
        self._init_attempted: Dict[str, bool] = {}

    # --- Backend Tools ---

    @property
    def search_aggregator(self):
        if self._search_aggregator is None and not self._init_attempted.get("search"):
            self._init_attempted["search"] = True
            try:
                from backend.tools.search_aggregator import SearchAggregator
                self._search_aggregator = SearchAggregator()
                logger.info("✅ SearchAggregator initialized for ActionBridge")
            except Exception as e:
                logger.warning(f"⚠️ SearchAggregator unavailable: {e}")
        return self._search_aggregator

    @property
    def adaptive_scraper(self):
        if self._adaptive_scraper is None and not self._init_attempted.get("scraper"):
            self._init_attempted["scraper"] = True
            try:
                from backend.tools.adaptive_scraper import AdaptiveScraper
                self._adaptive_scraper = AdaptiveScraper()
                logger.info("✅ AdaptiveScraper initialized for ActionBridge")
            except Exception as e:
                logger.warning(f"⚠️ AdaptiveScraper unavailable: {e}")
        return self._adaptive_scraper

    @property
    def paper_fetcher(self):
        if self._paper_fetcher is None and not self._init_attempted.get("fetcher"):
            self._init_attempted["fetcher"] = True
            try:
                from backend.tools.paper_fetcher import PaperFetcher
                download_dir = str(_PROJECT_ROOT / "data" / "papers")
                self._paper_fetcher = PaperFetcher(download_dir=download_dir)
                logger.info("✅ PaperFetcher initialized for ActionBridge")
            except Exception as e:
                logger.warning(f"⚠️ PaperFetcher unavailable: {e}")
        return self._paper_fetcher

    @property
    def pdf_processor(self):
        if self._pdf_processor is None and not self._init_attempted.get("pdf"):
            self._init_attempted["pdf"] = True
            try:
                from backend.document_processors import PDFProcessor
                self._pdf_processor = PDFProcessor()
                logger.info("✅ PDFProcessor initialized for ActionBridge")
            except Exception as e:
                logger.warning(f"⚠️ PDFProcessor unavailable: {e}")
        return self._pdf_processor

    @property
    def vlm_processor(self):
        if self._vlm_processor is None and not self._init_attempted.get("vlm"):
            self._init_attempted["vlm"] = True
            try:
                from backend.document_processors import VLMProcessor
                self._vlm_processor = VLMProcessor()
                logger.info("✅ VLMProcessor initialized for ActionBridge")
            except Exception as e:
                logger.warning(f"⚠️ VLMProcessor unavailable: {e}")
        return self._vlm_processor

    # --- Browser Capabilities ---

    @property
    def browser_controller(self):
        if self._browser_controller is None and not self._init_attempted.get("browser"):
            self._init_attempted["browser"] = True
            try:
                from zenith_browser.browser import BrowserController
                self._browser_controller = BrowserController()
                logger.info("✅ BrowserController initialized for ActionBridge")
            except Exception as e:
                logger.warning(f"⚠️ BrowserController unavailable: {e}")
        return self._browser_controller

    async def ensure_browser_started(self) -> bool:
        """Ensure the browser is started. Returns True if ready."""
        bc = self.browser_controller
        if bc is None:
            return False
        if bc._page is None:
            try:
                await bc.start()
                logger.info("✅ Browser started for ActionBridge")
                return True
            except Exception as e:
                logger.error(f"❌ Browser start failed: {e}")
                return False
        return True

    # --- Paper Harvester (Cortex — the ONE harvester) ---

    @property
    def paper_harvester(self):
        if self._paper_harvester is None and not self._init_attempted.get("harvester"):
            self._init_attempted["harvester"] = True
            try:
                from zenith_cortex.knowledge_grid.paper_harvester.orchestrator import PaperHarvester
                self._paper_harvester = PaperHarvester()
                logger.info("✅ PaperHarvester (cortex) initialized for ActionBridge")
            except Exception as e:
                logger.warning(f"⚠️ PaperHarvester unavailable: {e}")
        return self._paper_harvester

    # --- Meta-Agents ---
    # Scout Agent requires a model and StateMemory, so it's heavier.
    # We defer its full initialization to when it's first called.

    def get_scout_agent(self, model=None, memory=None):
        """
        Get or create ScoutAgent. Requires a model adapter and StateMemory.
        If not provided, creates with defaults.
        """
        if self._scout_agent is None and not self._init_attempted.get("scout"):
            self._init_attempted["scout"] = True
            try:
                from zenith_browser.agents.scout import ScoutAgent, ResearchConfig
                from zenith_browser.state_memory import StateMemory

                # Use provided or create defaults
                _memory = memory or StateMemory()

                if model is None:
                    # Create a minimal model adapter that uses Ollama
                    from zenith_browser.models.ollama_adapter import OllamaAdapter
                    model = OllamaAdapter(model_name="qwen2.5:latest")

                self._scout_agent = ScoutAgent(
                    model=model,
                    memory=_memory,
                    config=ResearchConfig(breadth=3, depth=2),
                )
                logger.info("✅ ScoutAgent initialized for ActionBridge")
            except Exception as e:
                logger.warning(f"⚠️ ScoutAgent unavailable: {e}")
        return self._scout_agent


# =============================================================================
# ACTION WRAPPERS
# =============================================================================

def _make_result(
    action_name: str,
    success: bool,
    result: Any = None,
    error: Optional[str] = None,
    confidence: float = 0.0,
    quality_score: float = 0.0,
    execution_time: float = 0.0,
) -> ExecutionResult:
    """Helper to construct an ExecutionResult with consistent defaults."""
    return ExecutionResult(
        node_id="",  # Set by MissionExecutor after execution
        action_name=action_name,
        success=success,
        result=result,
        error=error,
        confidence=confidence,
        quality_score=quality_score,
        execution_time_seconds=execution_time,
        reward=1.0 if success else 0.0,
    )


def _tool_unavailable(action_name: str, tool_name: str) -> ExecutionResult:
    """Standard result for when a tool dependency is not available."""
    return _make_result(
        action_name=action_name,
        success=False,
        error=f"Tool '{tool_name}' is not available. Check dependencies.",
    )


# =============================================================================
# THE BRIDGE
# =============================================================================

class ActionBridge:
    """
    Central adapter between backend tools and the Cortex Brain's ActionRegistry.

    Usage:
        bridge = ActionBridge()
        bridge.register_all(controller)  # Registers all actions

        # Or register selectively:
        bridge.register_backend_tools(controller)
        bridge.register_browser_actions(controller)
        bridge.register_meta_agents(controller)
    """

    def __init__(self):
        self._tools = _LazyTools()
        self._registered = False
        logger.info("🧬 ActionBridge created — ready to wire nervous system")

    @property
    def tools(self) -> _LazyTools:
        """Access to lazy tool instances for external use."""
        return self._tools

    # =========================================================================
    # MASTER REGISTRATION
    # =========================================================================

    def register_all(self, controller: "MissionController") -> List[str]:
        """
        Register ALL actions into the MissionController's ActionRegistry.

        Returns:
            List of registered action names
        """
        registered = []
        registered.extend(self.register_backend_tools(controller))
        registered.extend(self.register_browser_actions(controller))
        registered.extend(self.register_meta_agents(controller))
        registered.extend(self.register_harvester_actions(controller))

        # Batch 2.3: Search Fusion
        try:
            from backend.tools.search_fusion import register_search_fusion_actions
            registered.extend(register_search_fusion_actions(self, controller))
        except Exception as e:
            logger.warning(f"⚠️ Search fusion registration skipped: {e}")

        # Batch 3.1: Browser-as-a-Tool
        try:
            from backend.tools.zenith_browser_tool import register_browser_tool_actions
            registered.extend(register_browser_tool_actions(self, controller))
        except Exception as e:
            logger.warning(f"⚠️ Browser tool registration skipped: {e}")

        # Batch 3.2: Self-Healing
        try:
            from backend.tools.self_healing_bridge import register_self_healing_actions
            registered.extend(register_self_healing_actions(self, controller))
        except Exception as e:
            logger.warning(f"⚠️ Self-healing registration skipped: {e}")

        # Batch 4.1: Quality Gate (Pre-Processing Filter)
        try:
            from backend.tools.quality_gate import register_quality_gate_actions
            registered.extend(register_quality_gate_actions(self, controller))
        except Exception as e:
            logger.warning(f"⚠️ Quality gate registration skipped: {e}")

        # Batch 4.2: Judicial Synthesis (Cross-Paper Brain)
        try:
            from backend.tools.judicial_synthesis import register_judicial_synthesis_actions
            registered.extend(register_judicial_synthesis_actions(self, controller))
        except Exception as e:
            logger.warning(f"⚠️ Judicial synthesis registration skipped: {e}")

        # Batch 4.3: Graph Audit Loop (Autonomous Gap Filling)
        try:
            from backend.tools.graph_audit_loop import register_graph_audit_actions
            registered.extend(register_graph_audit_actions(self, controller))
        except Exception as e:
            logger.warning(f"⚠️ Graph audit loop registration skipped: {e}")

        # Batch 5.1: Evidence Vault (Unified Persistent Storage)
        try:
            from backend.tools.evidence_vault import register_evidence_vault_actions
            registered.extend(register_evidence_vault_actions(self, controller))
        except Exception as e:
            logger.warning(f"⚠️ Evidence vault registration skipped: {e}")

        # Batch 5.2: Unified Report Generator (Full-Provenance Reports)
        try:
            from backend.tools.unified_report_generator import register_report_generator_actions
            registered.extend(register_report_generator_actions(self, controller))
        except Exception as e:
            logger.warning(f"⚠️ Report generator registration skipped: {e}")

        # Batch 6.1: HF Harvester (Intelligence Cache)
        try:
            from backend.tools.hf_harvester import register_hf_harvester_actions
            registered.extend(register_hf_harvester_actions(self, controller))
        except Exception as e:
            logger.warning(f"⚠️ HF Harvester registration skipped: {e}")

        self._registered = True

        logger.info(
            f"🧬 ActionBridge wiring complete — "
            f"{len(registered)} actions registered: {registered}"
        )
        return registered

    # =========================================================================
    # BACKEND TOOL REGISTRATION
    # =========================================================================

    def register_backend_tools(self, controller: "MissionController") -> List[str]:
        """Register all backend tools as brain actions."""
        actions = []

        # --- search_web ---
        controller.register_action(
            name="search_web",
            action=self._action_search_web,
            description=(
                "Search the web using multiple engines with automatic failover. "
                "Supports both simple search and sentient smart_search with "
                "reflective reasoning, adaptive multi-routing, and self-correction. "
                "Params: query (str, required), max_results (int, default=10), "
                "smart (bool, default=False for sentient mode), "
                "context (str, default='general'), engine (str, optional)."
            ),
            estimated_time=15.0,
            success_probability=0.9,
        )
        actions.append("search_web")

        # --- scrape_page ---
        controller.register_action(
            name="scrape_page",
            action=self._action_scrape_page,
            description=(
                "Scrape a web page using adaptive strategy selection. "
                "Auto-selects between Camoufox (stealth), Scrapling, ReaderLM, "
                "ScrapeGraphAI, Firecrawl, or Schematron based on URL and needs. "
                "Params: url (str, required), schema (dict, optional for structured "
                "extraction), strategy (str, default='auto')."
            ),
            estimated_time=20.0,
            success_probability=0.85,
        )
        actions.append("scrape_page")

        # --- fetch_pdf ---
        controller.register_action(
            name="fetch_pdf",
            action=self._action_fetch_pdf,
            description=(
                "Download a research paper from arXiv (by ID or URL) or any "
                "direct PDF URL. Returns local file path and metadata. "
                "Params: source (str, required — arXiv ID like '2506.18096', "
                "arXiv URL, or direct PDF URL)."
            ),
            estimated_time=30.0,
            success_probability=0.85,
        )
        actions.append("fetch_pdf")

        # --- process_pdf ---
        controller.register_action(
            name="process_pdf",
            action=self._action_process_pdf,
            description=(
                "Process a downloaded PDF to extract structured information: "
                "text, metadata (title, authors, abstract), sections, figures, "
                "tables, equations. Params: file_path (str, required — path to PDF), "
                "high_fidelity (bool, default=False — if True uses VLM pipeline)."
            ),
            estimated_time=60.0,
            success_probability=0.9,
        )
        actions.append("process_pdf")

        # --- vlm_parse ---
        controller.register_action(
            name="vlm_parse",
            action=self._action_vlm_parse,
            description=(
                "High-fidelity VLM (Vision Language Model) parsing of a PDF. "
                "Converts each page to 4K images then uses MiniCPM-o for "
                "pixel-perfect text extraction. Much slower but captures figures, "
                "tables, and equations that text extraction misses. "
                "Params: file_path (str, required), output_dir (str, required)."
            ),
            estimated_time=180.0,
            success_probability=0.75,
        )
        actions.append("vlm_parse")

        logger.info(f"📦 Registered {len(actions)} backend tool actions")
        return actions

    # =========================================================================
    # BROWSER ACTION REGISTRATION
    # =========================================================================

    def register_browser_actions(self, controller: "MissionController") -> List[str]:
        """Register all browser capabilities as brain actions."""
        actions = []

        # --- browser_navigate ---
        controller.register_action(
            name="browser_navigate",
            action=self._action_browser_navigate,
            description=(
                "Navigate the browser to a URL with smart waiting and network "
                "idle detection. Returns current URL and page title after navigation. "
                "Params: url (str, required). "
                "Alternative: query (str) for DuckDuckGo search navigation."
            ),
            estimated_time=10.0,
            success_probability=0.9,
        )
        actions.append("browser_navigate")

        # --- browser_click ---
        controller.register_action(
            name="browser_click",
            action=self._action_browser_click,
            description=(
                "Click an element on the page. Supports clicking by DOM element "
                "index (most reliable) or by visible text content. "
                "Params: index (int, click by DOM index — preferred) OR "
                "text (str, click by visible text match)."
            ),
            estimated_time=5.0,
            success_probability=0.85,
        )
        actions.append("browser_click")

        # --- browser_type ---
        controller.register_action(
            name="browser_type",
            action=self._action_browser_type,
            description=(
                "Type text into a form element identified by DOM index. "
                "Handles focus, clear, type, and optional Enter press. "
                "Params: index (int, required — DOM element index), "
                "text (str, required — text to type), "
                "press_enter (bool, default=True)."
            ),
            estimated_time=5.0,
            success_probability=0.85,
        )
        actions.append("browser_type")

        # --- browser_extract ---
        controller.register_action(
            name="browser_extract",
            action=self._action_browser_extract,
            description=(
                "Extract content from the current browser page. "
                "Modes: 'text' (visible text, truncated to 5000 chars), "
                "'dom' (interactive elements list with indices), "
                "'full' (URL + title + DOM + text + timestamp), "
                "'info' (structured page state dict). "
                "Params: mode (str, default='text')."
            ),
            estimated_time=3.0,
            success_probability=0.95,
        )
        actions.append("browser_extract")

        logger.info(f"🌐 Registered {len(actions)} browser actions")
        return actions

    # =========================================================================
    # META-AGENT REGISTRATION
    # =========================================================================

    def register_meta_agents(self, controller: "MissionController") -> List[str]:
        """Register meta-agents (compound tools) as brain actions."""
        actions = []

        # --- scout_research ---
        controller.register_action(
            name="scout_research",
            action=self._action_scout_research,
            description=(
                "Launch a deep research session using recursive Breadth × Depth "
                "search. Generates multiple search angles, executes across APIs, "
                "goes deeper on promising leads, and deduplicates findings. "
                "Params: query (str, required), breadth (int, default=3 — number "
                "of search angles), depth (int, default=2 — levels of recursion), "
                "max_findings (int, default=20)."
            ),
            estimated_time=120.0,
            success_probability=0.7,
        )
        actions.append("scout_research")

        logger.info(f"🤖 Registered {len(actions)} meta-agent actions")
        return actions

    # =========================================================================
    # HARVESTER REGISTRATION (Batch 2.2 — Cortex PaperHarvester)
    # =========================================================================

    def register_harvester_actions(self, controller: "MissionController") -> List[str]:
        """Register cortex PaperHarvester as the ONE harvester (deprecates backend harvesters)."""
        actions = []

        controller.register_action(
            name="harvest_papers",
            action=self._action_harvest_papers,
            description=(
                "Harvest papers from multiple sources (ArXiv, HuggingFace, SemanticScholar, "
                "PapersWithCode, OpenReview, RSS). Params: query (str, required), "
                "sources (list[str], optional), max_papers (int, default=100), "
                "download_pdfs (bool, default=False), extract_text (bool, default=False)."
            ),
            estimated_time=60.0,
            success_probability=0.85,
        )
        actions.append("harvest_papers")

        controller.register_action(
            name="harvest_trending",
            action=self._action_harvest_trending,
            description=(
                "Get trending papers from PapersWithCode or HuggingFace. "
                "Params: source (str, default='papers_with_code'), limit (int, default=50)."
            ),
            estimated_time=30.0,
            success_probability=0.8,
        )
        actions.append("harvest_trending")

        controller.register_action(
            name="harvest_by_category",
            action=self._action_harvest_by_category,
            description=(
                "Harvest papers from specific ArXiv categories. "
                "Params: categories (list[str], required — e.g. ['cs.AI','cs.CL']), "
                "days_back (int, default=7), max_per_category (int, default=50)."
            ),
            estimated_time=45.0,
            success_probability=0.85,
        )
        actions.append("harvest_by_category")

        controller.register_action(
            name="get_daily_papers",
            action=self._action_get_daily_papers,
            description=(
                "Get papers from the last 24 hours via RSS feeds. "
                "Params: categories (list[str], optional), download_pdfs (bool, default=False)."
            ),
            estimated_time=30.0,
            success_probability=0.8,
        )
        actions.append("get_daily_papers")

        controller.register_action(
            name="get_and_process",
            action=self._action_get_and_process,
            description=(
                "Fully process a single paper: fetch, download PDF, extract text, "
                "enrich metadata, build citation graph. "
                "Params: arxiv_id (str), doi (str), title (str) — at least one required, "
                "citation_depth (int, default=1)."
            ),
            estimated_time=90.0,
            success_probability=0.8,
        )
        actions.append("get_and_process")

        logger.info(f"🌾 Registered {len(actions)} harvester actions (cortex PaperHarvester)")
        return actions

    # =========================================================================
    # ACTION IMPLEMENTATIONS
    # =========================================================================

    # -------------------------------------------------------------------------
    # search_web
    # -------------------------------------------------------------------------
    async def _action_search_web(
        self, name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Search the web using SearchAggregator.

        Params:
            query (str, required): Search query
            max_results (int, default=10): Maximum results
            smart (bool, default=False): Use sentient smart_search
            context (str, default='general'): Context for smart_search
            engine (str, optional): Force specific engine
        """
        start = time.time()
        try:
            agg = self._tools.search_aggregator
            if agg is None:
                return _tool_unavailable(name, "SearchAggregator")

            query = params.get("query")
            if not query:
                return _make_result(name, False, error="Missing required param: 'query'")

            max_results = params.get("max_results", 10)
            use_smart = params.get("smart", False)
            context = params.get("context", "general")
            engine = params.get("engine")

            if use_smart:
                # smart_search is async
                results = await agg.smart_search(query, context=context)
            else:
                # search() is sync — run in executor to avoid blocking
                loop = asyncio.get_event_loop()
                results = await loop.run_in_executor(
                    None,
                    lambda: agg.search(query, max_results=max_results, preferred_engine=engine),
                )

            # Convert UnifiedSearchResult → serializable dicts
            serialized = [
                {
                    "title": r.title,
                    "link": r.link,
                    "snippet": r.snippet,
                    "engine": r.engine,
                    "score": r.score,
                    "cluster": getattr(r, "cluster", "General"),
                }
                for r in results
            ]

            elapsed = time.time() - start
            return _make_result(
                action_name=name,
                success=True,
                result={"results": serialized, "count": len(serialized), "query": query},
                confidence=min(1.0, len(serialized) / max(max_results, 1)),
                quality_score=0.8 if len(serialized) >= 3 else 0.4,
                execution_time=elapsed,
            )

        except Exception as e:
            logger.error(f"❌ search_web failed: {e}\n{traceback.format_exc()}")
            return _make_result(
                name, False, error=str(e), execution_time=time.time() - start
            )

    # -------------------------------------------------------------------------
    # scrape_page
    # -------------------------------------------------------------------------
    async def _action_scrape_page(
        self, name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Scrape a web page using AdaptiveScraper.

        Params:
            url (str, required): URL to scrape
            schema (dict, optional): Schema for structured extraction
            strategy (str, default='auto'): Scraping strategy
        """
        start = time.time()
        try:
            scraper = self._tools.adaptive_scraper
            if scraper is None:
                return _tool_unavailable(name, "AdaptiveScraper")

            url = params.get("url")
            if not url:
                return _make_result(name, False, error="Missing required param: 'url'")

            schema = params.get("schema")
            strategy_str = params.get("strategy", "auto")

            # Convert string strategy to enum
            from backend.tools.adaptive_scraper import ScraperStrategy
            try:
                strategy = ScraperStrategy(strategy_str)
            except ValueError:
                strategy = ScraperStrategy.AUTO

            content = await scraper.scrape(url, schema=schema, strategy=strategy)

            if content.error:
                return _make_result(
                    name, False,
                    error=f"Scrape error: {content.error}",
                    result={"url": url, "strategy_used": content.strategy_used},
                    execution_time=time.time() - start,
                )

            elapsed = time.time() - start
            return _make_result(
                action_name=name,
                success=True,
                result={
                    "url": content.url,
                    "title": content.title,
                    "markdown": content.markdown,
                    "structured_data": content.structured_data,
                    "strategy_used": content.strategy_used,
                },
                confidence=0.85,
                quality_score=0.9 if content.markdown and len(content.markdown) > 100 else 0.5,
                execution_time=elapsed,
            )

        except Exception as e:
            logger.error(f"❌ scrape_page failed: {e}\n{traceback.format_exc()}")
            return _make_result(
                name, False, error=str(e), execution_time=time.time() - start
            )

    # -------------------------------------------------------------------------
    # fetch_pdf
    # -------------------------------------------------------------------------
    async def _action_fetch_pdf(
        self, name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Fetch a research paper PDF.

        Params:
            source (str, required): arXiv ID, arXiv URL, or direct PDF URL
        """
        start = time.time()
        try:
            fetcher = self._tools.paper_fetcher
            if fetcher is None:
                return _tool_unavailable(name, "PaperFetcher")

            source = params.get("source")
            if not source:
                return _make_result(name, False, error="Missing required param: 'source'")

            # PaperFetcher.fetch() is sync — run in executor
            loop = asyncio.get_event_loop()
            file_path, metadata = await loop.run_in_executor(
                None, lambda: fetcher.fetch(source)
            )

            if file_path is None:
                return _make_result(
                    name, False,
                    error=f"Could not fetch paper from source: {source}",
                    execution_time=time.time() - start,
                )

            elapsed = time.time() - start
            return _make_result(
                action_name=name,
                success=True,
                result={
                    "file_path": file_path,
                    "metadata": metadata or {},
                    "source": source,
                },
                confidence=0.95,
                quality_score=0.9,
                execution_time=elapsed,
            )

        except Exception as e:
            logger.error(f"❌ fetch_pdf failed: {e}\n{traceback.format_exc()}")
            return _make_result(
                name, False, error=str(e), execution_time=time.time() - start
            )

    # -------------------------------------------------------------------------
    # process_pdf
    # -------------------------------------------------------------------------
    async def _action_process_pdf(
        self, name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Process a PDF to extract structured information.

        Params:
            file_path (str, required): Path to PDF file
            high_fidelity (bool, default=False): Use VLM pipeline
        """
        start = time.time()
        try:
            processor = self._tools.pdf_processor
            if processor is None:
                return _tool_unavailable(name, "PDFProcessor")

            file_path_str = params.get("file_path")
            if not file_path_str:
                return _make_result(name, False, error="Missing required param: 'file_path'")

            file_path = Path(file_path_str)
            if not file_path.exists():
                return _make_result(
                    name, False,
                    error=f"PDF file not found: {file_path}",
                    execution_time=time.time() - start,
                )

            high_fidelity = params.get("high_fidelity", False)

            # PDFProcessor.process_pdf is sync — run in executor
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: processor.process_pdf(file_path, high_fidelity=high_fidelity),
            )

            elapsed = time.time() - start

            # Assess quality based on extracted content
            has_abstract = bool(result.get("metadata", {}).get("abstract"))
            has_text = bool(result.get("text") or result.get("full_text"))
            quality = 0.9 if (has_abstract and has_text) else 0.6

            return _make_result(
                action_name=name,
                success=True,
                result=result,
                confidence=0.9 if has_text else 0.5,
                quality_score=quality,
                execution_time=elapsed,
            )

        except Exception as e:
            logger.error(f"❌ process_pdf failed: {e}\n{traceback.format_exc()}")
            return _make_result(
                name, False, error=str(e), execution_time=time.time() - start
            )

    # -------------------------------------------------------------------------
    # vlm_parse
    # -------------------------------------------------------------------------
    async def _action_vlm_parse(
        self, name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        High-fidelity VLM parsing of a PDF.

        Params:
            file_path (str, required): Path to PDF file
            output_dir (str, required): Directory for output images/data
        """
        start = time.time()
        try:
            vlm = self._tools.vlm_processor
            if vlm is None:
                return _tool_unavailable(name, "VLMProcessor")

            file_path_str = params.get("file_path")
            output_dir_str = params.get("output_dir")

            if not file_path_str:
                return _make_result(name, False, error="Missing required param: 'file_path'")
            if not output_dir_str:
                return _make_result(name, False, error="Missing required param: 'output_dir'")

            file_path = Path(file_path_str)
            output_dir = Path(output_dir_str)

            if not file_path.exists():
                return _make_result(
                    name, False,
                    error=f"PDF file not found: {file_path}",
                    execution_time=time.time() - start,
                )

            output_dir.mkdir(parents=True, exist_ok=True)

            # VLMProcessor.process_pdf_high_fidelity is async
            pages_data = await vlm.process_pdf_high_fidelity(file_path, output_dir)

            elapsed = time.time() - start

            # Convert PageData objects to dicts for transport
            serialized_pages = []
            for page in pages_data:
                try:
                    serialized_pages.append(asdict(page))
                except Exception:
                    serialized_pages.append({
                        "page_number": getattr(page, "page_number", 0),
                        "text": getattr(page, "text", ""),
                    })

            return _make_result(
                action_name=name,
                success=True,
                result={
                    "pages": serialized_pages,
                    "page_count": len(serialized_pages),
                    "output_dir": str(output_dir),
                },
                confidence=0.85,
                quality_score=0.95 if serialized_pages else 0.0,
                execution_time=elapsed,
            )

        except Exception as e:
            logger.error(f"❌ vlm_parse failed: {e}\n{traceback.format_exc()}")
            return _make_result(
                name, False, error=str(e), execution_time=time.time() - start
            )

    # -------------------------------------------------------------------------
    # browser_navigate
    # -------------------------------------------------------------------------
    async def _action_browser_navigate(
        self, name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Navigate browser to a URL or search query.

        Params:
            url (str): Direct URL to navigate to
            query (str): Search query (navigates to DuckDuckGo search)
            --- At least one of url or query must be provided ---
        """
        start = time.time()
        try:
            if not await self._tools.ensure_browser_started():
                return _tool_unavailable(name, "BrowserController")

            bc = self._tools.browser_controller
            url = params.get("url")
            query = params.get("query")

            if not url and not query:
                return _make_result(
                    name, False,
                    error="Missing required param: 'url' or 'query'",
                )

            if query and not url:
                # Use search_url for DuckDuckGo search
                current_url = await bc.search_url(
                    query,
                    time_filter=params.get("time_filter", "none"),
                )
            else:
                current_url = await bc.goto(url)

            title = await bc.get_title()
            elapsed = time.time() - start

            return _make_result(
                action_name=name,
                success=True,
                result={
                    "current_url": current_url,
                    "title": title,
                },
                confidence=0.95,
                quality_score=0.9,
                execution_time=elapsed,
            )

        except Exception as e:
            logger.error(f"❌ browser_navigate failed: {e}\n{traceback.format_exc()}")
            return _make_result(
                name, False, error=str(e), execution_time=time.time() - start
            )

    # -------------------------------------------------------------------------
    # browser_click
    # -------------------------------------------------------------------------
    async def _action_browser_click(
        self, name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Click an element on the current browser page.

        Params:
            index (int): DOM element index to click (preferred, most reliable)
            text (str): Visible text to search and click (fallback)
            --- At least one must be provided ---
        """
        start = time.time()
        try:
            if not await self._tools.ensure_browser_started():
                return _tool_unavailable(name, "BrowserController")

            bc = self._tools.browser_controller
            index = params.get("index")
            text = params.get("text")

            if index is not None:
                clicked = await bc.click_element(int(index))
            elif text:
                clicked = await bc.click_element_by_text(text)
            else:
                return _make_result(
                    name, False,
                    error="Missing required param: 'index' or 'text'",
                )

            elapsed = time.time() - start
            return _make_result(
                action_name=name,
                success=bool(clicked),
                result={
                    "clicked": bool(clicked),
                    "target_index": index,
                    "target_text": text,
                },
                confidence=0.9 if clicked else 0.1,
                quality_score=0.9 if clicked else 0.0,
                execution_time=elapsed,
            )

        except Exception as e:
            logger.error(f"❌ browser_click failed: {e}\n{traceback.format_exc()}")
            return _make_result(
                name, False, error=str(e), execution_time=time.time() - start
            )

    # -------------------------------------------------------------------------
    # browser_type
    # -------------------------------------------------------------------------
    async def _action_browser_type(
        self, name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Type text into a form element.

        Params:
            index (int, required): DOM element index to type into
            text (str, required): Text to type
            press_enter (bool, default=True): Whether to press Enter after typing
        """
        start = time.time()
        try:
            if not await self._tools.ensure_browser_started():
                return _tool_unavailable(name, "BrowserController")

            bc = self._tools.browser_controller
            index = params.get("index")
            text = params.get("text")
            press_enter = params.get("press_enter", True)

            if index is None:
                return _make_result(name, False, error="Missing required param: 'index'")
            if not text:
                return _make_result(name, False, error="Missing required param: 'text'")

            typed = await bc.type_into_element(
                int(index), text, press_enter=press_enter
            )

            elapsed = time.time() - start
            return _make_result(
                action_name=name,
                success=bool(typed),
                result={
                    "typed": bool(typed),
                    "element_index": index,
                    "text_entered": text,
                    "enter_pressed": press_enter,
                },
                confidence=0.9 if typed else 0.1,
                quality_score=0.9 if typed else 0.0,
                execution_time=elapsed,
            )

        except Exception as e:
            logger.error(f"❌ browser_type failed: {e}\n{traceback.format_exc()}")
            return _make_result(
                name, False, error=str(e), execution_time=time.time() - start
            )

    # -------------------------------------------------------------------------
    # browser_extract
    # -------------------------------------------------------------------------
    async def _action_browser_extract(
        self, name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Extract content from the current browser page.

        Params:
            mode (str, default='text'):
                'text' - Visible text content (truncated to 5000 chars)
                'dom'  - Interactive elements list with indices
                'full' - URL + title + DOM + text + timestamp
                'info' - Structured page state dictionary
        """
        start = time.time()
        try:
            if not await self._tools.ensure_browser_started():
                return _tool_unavailable(name, "BrowserController")

            bc = self._tools.browser_controller
            mode = params.get("mode", "text")

            content = None

            if mode == "text":
                content = await bc.get_text_content()
                result_data = {"text": content, "mode": mode}

            elif mode == "dom":
                content = await bc.dom_capture()
                result_data = {"dom_elements": content, "mode": mode}

            elif mode == "full":
                content = await bc.get_full_context()
                result_data = {"full_context": content, "mode": mode}

            elif mode == "info":
                content = await bc.get_page_info()
                result_data = {"page_info": content, "mode": mode}

            else:
                return _make_result(
                    name, False,
                    error=f"Unknown extract mode: '{mode}'. Use: text, dom, full, info",
                )

            elapsed = time.time() - start
            has_content = bool(content)

            return _make_result(
                action_name=name,
                success=has_content,
                result=result_data,
                confidence=0.95 if has_content else 0.1,
                quality_score=0.9 if has_content else 0.0,
                execution_time=elapsed,
            )

        except Exception as e:
            logger.error(f"❌ browser_extract failed: {e}\n{traceback.format_exc()}")
            return _make_result(
                name, False, error=str(e), execution_time=time.time() - start
            )

    # -------------------------------------------------------------------------
    # scout_research
    # -------------------------------------------------------------------------
    async def _action_scout_research(
        self, name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Launch a deep research session with recursive BxD search.

        Params:
            query (str, required): Research query
            breadth (int, default=3): Number of search angles
            depth (int, default=2): Levels of recursive deepening
            max_findings (int, default=20): Maximum findings to return
        """
        start = time.time()
        try:
            query = params.get("query")
            if not query:
                return _make_result(name, False, error="Missing required param: 'query'")

            scout = self._tools.get_scout_agent()
            if scout is None:
                return _tool_unavailable(name, "ScoutAgent")

            # Update config if params override defaults
            breadth = params.get("breadth")
            depth = params.get("depth")
            max_findings = params.get("max_findings")

            if breadth is not None:
                scout.config.breadth = int(breadth)
            if depth is not None:
                scout.config.depth = int(depth)
            if max_findings is not None:
                scout.config.max_findings = int(max_findings)

            # ScoutAgent.research() is async  
            findings = await scout.research(query)

            # Convert Finding objects to serializable dicts
            serialized = []
            for f in findings:
                serialized.append({
                    "title": getattr(f, "title", ""),
                    "url": getattr(f, "url", ""),
                    "snippet": getattr(f, "snippet", ""),
                    "source": getattr(f, "source", ""),
                    "relevance": getattr(f, "relevance", 0.0),
                })

            elapsed = time.time() - start
            return _make_result(
                action_name=name,
                success=True,
                result={
                    "findings": serialized,
                    "count": len(serialized),
                    "query": query,
                    "breadth": scout.config.breadth,
                    "depth": scout.config.depth,
                },
                confidence=min(1.0, len(serialized) / max(scout.config.max_findings, 1)),
                quality_score=0.85 if serialized else 0.0,
                execution_time=elapsed,
            )

        except Exception as e:
            logger.error(f"❌ scout_research failed: {e}\n{traceback.format_exc()}")
            return _make_result(
                name, False, error=str(e), execution_time=time.time() - start
            )

    # =========================================================================
    # HARVESTER ACTION IMPLEMENTATIONS (Batch 2.2)
    # =========================================================================

    async def _action_harvest_papers(self, name: str, params: Dict[str, Any]) -> ExecutionResult:
        start = time.time()
        try:
            h = self._tools.paper_harvester
            if h is None:
                return _tool_unavailable(name, "PaperHarvester")
            query = params.get("query")
            if not query:
                return _make_result(name, False, error="Missing required param: 'query'")
            result = await h.harvest(
                query=query,
                sources=params.get("sources"),
                max_papers=params.get("max_papers", 100),
                download_pdfs=params.get("download_pdfs", False),
                extract_text=params.get("extract_text", False),
            )
            return _make_result(name, True, result={
                "total_found": result.total_found,
                "total_downloaded": result.total_downloaded,
                "paper_count": len(result.papers),
                "papers": [{"id": p.id, "title": p.title} for p in result.papers[:20]],
                "duration": result.duration_seconds,
            }, confidence=0.85, quality_score=0.8, execution_time=time.time() - start)
        except Exception as e:
            logger.error(f"❌ harvest_papers failed: {e}")
            return _make_result(name, False, error=str(e), execution_time=time.time() - start)

    async def _action_harvest_trending(self, name: str, params: Dict[str, Any]) -> ExecutionResult:
        start = time.time()
        try:
            h = self._tools.paper_harvester
            if h is None:
                return _tool_unavailable(name, "PaperHarvester")
            from zenith_cortex.knowledge_grid.paper_harvester.types import SourceType
            source_str = params.get("source", "papers_with_code")
            try:
                source = SourceType(source_str)
            except ValueError:
                source = SourceType.PAPERS_WITH_CODE
            result = await h.harvest_trending(source=source, limit=params.get("limit", 50))
            return _make_result(name, True, result={
                "paper_count": len(result.papers),
                "papers": [{"id": p.id, "title": p.title} for p in result.papers[:20]],
            }, confidence=0.8, quality_score=0.8, execution_time=time.time() - start)
        except Exception as e:
            logger.error(f"❌ harvest_trending failed: {e}")
            return _make_result(name, False, error=str(e), execution_time=time.time() - start)

    async def _action_harvest_by_category(self, name: str, params: Dict[str, Any]) -> ExecutionResult:
        start = time.time()
        try:
            h = self._tools.paper_harvester
            if h is None:
                return _tool_unavailable(name, "PaperHarvester")
            from zenith_cortex.knowledge_grid.paper_harvester.types import CategoryFilter
            cat_strs = params.get("categories", [])
            categories = []
            for c in cat_strs:
                try:
                    categories.append(CategoryFilter(c))
                except ValueError:
                    pass
            if not categories:
                return _make_result(name, False, error="No valid categories provided")
            result = await h.harvest_by_category(
                categories=categories,
                days_back=params.get("days_back", 7),
                max_per_category=params.get("max_per_category", 50),
            )
            return _make_result(name, True, result={
                "paper_count": len(result.papers),
                "papers": [{"id": p.id, "title": p.title} for p in result.papers[:20]],
            }, confidence=0.85, quality_score=0.8, execution_time=time.time() - start)
        except Exception as e:
            logger.error(f"❌ harvest_by_category failed: {e}")
            return _make_result(name, False, error=str(e), execution_time=time.time() - start)

    async def _action_get_daily_papers(self, name: str, params: Dict[str, Any]) -> ExecutionResult:
        start = time.time()
        try:
            h = self._tools.paper_harvester
            if h is None:
                return _tool_unavailable(name, "PaperHarvester")
            from zenith_cortex.knowledge_grid.paper_harvester.types import CategoryFilter
            cat_strs = params.get("categories", [])
            categories = None
            if cat_strs:
                categories = []
                for c in cat_strs:
                    try:
                        categories.append(CategoryFilter(c))
                    except ValueError:
                        pass
            papers = await h.get_daily_papers(
                categories=categories,
                download_pdfs=params.get("download_pdfs", False),
            )
            return _make_result(name, True, result={
                "paper_count": len(papers),
                "papers": [{"id": p.id, "title": p.title} for p in papers[:20]],
            }, confidence=0.8, quality_score=0.8, execution_time=time.time() - start)
        except Exception as e:
            logger.error(f"❌ get_daily_papers failed: {e}")
            return _make_result(name, False, error=str(e), execution_time=time.time() - start)

    async def _action_get_and_process(self, name: str, params: Dict[str, Any]) -> ExecutionResult:
        start = time.time()
        try:
            h = self._tools.paper_harvester
            if h is None:
                return _tool_unavailable(name, "PaperHarvester")
            paper = await h.get_and_process(
                arxiv_id=params.get("arxiv_id"),
                doi=params.get("doi"),
                title=params.get("title"),
                citation_depth=params.get("citation_depth", 1),
            )
            if paper is None:
                return _make_result(name, False, error="Paper not found")
            return _make_result(name, True, result={
                "id": paper.id, "title": paper.title,
                "abstract": paper.abstract[:500] if paper.abstract else "",
                "status": paper.status.value if hasattr(paper.status, 'value') else str(paper.status),
                "has_text": bool(paper.full_text),
            }, confidence=0.9, quality_score=0.9, execution_time=time.time() - start)
        except Exception as e:
            logger.error(f"❌ get_and_process failed: {e}")
            return _make_result(name, False, error=str(e), execution_time=time.time() - start)

    # =========================================================================
    # INTROSPECTION & DIAGNOSTICS
    # =========================================================================

    def get_status(self) -> Dict[str, Any]:
        """
        Return diagnostics about which tools are available and ready.
        Useful for the brain to know its own capabilities.
        """
        return {
            "registered": self._registered,
            "tools": {
                "search_aggregator": self._tools.search_aggregator is not None,
                "adaptive_scraper": self._tools.adaptive_scraper is not None,
                "paper_fetcher": self._tools.paper_fetcher is not None,
                "pdf_processor": self._tools.pdf_processor is not None,
                "vlm_processor": self._tools.vlm_processor is not None,
                "browser_controller": self._tools.browser_controller is not None,
                "scout_agent": self._tools._scout_agent is not None,
                "paper_harvester": self._tools.paper_harvester is not None,
            },
            "action_count": 15 if self._registered else 0,
        }

    def __repr__(self) -> str:
        status = self.get_status()
        available = sum(1 for v in status["tools"].values() if v)
        total = len(status["tools"])
        return (
            f"<ActionBridge tools={available}/{total} "
            f"registered={status['registered']}>"
        )


# =============================================================================
# CONVENIENCE FACTORY
# =============================================================================

def create_action_bridge(controller: Optional["MissionController"] = None) -> ActionBridge:
    """
    Factory function to create and optionally wire an ActionBridge.

    Args:
        controller: If provided, immediately registers all actions.

    Returns:
        Configured ActionBridge instance
    """
    bridge = ActionBridge()
    if controller is not None:
        bridge.register_all(controller)
    return bridge
