"""
Adaptive Scraper for Sentient Research Agent
Combines Scrapling (Stealth) and ScrapeGraphAI (Adaptive Schema) for robust data extraction.
"""

import logging
import asyncio
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from enum import Enum
import json
import os
import requests
from bs4 import BeautifulSoup

# Import local tools
try:
    from .readerlm_tool import get_reader_tool
    from .schematron_tool import get_schematron_tool
    HAS_LOCAL_TOOLS = True
except ImportError:
    # Handle case where it's being called from a different context
    try:
        from backend.tools.readerlm_tool import get_reader_tool
        from backend.tools.schematron_tool import get_schematron_tool
        HAS_LOCAL_TOOLS = True
    except ImportError:
        HAS_LOCAL_TOOLS = False

try:
    from camoufox import Camoufox
    HAS_CAMOUFOX = True
except ImportError:
    HAS_CAMOUFOX = False

try:
    from scrapling import StealthyFetcher
    HAS_SCRAPLING = True
except ImportError:
    HAS_SCRAPLING = False

try:
    from scrapegraphai.graphs import SmartScraperGraph
    HAS_SCRAPEGRAPHAI = True
except ImportError:
    HAS_SCRAPEGRAPHAI = False

try:
    from firecrawl import FirecrawlApp
    HAS_FIRECRAWL = True
except ImportError:
    HAS_FIRECRAWL = False

logger = logging.getLogger(__name__)

class ScraperStrategy(Enum):
    AUTO = "auto"
    SCRAPEGRAPH_AI = "scrapegraphai" # LLM-based adaptive extraction
    SCRAPLING = "scrapling"          # Stealth browsing
    FIRECRAWL = "firecrawl"          # Markdown conversion
    READERLM = "readerlm"            # HTML to Markdown (Local)
    SCHEMATRON = "schematron"        # HTML to JSON (Local)
    FALLBACK = "fallback"            # Basic request

@dataclass
class ScrapedContent:
    url: str
    title: Optional[str] = None
    markdown: Optional[str] = None
    raw_html: Optional[str] = None
    structured_data: Optional[Dict[str, Any]] = None
    screenshot_path: Optional[str] = None
    strategy_used: str = "unknown"
    error: Optional[str] = None

