"""
🕸️ Citation Graph
==================

NetworkX-based citation graph for paper relationships.

Features:
- Citation graph construction
- Influence analysis
- Cluster detection
- Path finding
- Visualization export
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Set, Tuple

logger = logging.getLogger(__name__)

# Try to import networkx
try:
    import networkx as nx
    HAS_NETWORKX = True
except ImportError:
    HAS_NETWORKX = False
    logger.warning("NetworkX not installed. Citation graph features will be limited.")


class CitationGraph:
    """
    Citation graph for analyzing paper relationships.
    
    Uses NetworkX for graph operations and analysis.
    
    Usage:
        graph = CitationGraph()
        
        # Add papers
        graph.add_paper(paper)
        
        # Add citation edges
        graph.add_citation(paper1_id, paper2_id, is_influential=True)
        
        # Find influential papers
        influential = graph.get_most_influential(top_k=10)
        
        # Find citation path
        path = graph.find_path(paper1_id, paper2_id)
    """
    
    def __init__(self, graph_path: Optional[Path] = None):
        """
        Initialize the citation graph.
        
        Args:
            graph_path: Optional path to load/save graph from
        """
        if not HAS_NETWORKX:
            raise ImportError("NetworkX is required for CitationGraph")
        
        self.graph = nx.DiGraph()
        self.graph_path = graph_path
        
        # Paper metadata cache
        self._paper_data: Dict[str, Dict[str, Any]] = {}
        
        # Load existing graph
        if graph_path and graph_path.exists():
            self.load(graph_path)
    
    def add_paper(
        self,
        paper_id: str,
        title: Optional[str] = None,
        year: Optional[int] = None,
        citation_count: int = 0,
        categories: Optional[List[str]] = None,
    ):
        """
        Add a paper node to the graph.
        
        Args:
            paper_id: Unique paper identifier
            title: Paper title
            year: Publication year
            citation_count: Total citation count
            categories: Paper categories
        """
        # Ensure categories is a string for GraphML compatibility
        if isinstance(categories, list):
            categories_str = ",".join(categories)
        else:
            categories_str = str(categories) if categories else ""

        self.graph.add_node(
            paper_id,
            title=title,
            year=year,
            citation_count=citation_count,
            categories=categories_str,
        )
        
        self._paper_data[paper_id] = {
            "title": title,
            "year": year,
            "citation_count": citation_count,
            "categories": categories_str,
        }
    
    def add_citation(
        self,
        citing_paper_id: str,
        cited_paper_id: str,
        is_influential: bool = False,
        context: Optional[str] = None,
    ):
        """
        Add a citation edge.
        
        Args:
            citing_paper_id: Paper that makes the citation
            cited_paper_id: Paper being cited
            is_influential: Whether this is an influential citation
            context: Citation context snippet
        """
        # Ensure both nodes exist
        if citing_paper_id not in self.graph:
            self.graph.add_node(citing_paper_id)
        if cited_paper_id not in self.graph:
            self.graph.add_node(cited_paper_id)
        
        self.graph.add_edge(
            citing_paper_id,
            cited_paper_id,
            is_influential=is_influential,
            context=context,
            weight=2.0 if is_influential else 1.0,
        )
    
    def get_citations(self, paper_id: str) -> List[str]:
        """Get papers that cite this paper."""
        return list(self.graph.predecessors(paper_id))
    
    def get_references(self, paper_id: str) -> List[str]:
        """Get papers that this paper cites."""
        return list(self.graph.successors(paper_id))
    
    def get_citation_count(self, paper_id: str) -> int:
        """Get number of citations for a paper."""
        return self.graph.in_degree(paper_id)
    
    def get_reference_count(self, paper_id: str) -> int:
        """Get number of references from a paper."""
        return self.graph.out_degree(paper_id)
    
    def get_most_cited(self, top_k: int = 10) -> List[Tuple[str, int]]:
        """
        Get most cited papers.
        
        Args:
            top_k: Number of papers to return
            
        Returns:
            List of (paper_id, citation_count) tuples
        """
        in_degrees = [(n, self.graph.in_degree(n)) for n in self.graph.nodes()]
        in_degrees.sort(key=lambda x: x[1], reverse=True)
        return in_degrees[:top_k]
    
    def get_most_influential(self, top_k: int = 10) -> List[Tuple[str, float]]:
        """
        Get most influential papers using PageRank.
        
        Args:
            top_k: Number of papers to return
            
        Returns:
            List of (paper_id, influence_score) tuples
        """
        if len(self.graph) == 0:
            return []
        
        pagerank = nx.pagerank(self.graph, weight='weight')
        sorted_pr = sorted(pagerank.items(), key=lambda x: x[1], reverse=True)
        return sorted_pr[:top_k]
    
    def find_path(
        self,
        source_id: str,
        target_id: str,
    ) -> Optional[List[str]]:
        """
        Find citation path between two papers.
        
        Args:
            source_id: Starting paper
            target_id: Target paper
            
        Returns:
            List of paper IDs forming the path, or None if no path
        """
        try:
            # Use undirected view for path finding
            path = nx.shortest_path(self.graph.to_undirected(), source_id, target_id)
            return path
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None
    
    def get_common_citations(
        self,
        paper1_id: str,
        paper2_id: str,
    ) -> List[str]:
        """Find papers cited by both papers."""
        refs1 = set(self.get_references(paper1_id))
        refs2 = set(self.get_references(paper2_id))
        return list(refs1 & refs2)
    
    def get_cocited_papers(
        self,
        paper_id: str,
        min_cocitations: int = 2,
    ) -> List[Tuple[str, int]]:
        """
        Find papers frequently co-cited with this paper.
        
        Args:
            paper_id: Paper to find co-citations for
            min_cocitations: Minimum co-citation count
            
        Returns:
            List of (paper_id, co-citation_count) tuples
        """
        # Get all papers that cite this paper
        citing_papers = self.get_citations(paper_id)
        
        # Count co-cited papers
        cocitation_counts: Dict[str, int] = defaultdict(int)
        
        for citing in citing_papers:
            for other_cited in self.get_references(citing):
                if other_cited != paper_id:
                    cocitation_counts[other_cited] += 1
        
        # Filter and sort
        result = [
            (pid, count)
            for pid, count in cocitation_counts.items()
            if count >= min_cocitations
        ]
        result.sort(key=lambda x: x[1], reverse=True)
        
        return result
    
    def get_clusters(self, min_size: int = 3) -> List[Set[str]]:
        """
        Find paper clusters using community detection.
        
        Args:
            min_size: Minimum cluster size
            
        Returns:
            List of paper ID sets representing clusters
        """
        if len(self.graph) < min_size:
            return []
        
        # Use Louvain community detection on undirected graph
        undirected = self.graph.to_undirected()
        
        try:
            from networkx.algorithms import community
            communities = community.louvain_communities(undirected)
            return [c for c in communities if len(c) >= min_size]
        except (ImportError, AttributeError):
            # Fall back to connected components
            components = list(nx.connected_components(undirected))
            return [c for c in components if len(c) >= min_size]
    
    def get_paper_neighbors(
        self,
        paper_id: str,
        depth: int = 1,
    ) -> Set[str]:
        """
        Get papers within N hops of a paper.
        
        Args:
            paper_id: Center paper
            depth: Number of hops
            
        Returns:
            Set of paper IDs
        """
        neighbors = {paper_id}
        frontier = {paper_id}
        
        for _ in range(depth):
            new_frontier = set()
            for node in frontier:
                new_frontier.update(self.get_citations(node))
                new_frontier.update(self.get_references(node))
            new_frontier -= neighbors
            neighbors.update(new_frontier)
            frontier = new_frontier
        
        return neighbors
    
    def get_trending_papers(
        self,
        recent_years: int = 2,
        min_citations: int = 5,
    ) -> List[Tuple[str, float]]:
        """
        Find trending papers (high citations relative to age).
        
        Args:
            recent_years: Only consider papers from last N years
            min_citations: Minimum citation threshold
            
        Returns:
            List of (paper_id, trend_score) tuples
        """
        current_year = datetime.utcnow().year
        trending = []
        
        for node in self.graph.nodes():
            data = self._paper_data.get(node, {})
            year = data.get("year")
            
            if not year or current_year - year > recent_years:
                continue
            
            citation_count = self.get_citation_count(node)
            if citation_count < min_citations:
                continue
            
            # Trend score = citations / age
            age = max(1, current_year - year + 1)
            trend_score = citation_count / age
            
            trending.append((node, trend_score))
        
        trending.sort(key=lambda x: x[1], reverse=True)
        return trending
    
    def get_stats(self) -> Dict[str, Any]:
        """Get graph statistics."""
        return {
            "num_papers": self.graph.number_of_nodes(),
            "num_citations": self.graph.number_of_edges(),
            "avg_citations": (
                self.graph.number_of_edges() / max(1, self.graph.number_of_nodes())
            ),
            "density": nx.density(self.graph),
            "num_connected_components": (
                nx.number_weakly_connected_components(self.graph)
            ),
            "num_strongly_connected": (
                nx.number_strongly_connected_components(self.graph)
            ),
        }
    
    def save(self, path: Optional[Path] = None):
        """Save graph to file."""
        path = path or self.graph_path
        if not path:
            raise ValueError("No path specified for saving")
        
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save as GraphML
        nx.write_graphml(self.graph, str(path.with_suffix(".graphml")))
        
        # Save paper data
        with open(path.with_suffix(".json"), "w") as f:
            json.dump(self._paper_data, f, indent=2, default=str)
        
        logger.info(f"Saved citation graph to {path}")
    
    def load(self, path: Path):
        """Load graph from file."""
        graphml_path = path.with_suffix(".graphml")
        json_path = path.with_suffix(".json")
        
        if graphml_path.exists():
            self.graph = nx.read_graphml(str(graphml_path))
        
        if json_path.exists():
            with open(json_path, "r") as f:
                self._paper_data = json.load(f)
        
        logger.info(f"Loaded citation graph from {path}")
    
    def export_to_gexf(self, path: Path):
        """Export graph in GEXF format for visualization tools."""
        nx.write_gexf(self.graph, str(path))
    
    def export_to_json(self) -> Dict[str, Any]:
        """Export graph as JSON for web visualization."""
        nodes = []
        for node in self.graph.nodes():
            data = self._paper_data.get(node, {})
            nodes.append({
                "id": node,
                "title": data.get("title"),
                "year": data.get("year"),
                "citation_count": self.get_citation_count(node),
            })
        
        edges = []
        for u, v, data in self.graph.edges(data=True):
            edges.append({
                "source": u,
                "target": v,
                "is_influential": data.get("is_influential", False),
                "weight": data.get("weight", 1.0),
            })
        
        return {
            "nodes": nodes,
            "edges": edges,
            "stats": self.get_stats(),
        }
