"""
Knowledge Graph Agent - Citation Network and Paper Connections

Builds and analyzes citation networks to:
- Create citation graphs (this paper cites / cited by)
- Discover research lineage (foundational → current → future)
- Find papers that build on or challenge the current paper
- Visualize paper connections as graph data
"""

import logging
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set
from enum import Enum

from .base import BaseAgent, AgentResponse
from ..models import Paper
from ..tools.semantic_scholar import SemanticScholarTool, PaperInfo

logger = logging.getLogger(__name__)


class RelationshipType(Enum):
    """Types of paper relationships in the graph"""
    CITES = "cites"             # This paper cites another
    CITED_BY = "cited_by"       # This paper is cited by another
    EXTENDS = "extends"         # Another paper extends this work
    CHALLENGES = "challenges"    # Another paper challenges/critiques this
    RELATED = "related"         # Semantically related topic
    SAME_AUTHOR = "same_author" # Same author(s)
    FOUNDATIONAL = "foundational" # Foundational for this field


@dataclass
class GraphNode:
    """A node in the citation graph (represents a paper)"""
    paper_id: str
    title: str
    authors: List[str]
    year: Optional[int]
    abstract: str = ""
    citation_count: int = 0
    url: str = ""
    is_current_paper: bool = False
    node_type: str = "paper"  # "paper", "foundational", "recent"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.paper_id,
            "title": self.title,
            "authors": self.authors[:3],  # Limit for display
            "year": self.year,
            "abstract": self.abstract[:200] if self.abstract else "",
            "citation_count": self.citation_count,
            "url": self.url,
            "is_current_paper": self.is_current_paper,
            "node_type": self.node_type
        }


@dataclass
class GraphEdge:
    """An edge in the citation graph (represents a relationship)"""
    source_id: str
    target_id: str
    relationship: RelationshipType
    weight: float = 1.0
    context: str = ""  # Why this relationship exists
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source_id,
            "target": self.target_id,
            "relationship": self.relationship.value,
            "weight": self.weight,
            "context": self.context[:100] if self.context else ""
        }


@dataclass
class CitationGraph:
    """Complete citation graph for a paper"""
    center_paper_id: str
    center_paper_title: str
    nodes: List[GraphNode]
    edges: List[GraphEdge]
    foundational_papers: List[str]  # IDs of foundational works
    future_directions: List[str]  # IDs of papers building on this
    total_citations: int
    total_references: int
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "center_paper": {
                "id": self.center_paper_id,
                "title": self.center_paper_title
            },
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
            "foundational_papers": self.foundational_papers,
            "future_directions": self.future_directions,
            "stats": {
                "total_nodes": len(self.nodes),
                "total_edges": len(self.edges),
                "total_citations": self.total_citations,
                "total_references": self.total_references
            }
        }
    
    def to_mermaid(self) -> str:
        """Convert graph to Mermaid.js flowchart for visualization"""
        lines = ["graph LR"]
        
        # Define node styles
        lines.append("    classDef current fill:#6366f1,color:#fff")
        lines.append("    classDef foundational fill:#10b981,color:#fff")
        lines.append("    classDef future fill:#f59e0b,color:#fff")
        lines.append("    classDef related fill:#3b82f6,color:#fff")
        lines.append("")
        
        # Add nodes
        node_ids = {}
        for i, node in enumerate(self.nodes[:20]):  # Limit nodes for readability
            safe_id = f"N{i}"
            node_ids[node.paper_id] = safe_id
            
            # Truncate title for display
            short_title = node.title[:30] + "..." if len(node.title) > 30 else node.title
            short_title = short_title.replace('"', "'").replace("[", "(").replace("]", ")")
            
            year_str = f" ({node.year})" if node.year else ""
            lines.append(f'    {safe_id}["{short_title}{year_str}"]')
        
        lines.append("")
        
        # Add edges
        for edge in self.edges[:30]:  # Limit edges
            source_id = node_ids.get(edge.source_id)
            target_id = node_ids.get(edge.target_id)
            
            if source_id and target_id:
                arrow = "-->"
                if edge.relationship == RelationshipType.CITED_BY:
                    arrow = "<--"
                elif edge.relationship == RelationshipType.RELATED:
                    arrow = "---"
                
                lines.append(f"    {source_id} {arrow} {target_id}")
        
        lines.append("")
        
        # Apply styles
        for node in self.nodes[:20]:
            node_id = node_ids.get(node.paper_id)
            if node_id:
                if node.is_current_paper:
                    lines.append(f"    class {node_id} current")
                elif node.paper_id in self.foundational_papers:
                    lines.append(f"    class {node_id} foundational")
                elif node.paper_id in self.future_directions:
                    lines.append(f"    class {node_id} future")
                else:
                    lines.append(f"    class {node_id} related")
        
        return "\n".join(lines)