class AdaptiveScraper:
    """
    Intelligent scraper that adapts its strategy based on the target URL and extraction needs.
    """
    
    def __init__(self, model_manager=None, headless: bool = True):
        self.model_manager = model_manager
        self.headless = headless
        
        # Initialize Firecrawl if key exists
        self.firecrawl = None
        if HAS_FIRECRAWL and os.getenv("FIRECRAWL_API_KEY"):
            try:
                self.firecrawl = FirecrawlApp(api_key=os.getenv("FIRECRAWL_API_KEY"))
            except Exception as e:
                logger.warning(f"Failed to init Firecrawl: {e}")

    async def scrape(self, url: str, schema: Optional[Dict] = None, strategy: ScraperStrategy = ScraperStrategy.AUTO) -> ScrapedContent:
        """
        Main entry point for scraping.
        """
        logger.info(f"Scraping {url} with strategy {strategy.value}")
        
        if strategy == ScraperStrategy.AUTO:
            # Sentient Heuristic:
            # 1. If schema provided -> Use Schematron (Local) or ScrapeGraphAI
            # 2. If just content -> Use ReaderLM (Local) or Scrapling
            if schema:
                strategy = ScraperStrategy.SCHEMATRON if HAS_LOCAL_TOOLS else ScraperStrategy.SCRAPEGRAPH_AI
            else:
                strategy = ScraperStrategy.READERLM if HAS_LOCAL_TOOLS else ScraperStrategy.SCRAPLING
        
        # execute strategy
        try:
            if strategy == ScraperStrategy.SCRAPEGRAPH_AI and HAS_SCRAPEGRAPHAI:
                return await self._scrape_with_graph(url, schema)
            elif strategy == ScraperStrategy.FIRECRAWL and self.firecrawl:
                return await self._scrape_with_firecrawl(url)
            elif strategy == ScraperStrategy.SCRAPLING and HAS_SCRAPLING:
                return await self._scrape_with_scrapling(url)
            elif strategy == ScraperStrategy.READERLM and HAS_LOCAL_TOOLS:
                return await self._scrape_with_readerlm(url)
            elif strategy == ScraperStrategy.SCHEMATRON and HAS_LOCAL_TOOLS:
                return await self._scrape_with_schematron(url, schema)
            else:
                return await self._fallback_scrape(url)
        except Exception as e:
            logger.error(f"Strategy {strategy.value} failed for {url}: {e}")
            # Failover logic
            if strategy != ScraperStrategy.FALLBACK:
                logger.info("Main strategy failed, trying fallback...")
                return await self._fallback_scrape(url)
            else:
                return ScrapedContent(url=url, error=str(e), strategy_used="failed")

    async def _scrape_with_scrapling(self, url: str) -> ScrapedContent:
        """
        Use Camoufox (preferred) or Scrapling for high-stealth scraping.
        """
        if HAS_CAMOUFOX:
            logger.info(f"🦊 Using Camoufox for zero-detection scrape of {url}")
            try:
                with Camoufox(headless=self.headless) as browser:
                    page = browser.new_page()
                    page.goto(url, wait_until="networkidle")
                    content = page.content()
                    title = page.title()
                    
                    # Convert to markdown if needed
                    from bs4 import BeautifulSoup
                    soup = BeautifulSoup(content, 'html.parser')
                    text = soup.get_text(separator='\n', strip=True)
                    
                    return ScrapedContent(
                        url=url,
                        title=title,
                        markdown=text,
                        raw_html=content,
                        strategy_used="camoufox"
                    )
            except Exception as e:
                logger.error(f"Camoufox failed: {e}")
                # Fallback to Scrapling
        
        if HAS_SCRAPLING:
            logger.info(f"Using Scrapling for {url}")
            try:
                fetcher = StealthyFetcher(
                    headless=self.headless,
                    auto_navigation=True
                )
                page = fetcher.fetch(url)
                text = page.get_text()
                
                return ScrapedContent(
                    url=url,
                    markdown=text,
                    raw_html=page.get_html(),
                    strategy_used="scrapling"
                )
            except Exception as e:
                logger.error(f"Scrapling error: {e}")
                raise e
        
        raise ImportError("Neither Camoufox nor Scrapling available.")

    async def _scrape_with_graph(self, url: str, schema: Dict) -> ScrapedContent:
        """
        Use ScrapeGraphAI to extract structured data based on schema.
        """
        logger.info(f"Using ScrapeGraphAI for {url}")
        
        # Configure the graph with local LLM if possible, or Ollama
        # We need to adapt the model config for ScrapeGraphAI
        llm_config = {
            "model": "ollama/qwen2.5:latest", # Default fallback
            "temperature": 0,
            "format": "json",  # Ollama specific
            "base_url": "http://localhost:11434",  # set ollama URL
        }
        
        # If we have a model manager, try to get a better model
        if self.model_manager:
            # Check for loaded reasoning model
            pass 
            
        graph_config = {
            "llm": llm_config,
            "verbose": True,
            "headless": self.headless,
        }
        
        try:
            # Create a smart scraper graph
            smart_scraper = SmartScraperGraph(
                prompt=f"Extract information according to this schema: {json.dumps(schema)}",
                source=url,
                config=graph_config
            )
            
            result = smart_scraper.run()
            
            return ScrapedContent(
                url=url,
                structured_data=result,
                strategy_used="scrapegraphai"
            )
        except Exception as e:
            logger.error(f"ScrapeGraphAI error: {e}")
            raise e

    async def _scrape_with_firecrawl(self, url: str) -> ScrapedContent:
        """
        Use Firecrawl for clean markdown.
        """
        logger.info(f"Using Firecrawl for {url}")
        try:
            scrape_result = self.firecrawl.scrape_url(url, params={'formats': ['markdown']})
            return ScrapedContent(
                url=url,
                markdown=scrape_result.get('markdown', ''),
                strategy_used="firecrawl"
            )
        except Exception as e:
            logger.error(f"Firecrawl error: {e}")
            raise e

    async def _scrape_with_readerlm(self, url: str) -> ScrapedContent:
        """
        Use ReaderLM-v2 for high-fidelity HTML-to-Markdown conversion.
        """
        logger.info(f"Using ReaderLM for {url}")
        try:
            # Use requests to get HTML
            resp = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"}, verify=False)
            resp.raise_for_status()
            html = resp.text
            
            reader = get_reader_tool()
            result = reader.html_to_markdown(html)
            
            return ScrapedContent(
                url=url,
                markdown=result.get("markdown", ""),
                strategy_used="readerlm",
                title=result.get("title") # Note: ReaderLMTool might not return title directly in markdown dict
            )
        except Exception as e:
            logger.error(f"ReaderLM extraction failed: {e}")
            raise e

    async def _scrape_with_schematron(self, url: str, schema: Optional[Dict]) -> ScrapedContent:
        """
        Use Schematron for high-fidelity HTML-to-JSON extraction.
        """
        logger.info(f"Using Schematron for {url}")
        try:
            if not schema:
                # Default to a basic paper schema if searching academic results
                schema = "research_paper"
                
            resp = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"}, verify=False)
            resp.raise_for_status()
            html = resp.text
            
            schem = get_schematron_tool(quality="fast") # 3B for speed
            result = schem.extract(html, schema=schema)
            
            return ScrapedContent(
                url=url,
                structured_data=result.get("data"),
                strategy_used="schematron"
            )
        except Exception as e:
            logger.error(f"Schematron extraction failed: {e}")
            raise e

    async def _fallback_scrape(self, url: str) -> ScrapedContent:
        """
        Basic requests fallback.
        """
        logger.info(f"Using Fallback/Basic requests for {url}")
        
        try:
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            resp = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"}, verify=False)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, 'html.parser')
            
            # Simple text extraction
            text = soup.get_text(separator='\n', strip=True)
            title = soup.title.string if soup.title else ""
            
            return ScrapedContent(
                url=url,
                title=title,
                markdown=text,
                strategy_used="fallback_requests"
            )
        except Exception as e:
            logger.error(f"Fallback scrape failed: {e}")
            raise e
