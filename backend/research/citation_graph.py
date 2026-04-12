"""
Zenith Citation Graph (Sentient Component)

Manages the knowledge frontier.
Tracks papers, citations, and exploration state.
Uses 'Relevance Score' to prioritize the next best paper to read.
"""

import logging
from typing import Dict, List, Set, Optional
from dataclasses import dataclass, field

from .citation_extractor import Citation

logger = logging.getLogger(__name__)

@dataclass
class PaperNode:
    title: str
    url: Optional[str] = None
    citation_id: str = "" # Normalized ID
    citations_out: List["Citation"] = field(default_factory=list)
    citations_in: int = 0
    explored: bool = False
    relevance: float = 0.0

class CitationGraph:
    def __init__(self):
        self.nodes: Dict[str, PaperNode] = {}
        self.frontier: List[str] = [] # List of IDs to explore
        
    def add_paper(self, title: str, url: str = None, explored: bool = False) -> str:
        """Adds a paper to the graph. Returns its ID."""
        node_id = self._normalize_title(title)
        
        if node_id not in self.nodes:
            self.nodes[node_id] = PaperNode(title=title, url=url, citation_id=node_id, explored=explored)
        else:
            # Update info if we found a better URL or marked as explored
            if url: self.nodes[node_id].url = url
            if explored: self.nodes[node_id].explored = True
            
        return node_id

    def add_citations(self, source_id: str, citations: List[Citation]):
        """Adds outgoing edges from a source paper."""
        if source_id not in self.nodes:
            return
            
        for cit in citations:
            target_id = self.add_paper(cit.title, cit.url, explored=False)
            
            # Record edge (simple list for now)
            self.nodes[source_id].citations_out.append(cit)
            self.nodes[target_id].citations_in += 1
            
            # Add to frontier if not explored
            if not self.nodes[target_id].explored and target_id not in self.frontier:
                self.frontier.append(target_id)
                
    def get_frontier_ranked(self, query: str = "") -> List[PaperNode]:
        """
        Returns unexplored papers ranked by relevance.
        (Sentient Logic: Citations with high in-degree + keyword match)
        """
        candidates = []
        for pid in self.frontier:
            if self.nodes[pid].explored:
                continue
            candidates.append(self.nodes[pid])
            
        # Simple Ranking: In-Degree is a proxy for importance
        # + Keyword Match
        for node in candidates:
            score = node.citations_in * 1.0
            if query and query.lower() in node.title.lower():
                score += 5.0
            node.relevance = score
            
        return sorted(candidates, key=lambda x: x.relevance, reverse=True)
        
    def save_to_disk(self, path: str = "data/citation_graph.json"):
        """Persists the graph state to disk."""
        import json
        import os
        os.makedirs(os.path.dirname(path), exist_ok=True)
        
        data = {
            "nodes": {
                pid: {
                    "title": node.title,
                    "url": node.url,
                    "explored": node.explored,
                    "citations_in": node.citations_in,
                    "relevance": node.relevance
                    # Not saving outgoing edges to keep JSON small for now, can be re-inferred or cleared
                }
                for pid, node in self.nodes.items()
            },
            "frontier": self.frontier
        }
        
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        logger.info(f"Graph saved to {path}")

    def load_from_disk(self, path: str = "data/citation_graph.json"):
        """Loads graph state from disk."""
        import json
        import os
        if not os.path.exists(path):
            return
            
        try:
            with open(path, "r") as f:
                data = json.load(f)
                
            self.frontier = data.get("frontier", [])
            for pid, pdata in data.get("nodes", {}).items():
                self.nodes[pid] = PaperNode(
                    title=pdata["title"],
                    url=pdata.get("url"),
                    citation_id=pid,
                    citations_in=pdata.get("citations_in", 0),
                    explored=pdata.get("explored", False),
                    relevance=pdata.get("relevance", 0.0)
                )
            logger.info(f"Graph loaded with {len(self.nodes)} nodes")
        except Exception as e:
            logger.error(f"Failed to load graph: {e}")

    def _normalize_title(self, title: str) -> str:
        """Simply normalization for ID: lowercase, alphanumeric only."""
        return "".join(c for c in title.lower() if c.isalnum())
