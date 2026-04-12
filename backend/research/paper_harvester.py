"""
Zenith Paper Harvester [DEPRECATED]

⚠️  DEPRECATED — Use zenith_cortex.knowledge_grid.paper_harvester.orchestrator.PaperHarvester instead.
    This module is superseded by the cortex PaperHarvester which has full multi-source
    harvesting (ArXiv, HF, SemanticScholar, PwC, OpenReview, RSS).
    Wired via backend/action_bridge.py as actions: harvest_papers, get_and_process, etc.

Original: Autonomous Research Orchestrator.
"""
import warnings
warnings.warn(
    "backend.research.PaperHarvester is deprecated. Use cortex PaperHarvester via ActionBridge.",
    DeprecationWarning,
    stacklevel=2,
)

import logging
import asyncio
from typing import List, Dict, Set
from datetime import datetime

from backend.tools.search_aggregator import SearchAggregator, UnifiedSearchResult
from crawler.crawler_ai.scraper.core.hybrid_scraper import HybridScraper
from backend.memory.vector_store import UnifiedVectorStore
from backend.memory.migration import MemoryMigrator
from zenith_browser.config import ZenithConfig

logger = logging.getLogger(__name__)

from backend.research.citation_extractor import CitationExtractor
from backend.research.citation_graph import CitationGraph

class PaperHarvester:
    def __init__(self, config: ZenithConfig = None):
        self.config = config or ZenithConfig()
        
        # Tools
        self.searcher = SearchAggregator()
        self.scraper = HybridScraper(config=self.config)
        self.memory = UnifiedVectorStore(config=self.config)
        self.migrator = MemoryMigrator(self.memory)
        self.extractor = CitationExtractor()
        
        # State (Graph)
        self.graph = CitationGraph()
        self.graph.load_from_disk() # Load persistence
        self.visited_urls: Set[str] = set()
        
        # Populate visited from graph
        for node in self.graph.nodes.values():
            if node.explored and node.url:
                self.visited_urls.add(node.url)
                
        self.papers_found: List[Dict] = []

    async def research(self, query: str, max_papers: int = 5, depth: int = 1):
        """
        Deep Research Pipeline (Graph-Based).
        Search -> Scrape -> Extract Citations -> Update Graph -> Prioritize -> Repeat
        """
        logger.info(f"Starting Sentient Research on: '{query}' (Depth: {depth})")
        
        # 0. Preload relevant context
        self.migrator.preload_context(query)
        
        # 1. Seed the Graph with Search Results
        candidates = await self._find_candidates(query)
        for cand in candidates:
            self.graph.add_paper(cand.title, cand.link, explored=False)
            
        processed_count = 0
        
        # Loop until max papers or frontier empty
        while processed_count < max_papers:
            # Get best next paper from Graph Frontier
            frontier = self.graph.get_frontier_ranked(query)
            if not frontier:
                logger.info("Frontier exhausted.")
                break
                
            target = frontier[0] 
            
            if not target.url or target.url in self.visited_urls:
                target.explored = True
                continue
                
            logger.info(f"Harvesting: {target.title} (Relevance: {target.relevance:.2f})")
            self.visited_urls.add(target.url)
            
            try:
                page = await self.scraper.smart_scrape(target.url, strategy="auto", retries=2)
                content = page.markdown_content or page.content
                
                if not content:
                    logger.warning(f"Empty content for {target.url}")
                    target.explored = True
                    continue

                # 3. Extract Citations & Links (Universal Graph)
                citations = self.extractor.extract(content)
                links = self.extractor.extract_links(content) # New: Web Graph
                
                # Merge citations + links (treat links as citations with URL)
                all_refs = citations + links
                self.graph.add_citations(target.citation_id, all_refs)
                
                # 4. Memorize & Save
                meta = {
                    "type": "research_node",
                    "title": target.title,
                    "url": target.url,
                    "query": query,
                    "citations_count": len(citations),
                    "links_count": len(links),
                    "extraction_method": page.metadata.get("extraction_method", "unknown"),
                    "graph_relevance": target.relevance,
                    "content": content
                }
                
                self.memory.add(content=content, metadata=[meta], layer="auto")
                self.papers_found.append(meta)
                
                target.explored = True
                processed_count += 1
                
                # Persist Graph State
                self.graph.save_to_disk()
                
            except Exception as e:
                logger.error(f"Failed to harvest {target.title}: {e}")
                target.explored = True # Skip to avoid loop
                
        self.migrator.consolidate_session()
        
        return {
            "status": "success",
            "papers_harvested": processed_count,
            "titles": [p['title'] for p in self.papers_found],
            "papers": self.papers_found
        }

    async def _find_candidates(self, query: str) -> List[UnifiedSearchResult]:
        """Uses SmartAggregator to find paper candidates."""
        results = await self.searcher.smart_search(query, context="research")
        return results