@dataclass
class ResearchLineage:
    """Research lineage from foundational to future work"""
    foundational_works: List[Dict[str, Any]]
    current_paper: Dict[str, Any]
    building_upon: List[Dict[str, Any]]
    challenging_works: List[Dict[str, Any]]
    related_directions: List[Dict[str, Any]]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "foundational_works": self.foundational_works,
            "current_paper": self.current_paper,
            "building_upon": self.building_upon,
            "challenging_works": self.challenging_works,
            "related_directions": self.related_directions
        }


class KnowledgeGraphAgent(BaseAgent):
    """
    Agent for building citation graphs and discovering paper connections.
    
    Features:
    - Build citation network (cites/cited-by relationships)
    - Discover research lineage (foundational → current → future)
    - Find papers that extend or challenge the research
    - Generate graph visualization data
    
    Uses Semantic Scholar API for citation data.
    """
    
    def __init__(self):
        super().__init__(name="KnowledgeGraphAgent")
        self.semantic_scholar = SemanticScholarTool()
    
    def process(
        self,
        paper: Paper,
        depth: int = 1,
        max_citations: int = 20,
        max_references: int = 20
    ) -> AgentResponse:
        """
        Build a citation graph for a paper.
        
        Args:
            paper: Paper object with metadata
            depth: How many levels to traverse (1 = direct, 2 = 2-hop)
            max_citations: Max citing papers to include
            max_references: Max references to include
            
        Returns:
            AgentResponse with CitationGraph
        """
        logger.info(f"Building knowledge graph for: {paper.title}")
        
        try:
            # Find the paper in Semantic Scholar
            s2_paper = self._find_paper_in_s2(paper)
            
            if not s2_paper:
                return AgentResponse(
                    content="Could not find paper in Semantic Scholar to build citation graph.",
                    metadata={"paper_id": paper.id},
                    sources=[],
                    confidence=0.3
                )
            
            # Build the graph
            graph = self._build_graph(
                paper, s2_paper,
                depth=depth,
                max_citations=max_citations,
                max_references=max_references
            )
            
            # Generate Mermaid visualization
            mermaid_code = graph.to_mermaid()
            
            return AgentResponse(
                content=f"Built citation graph with {len(graph.nodes)} papers and {len(graph.edges)} connections.",
                metadata={
                    **graph.to_dict(),
                    "mermaid_diagram": mermaid_code
                },
                sources=["Semantic Scholar API"],
                confidence=0.85
            )
            
        except Exception as e:
            logger.error(f"Knowledge graph building failed: {e}")
            return AgentResponse(
                content=f"Failed to build knowledge graph: {str(e)}",
                metadata={"paper_id": paper.id, "error": str(e)},
                sources=[],
                confidence=0.0
            )
    
    def _find_paper_in_s2(self, paper: Paper) -> Optional[PaperInfo]:
        """Find the paper in Semantic Scholar"""
        # Try by arXiv ID first
        if hasattr(paper, 'arxiv_id') and paper.arxiv_id:
            result = self.semantic_scholar.get_paper(f"arXiv:{paper.arxiv_id}")
            if result:
                return result
        
        # Try by DOI
        if hasattr(paper, 'doi') and paper.doi:
            result = self.semantic_scholar.get_paper(paper.doi)
            if result:
                return result
        
        # Search by title
        if paper.title:
            results = self.semantic_scholar.search_papers(paper.title, limit=3)
            if results:
                # Find best match
                for r in results:
                    if self._title_similarity(r.title, paper.title) > 0.8:
                        return r
                return results[0]
        
        return None
    
    def _title_similarity(self, title1: str, title2: str) -> float:
        """Simple title similarity check"""
        t1 = set(title1.lower().split())
        t2 = set(title2.lower().split())
        
        if not t1 or not t2:
            return 0.0
        
        intersection = len(t1 & t2)
        union = len(t1 | t2)
        
        return intersection / union if union > 0 else 0.0
    
    def _build_graph(
        self,
        paper: Paper,
        s2_paper: PaperInfo,
        depth: int,
        max_citations: int,
        max_references: int
    ) -> CitationGraph:
        """Build the citation graph"""
        nodes: Dict[str, GraphNode] = {}
        edges: List[GraphEdge] = []
        foundational_ids: List[str] = []
        future_ids: List[str] = []
        
        # Add center node
        center_node = GraphNode(
            paper_id=s2_paper.paper_id,
            title=s2_paper.title,
            authors=s2_paper.authors,
            year=s2_paper.year,
            abstract=s2_paper.abstract or "",
            citation_count=s2_paper.citation_count,
            url=s2_paper.url or "",
            is_current_paper=True,
            node_type="current"
        )
        nodes[s2_paper.paper_id] = center_node
        
        # Get citations (papers that cite this paper)
        citing_papers = self.semantic_scholar.get_citations(s2_paper.paper_id, limit=max_citations)
        
        for citing in citing_papers:
            node = GraphNode(
                paper_id=citing.paper_id,
                title=citing.title,
                authors=citing.authors,
                year=citing.year,
                abstract=citing.abstract or "",
                citation_count=citing.citation_count,
                url=citing.url or "",
                node_type="future"
            )
            nodes[citing.paper_id] = node
            future_ids.append(citing.paper_id)
            
            edges.append(GraphEdge(
                source_id=citing.paper_id,
                target_id=s2_paper.paper_id,
                relationship=RelationshipType.CITED_BY,
                weight=1.0
            ))
        
        # Get references (papers this paper cites)
        references = self.semantic_scholar.get_references(s2_paper.paper_id, limit=max_references)
        
        for ref in references:
            # Determine if this is foundational (older, highly cited)
            is_foundational = (
                ref.year and s2_paper.year and
                (s2_paper.year - ref.year) >= 5 and
                ref.citation_count > 100
            )
            
            node = GraphNode(
                paper_id=ref.paper_id,
                title=ref.title,
                authors=ref.authors,
                year=ref.year,
                abstract=ref.abstract or "",
                citation_count=ref.citation_count,
                url=ref.url or "",
                node_type="foundational" if is_foundational else "reference"
            )
            nodes[ref.paper_id] = node
            
            if is_foundational:
                foundational_ids.append(ref.paper_id)
            
            edges.append(GraphEdge(
                source_id=s2_paper.paper_id,
                target_id=ref.paper_id,
                relationship=RelationshipType.CITES
            ))
        
        # Get related papers
        related = self.semantic_scholar.get_recommendations(s2_paper.paper_id, limit=10)
        
        for rel in related:
            if rel.paper_id not in nodes:
                node = GraphNode(
                    paper_id=rel.paper_id,
                    title=rel.title,
                    authors=rel.authors,
                    year=rel.year,
                    abstract=rel.abstract or "",
                    citation_count=rel.citation_count,
                    url=rel.url or "",
                    node_type="related"
                )
                nodes[rel.paper_id] = node
                
                edges.append(GraphEdge(
                    source_id=s2_paper.paper_id,
                    target_id=rel.paper_id,
                    relationship=RelationshipType.RELATED,
                    weight=0.5
                ))
        
        return CitationGraph(
            center_paper_id=s2_paper.paper_id,
            center_paper_title=s2_paper.title,
            nodes=list(nodes.values()),
            edges=edges,
            foundational_papers=foundational_ids,
            future_directions=future_ids,
            total_citations=len(citing_papers),
            total_references=len(references)
        )
    
    def get_research_lineage(self, paper: Paper) -> ResearchLineage:
        """
        Trace the research lineage for a paper.
        
        Returns:
            ResearchLineage with foundational works, current paper, and future directions
        """
        s2_paper = self._find_paper_in_s2(paper)
        
        if not s2_paper:
            return ResearchLineage(
                foundational_works=[],
                current_paper={"title": paper.title, "id": paper.id},
                building_upon=[],
                challenging_works=[],
                related_directions=[]
            )
        
        # Get references and identify foundational works
        references = self.semantic_scholar.get_references(s2_paper.paper_id, limit=30)
        
        foundational = []
        for ref in references:
            if ref.year and s2_paper.year and (s2_paper.year - ref.year) >= 3:
                if ref.citation_count > 50:
                    foundational.append({
                        "id": ref.paper_id,
                        "title": ref.title,
                        "year": ref.year,
                        "citations": ref.citation_count,
                        "authors": ref.authors[:3]
                    })
        
        # Sort by citations and take top 10
        foundational = sorted(foundational, key=lambda x: x["citations"], reverse=True)[:10]
        
        # Get citing papers
        citing = self.semantic_scholar.get_citations(s2_paper.paper_id, limit=20)
        
        building_upon = []
        for cite in citing:
            building_upon.append({
                "id": cite.paper_id,
                "title": cite.title,
                "year": cite.year,
                "citations": cite.citation_count,
                "authors": cite.authors[:3]
            })
        
        # Get related papers for future directions
        related = self.semantic_scholar.get_recommendations(s2_paper.paper_id, limit=10)
        
        related_directions = []
        for rel in related:
            related_directions.append({
                "id": rel.paper_id,
                "title": rel.title,
                "year": rel.year,
                "citations": rel.citation_count
            })
        
        return ResearchLineage(
            foundational_works=foundational,
            current_paper={
                "id": s2_paper.paper_id,
                "title": s2_paper.title,
                "year": s2_paper.year,
                "citations": s2_paper.citation_count
            },
            building_upon=building_upon,
            challenging_works=[],  # Would need deeper analysis
            related_directions=related_directions
        )
    
    def find_related_work(
        self,
        paper: Paper,
        relationship_type: str = "all"
    ) -> List[Dict[str, Any]]:
        """
        Find papers related to the given paper.
        
        Args:
            paper: Paper object
            relationship_type: "extends", "challenges", "related", or "all"
            
        Returns:
            List of related paper dicts
        """
        s2_paper = self._find_paper_in_s2(paper)
        
        if not s2_paper:
            return []
        
        results = []
        
        if relationship_type in ["extends", "all"]:
            # Papers that cite this work are potentially extending it
            citing = self.semantic_scholar.get_citations(s2_paper.paper_id, limit=15)
            for cite in citing:
                results.append({
                    "id": cite.paper_id,
                    "title": cite.title,
                    "year": cite.year,
                    "relationship": "extends",
                    "url": cite.url
                })
        
        if relationship_type in ["related", "all"]:
            related = self.semantic_scholar.get_recommendations(s2_paper.paper_id, limit=10)
            for rel in related:
                results.append({
                    "id": rel.paper_id,
                    "title": rel.title,
                    "year": rel.year,
                    "relationship": "related",
                    "url": rel.url
                })
        
        return results
    
    def find_challenging_papers(
        self,
        paper: Paper,
        max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Find papers that challenge, critique, or contradict the given paper.
        
        Uses citation context analysis to identify:
        - Papers that cite with critical sentiment
        - Papers offering alternative approaches
        - Papers reporting contradicting results
        
        Args:
            paper: Paper object
            max_results: Maximum papers to return
            
        Returns:
            List of challenging papers with context
        """
        # Keywords indicating challenging/critical citations
        CHALLENGE_KEYWORDS = [
            "however", "contrary", "contradict", "dispute", "challenge",
            "oppose", "disagree", "refute", "critique", "limitation",
            "fails", "failed", "weakness", "drawback", "flaw",
            "alternative", "instead", "unlike", "different approach",
            "outperform", "better than", "improve upon", "overcomes"
        ]
        
        s2_paper = self._find_paper_in_s2(paper)
        
        if not s2_paper:
            return []
        
        # Get citing papers
        citing_papers = self.semantic_scholar.get_citations(
            s2_paper.paper_id, 
            limit=50  # Get more to filter
        )
        
        challenging = []
        
        for cite in citing_papers:
            # Analyze abstract for challenging sentiment
            abstract_lower = (cite.abstract or "").lower()
            title_lower = cite.title.lower()
            
            # Check for challenge keywords
            challenge_score = 0
            matched_keywords = []
            
            for keyword in CHALLENGE_KEYWORDS:
                if keyword in abstract_lower or keyword in title_lower:
                    challenge_score += 1
                    matched_keywords.append(keyword)
            
            # Check for alternative approach indicators
            is_alternative = any(kw in abstract_lower for kw in [
                "we propose", "our approach", "novel method",
                "different from", "alternative to"
            ])
            if is_alternative:
                challenge_score += 0.5
            
            # Check for performance comparison
            has_comparison = any(kw in abstract_lower for kw in [
                "compared to", "outperforms", "better than",
                "more accurate", "faster than"
            ])
            if has_comparison:
                challenge_score += 0.5
            
            if challenge_score >= 1:
                # Determine challenge type
                if any(kw in matched_keywords for kw in ["contradict", "refute", "dispute"]):
                    challenge_type = "contradiction"
                elif any(kw in matched_keywords for kw in ["alternative", "instead", "different"]):
                    challenge_type = "alternative_approach"
                elif any(kw in matched_keywords for kw in ["limitation", "weakness", "flaw"]):
                    challenge_type = "critique"
                elif any(kw in matched_keywords for kw in ["outperform", "better", "improve"]):
                    challenge_type = "improvement"
                else:
                    challenge_type = "general_challenge"
                
                challenging.append({
                    "id": cite.paper_id,
                    "title": cite.title,
                    "authors": cite.authors[:3],
                    "year": cite.year,
                    "citations": cite.citation_count,
                    "url": cite.url,
                    "challenge_type": challenge_type,
                    "challenge_score": challenge_score,
                    "matched_keywords": matched_keywords[:5],
                    "abstract_snippet": abstract_lower[:300] if abstract_lower else ""
                })
        
        # Sort by challenge score and return top results
        challenging = sorted(
            challenging, 
            key=lambda x: (x["challenge_score"], x["citations"]), 
            reverse=True
        )
        
        return challenging[:max_results]
    
    def get_full_lineage_with_challenges(self, paper: Paper) -> Dict[str, Any]:
        """
        Get complete research lineage including challenging works.
        
        Returns:
            Dict with foundational, current, building, and challenging sections
        """
        lineage = self.get_research_lineage(paper)
        challenges = self.find_challenging_papers(paper, max_results=5)
        
        return {
            "foundational_works": lineage.foundational_works,
            "current_paper": lineage.current_paper,
            "building_upon": lineage.building_upon,
            "challenging_works": challenges,
            "related_directions": lineage.related_directions,
            "summary": {
                "total_foundational": len(lineage.foundational_works),
                "total_building_upon": len(lineage.building_upon),
                "total_challenging": len(challenges),
                "total_related": len(lineage.related_directions)
            }
        }

