"""
UltraRAG Graph-RAG Integration
Semantic Graph Builder for Research Papers

This module creates a semantic graph from hierarchical paper chunks,
enabling instant navigation between text mentions and their corresponding
figures/tables/equations.
"""

import logging
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
import networkx as nx
from pathlib import Path
import json

logger = logging.getLogger(__name__)


@dataclass
class GraphNode:
    """A node in the semantic graph"""
    node_id: str
    node_type: str  # 'section', 'paragraph', 'figure', 'table', 'equation'
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    embeddings: Optional[List[float]] = None


@dataclass
class GraphEdge:
    """An edge connecting two nodes"""
    source_id: str
    target_id: str
    edge_type: str  # 'contains', 'references', 'explains', 'supports'
    weight: float = 1.0


class PaperSemanticGraph:
    """
    Semantic Graph for Research Papers
    
    Converts hierarchical chunks into a graph structure where:
    - Nodes = Sections, Paragraphs, Figures, Tables, Equations
    - Edges = Semantic relationships (references, explanations, etc.)
    
    This enables UltraRAG's AgentCPM-Report to:
    1. Jump from a text mention → the referenced figure instantly
    2. Retrieve all evidence for a claim (text + figures + tables)
    3. Understand paper structure for better synthesis
    """
    
    def __init__(self):
        self.graph = nx.DiGraph()
        self.nodes: Dict[str, GraphNode] = {}
        self.edges: List[GraphEdge] = []
        logger.info("Initialized PaperSemanticGraph")
    
    def add_node(self, node: GraphNode):
        """Add a node to the graph"""
        self.nodes[node.node_id] = node
        self.graph.add_node(
            node.node_id,
            node_type=node.node_type,
            content=node.content[:500],  # Truncate for graph storage
            metadata=node.metadata
        )
        logger.debug(f"Added node: {node.node_id} ({node.node_type})")
    
    def add_edge(self, edge: GraphEdge):
        """Add an edge to the graph"""
        self.edges.append(edge)
        self.graph.add_edge(
            edge.source_id,
            edge.target_id,
            edge_type=edge.edge_type,
            weight=edge.weight
        )
        logger.debug(f"Added edge: {edge.source_id} --[{edge.edge_type}]--> {edge.target_id}")
    
    def build_from_paper_chunks(
        self,
        chunks: List[Dict[str, Any]],
        paper_id: str
    ):
        """
        Build semantic graph from paper chunks
        
        Args:
            chunks: List of hierarchical chunks from Youtu-HiChunk
            paper_id: Unique paper identifier
        """
        logger.info(f"Building semantic graph for paper: {paper_id}")
        
        section_nodes = {}
        paragraph_idx = 0
        
        for chunk in chunks:
            chunk_type = chunk.get('type', 'paragraph')
            chunk_id = chunk.get('id', f"{paper_id}_chunk_{paragraph_idx}")
            
            # Create node
            node = GraphNode(
                node_id=chunk_id,
                node_type=chunk_type,
                content=chunk.get('text', ''),
                metadata={
                    'page_number': chunk.get('page_number'),
                    'section': chunk.get('section'),
                    'parent_id': chunk.get('parent_id')
                }
            )
            self.add_node(node)
            
            # Track sections for hierarchy
            if chunk_type == 'section':
                section_nodes[chunk_id] = node
            
            # Add hierarchical edge (parent → child)
            parent_id = chunk.get('parent_id')
            if parent_id and parent_id in self.nodes:
                edge = GraphEdge(
                    source_id=parent_id,
                    target_id=chunk_id,
                    edge_type='contains'
                )
                self.add_edge(edge)
            
            # Detect references in text (e.g., "Figure 1", "Table 2", "Equation 3")
            self._extract_references(node)
            
            paragraph_idx += 1
        
        logger.info(f"Graph built: {len(self.nodes)} nodes, {len(self.edges)} edges")
    
    def _extract_references(self, node: GraphNode):
        """
        Extract references from text to figures/tables/equations
        Creates edges like: paragraph --[references]--> figure
        """
        import re
        
        text = node.content.lower()
        
        # Patterns for different reference types
        patterns = {
            'figure': r'(?:figure|fig\.?)\s*(\d+)',
            'table': r'table\s*(\d+)',
            'equation': r'(?:equation|eq\.?)\s*(\d+)'
        }
        
        for ref_type, pattern in patterns.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                # Create virtual reference node if not exists
                ref_id = f"{ref_type}_{match}"
                
                if ref_id not in self.nodes:
                    # Create placeholder node
                    ref_node = GraphNode(
                        node_id=ref_id,
                        node_type=ref_type,
                        content=f"{ref_type.capitalize()} {match}",
                        metadata={'number': match}
                    )
                    self.add_node(ref_node)
                
                # Create reference edge
                edge = GraphEdge(
                    source_id=node.node_id,
                    target_id=ref_id,
                    edge_type='references',
                    weight=0.8
                )
                self.add_edge(edge)
    
    def get_neighbors(
        self,
        node_id: str,
        edge_type: Optional[str] = None,
        max_hops: int = 1
    ) -> List[GraphNode]:
        """
        Get neighboring nodes
        
        Args:
            node_id: Source node ID
            edge_type: Filter by edge type (None = all types)
            max_hops: Maximum graph distance
            
        Returns:
            List of neighboring nodes
        """
        if node_id not in self.graph:
            return []
        
        neighbors = []
        
        if max_hops == 1:
            # Direct neighbors only
            for neighbor in self.graph.neighbors(node_id):
                if edge_type is None:
                    neighbors.append(self.nodes[neighbor])
                else:
                    edge_data = self.graph.get_edge_data(node_id, neighbor)
                    if edge_data and edge_data.get('edge_type') == edge_type:
                        neighbors.append(self.nodes[neighbor])
        else:
            # Multi-hop BFS
            visited = set()
            queue = [(node_id, 0)]
            
            while queue:
                current_id, depth = queue.pop(0)
                
                if depth >= max_hops or current_id in visited:
                    continue
                
                visited.add(current_id)
                
                for neighbor in self.graph.neighbors(current_id):
                    if neighbor not in visited:
                        edge_data = self.graph.get_edge_data(current_id, neighbor)
                        
                        if edge_type is None or edge_data.get('edge_type') == edge_type:
                            neighbors.append(self.nodes[neighbor])
                            queue.append((neighbor, depth + 1))
        
        return neighbors
    
    def find_evidence_chain(
        self,
        text_node_id: str,
        target_type: str = 'figure'
    ) -> List[List[GraphNode]]:
        """
        Find all paths from a text node to supporting evidence (figures/tables)
        
        This is the core "Instant Jump" feature:
        Text mention → Evidence (via shortest path in graph)
        
        Args:
            text_node_id: Source text node
            target_type: Target node type (figure, table, equation)
            
        Returns:
            List of paths (each path is a list of nodes)
        """
        if text_node_id not in self.graph:
            return []
        
        evidence_paths = []
        
        # Find all nodes of target type
        target_nodes = [
            nid for nid, node in self.nodes.items()
            if node.node_type == target_type
        ]
        
        # Find shortest path to each target
        for target_id in target_nodes:
            try:
                path = nx.shortest_path(self.graph, text_node_id, target_id)
                evidence_paths.append([self.nodes[nid] for nid in path])
            except nx.NetworkXNoPath:
                continue
        
        return evidence_paths
    
    def export_for_ultrarag(self, output_path: Path):
        """
        Export graph in UltraRAG-compatible format
        
        This allows AgentCPM-Report to use the graph for retrieval
        """
        export_data = {
            'nodes': [
                {
                    'id': node.node_id,
                    'type': node.node_type,
                    'content': node.content,
                    'metadata': node.metadata
                }
                for node in self.nodes.values()
            ],
            'edges': [
                {
                    'source': edge.source_id,
                    'target': edge.target_id,
                    'type': edge.edge_type,
                    'weight': edge.weight
                }
                for edge in self.edges
            ]
        }
        
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w') as f:
            json.dump(export_data, f, indent=2)
        
        logger.info(f"Exported semantic graph to: {output_path}")
    
    def get_context_for_synthesis(
        self,
        query_text: str,
        retrieved_chunks: List[Dict[str, Any]],
        max_context_nodes: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Enhance retrieved chunks with graph context
        
        For each retrieved chunk:
        1. Find its node in the graph
        2. Get neighboring nodes (parent section, child figures)
        3. Return enriched context
        
        This is what AgentCPM-Report will use for synthesis
        
        Args:
            query_text: User query
            retrieved_chunks: Initial retrieval results
            max_context_nodes: Max additional nodes per chunk
            
        Returns:
            Enriched chunks with graph context
        """
        enriched = []
        
        for chunk in retrieved_chunks:
            chunk_id = chunk.get('id', chunk.get('chunk_id'))
            
            if chunk_id not in self.nodes:
                # Fallback: use original chunk
                enriched.append(chunk)
                continue
            
            # Get graph context
            node = self.nodes[chunk_id]
            
            # Get parent (section/abstract)
            parents = [
                n for n in self.get_neighbors(chunk_id, edge_type='contains', max_hops=1)
                if n.node_type in ['section', 'abstract']
            ]
            
            # Get references (figures/tables mentioned)
            references = self.get_neighbors(chunk_id, edge_type='references', max_hops=1)
            
            # Build enriched context
            enhanced_chunk = {
                **chunk,
                'graph_context': {
                    'parent_section': parents[0].content if parents else None,
                    'referenced_figures': [
                        {'id': ref.node_id, 'content': ref.content}
                        for ref in references if ref.node_type == 'figure'
                    ][:3],
                    'referenced_tables': [
                        {'id': ref.node_id, 'content': ref.content}
                        for ref in references if ref.node_type == 'table'
                    ][:3]
                }
            }
            
            enriched.append(enhanced_chunk)
        
        return enriched[:max_context_nodes]

    def run_audit(self) -> Dict[str, Any]:
        """
        Autonomous Graph Audit
        Verifies logical consistency and detects missing evidence.
        """
        logger.info("🕵️ Starting Autonomous Graph Audit...")
        report = {
            "total_nodes": len(self.nodes),
            "total_edges": len(self.edges),
            "orphaned_nodes": [],
            "broken_references": [],
            "high_signal_gaps": []
        }
        
        # 1. Detect Broken References (Mentioned but no content)
        for node_id, node in self.nodes.items():
            # If node is a reference type but has no metadata/source
            if node.node_type in ('figure', 'table', 'equation') and not node.metadata.get('extracted_path'):
                # Check if anyone references it
                referencers = list(self.graph.predecessors(node_id))
                if referencers:
                    report["broken_references"].append({
                        "id": node_id,
                        "type": node.node_type,
                        "mentioned_in": referencers
                    })
        
        # 2. Identify High-Signal Gaps (Density Audit)
        # Sections with too many references but no visual evidence
        for node_id, node in self.nodes.items():
            if node.node_type == 'section':
                descendants = nx.descendants(self.graph, node_id)
                visual_count = sum(1 for d in descendants if self.nodes[d].node_type in ('figure', 'table'))
                if visual_count == 0 and len(node.content) > 1000:
                    report["high_signal_gaps"].append({
                        "section": node.node_id,
                        "reason": "Dense section with zero visual context"
                    })
                    
        return report

    def get_gap_search_triggers(self, audit_report: Dict[str, Any]) -> List[str]:
        """
        Converts audit findings into actionable research queries.
        """
        triggers = []
        for gap in audit_report["broken_references"]:
            triggers.append(f"Visual details for {gap['id']}")
        for gap in audit_report["high_signal_gaps"]:
            triggers.append(f"Diagrams or tables explaining {gap['section']}")
        return triggers
