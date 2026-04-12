"""
🕸️ Advanced Citation Harvester [DEPRECATED]
=============================================

⚠️  DEPRECATED — Use zenith_cortex.knowledge_grid.paper_harvester.orchestrator.PaperHarvester instead.
    This module is superseded by the cortex PaperHarvester which has multi-source,
    category, trending, citation building, PDF download, and text extraction.
    Wired via backend/action_bridge.py as action "harvest_papers".

Original: Upgraded harvester with recursive citation frontier expansion.
"""
import warnings
warnings.warn(
    "AdvancedHarvester is deprecated. Use cortex PaperHarvester via ActionBridge.",
    DeprecationWarning,
    stacklevel=2,
)

import asyncio
import logging
import json
import os
from datetime import datetime
from typing import List, Dict, Any, Set, Optional

from backend.tools.research_clients import ArXivClient, SemanticScholarClient

logger = logging.getLogger(__name__)

class AdvancedHarvester:
    """
    Autonomic harvester that builds a citation graph recursively.
    """
    
    def __init__(self, storage_path: str = "research_graph.json"):
        self.arxiv = ArXivClient()
        self.ss = SemanticScholarClient()
        self.storage_path = storage_path
        self.graph = {
            "nodes": {}, # paper_id -> paper_data
            "edges": [], # list of {source, target, type}
            "frontier": [] # list of paper_ids to explore next
        }
        self.processed_ids: Set[str] = set()
        self._load_graph()

    def _load_graph(self):
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, 'r') as f:
                    self.graph = json.load(f)
                self.processed_ids = set(self.graph["nodes"].keys())
                logger.info(f"Loaded graph with {len(self.graph['nodes'])} nodes.")
            except Exception as e:
                logger.error(f"Failed to load graph: {e}")

    def _save_graph(self):
        try:
            with open(self.storage_path, 'w') as f:
                json.dump(self.graph, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save graph: {e}")

    async def harvest_recursive(self, seed_query: str, max_depth: int = 2, limit_per_level: int = 5):
        """
        Deep harvest starting from a query.
        """
        logger.info(f"Starting deep harvest for: {seed_query} (Depth: {max_depth})")
        
        # 1. Initial Discovery
        results = await self.ss.search(seed_query, max_results=limit_per_level)
        for paper in results:
            self._add_paper_to_graph(paper)
            self.graph["frontier"].append(paper["id"])

        # 2. Level-by-level exploration (The Frontier)
        for depth in range(max_depth):
            current_frontier = list(self.graph["frontier"])
            self.graph["frontier"] = [] # Clear for next level
            
            # Pruning Logic for Level 2+ (Guard against exponential growth)
            if depth >= 1:
                # Rank frontier by citation count or relevance score if available
                current_frontier = sorted(
                    current_frontier, 
                    key=lambda x: self.graph["nodes"].get(x, {}).get("citation_count", 0),
                    reverse=True
                )[:limit_per_level * 2] # Keep top candidates for expansion

            logger.info(f"🕸️ Exploring level {depth+1}/{max_depth} with {len(current_frontier)} papers.")
            
            tasks = []
            for paper_id in current_frontier:
                if paper_id and paper_id not in self.processed_ids:
                    tasks.append(self._explore_paper(paper_id, limit_per_level))
            
            if tasks:
                # Run in parallel with concurrency limit (polite)
                level_results = await asyncio.gather(*tasks)
                # level_results is list of lists of new papers
                
            self._save_graph()
            
            if not self.graph["frontier"]:
                break
        
        logger.info("Harvest complete.")

    async def _explore_paper(self, paper_id: str, limit: int):
        """Explore citations for a single paper."""
        self.processed_ids.add(paper_id)
        
        try:
            citations = await self.ss.get_citations(paper_id, limit=limit)
            new_ids = []
            for citing in citations:
                self._add_paper_to_graph(citing)
                self.graph["edges"].append({
                    "source": citing["id"],
                    "target": paper_id,
                    "type": "cites"
                })
                if citing["id"] not in self.processed_ids:
                    self.graph["frontier"].append(citing["id"])
                    new_ids.append(citing["id"])
            return new_ids
        except Exception as e:
            logger.error(f"Error exploring paper {paper_id}: {e}")
            return []

    def _add_paper_to_graph(self, paper: Dict[str, Any]):
        pid = paper.get("id")
        if pid and pid not in self.graph["nodes"]:
            self.graph["nodes"][pid] = paper
            logger.debug(f"Added paper: {paper.get('title')}")
