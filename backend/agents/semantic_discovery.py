"""
Semantic Discovery Agent - Paper Similarity and Research Trends

Advanced paper discovery using semantic understanding:
- Find similar papers using embedding similarity
- Papers solving same problem with different approaches
- Papers from same authors
- Research trend analysis
"""

import logging
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum
from collections import Counter
from datetime import datetime
import re

from .base import BaseAgent, AgentResponse
from ..models import Paper
from ..vector_database import VectorStore
from ..tools.semantic_scholar import SemanticScholarTool, PaperInfo

logger = logging.getLogger(__name__)


class SimilarityType(Enum):
    """Types of paper similarity"""
    SEMANTIC = "semantic"           # Embedding-based similarity
    PROBLEM_FOCUSED = "problem"     # Same problem, different solution
    METHODOLOGY = "methodology"     # Similar methods used
    TOPIC = "topic"                 # Same research area


@dataclass
class SimilarPaper:
    """A paper similar to the query paper"""
    paper_id: str
    title: str
    authors: List[str]
    year: Optional[int]
    abstract: str
    similarity_score: float
    similarity_type: SimilarityType
    why_similar: str
    url: str = ""
    citation_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "title": self.title,
            "authors": self.authors[:3],
            "year": self.year,
            "abstract": self.abstract[:300] if self.abstract else "",
            "similarity_score": self.similarity_score,
            "similarity_type": self.similarity_type.value,
            "why_similar": self.why_similar,
            "url": self.url,
            "citation_count": self.citation_count
        }


@dataclass
class AuthorProfile:
    """Profile of a paper author"""
    name: str
    author_id: str
    paper_count: int
    citation_count: int
    h_index: int
    papers: List[Dict[str, Any]]
    affiliations: List[str]
    research_areas: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "author_id": self.author_id,
            "paper_count": self.paper_count,
            "citation_count": self.citation_count,
            "h_index": self.h_index,
            "papers": self.papers[:10],
            "affiliations": self.affiliations,
            "research_areas": self.research_areas
        }


@dataclass
class ResearchTrend:
    """A research trend in a field"""
    topic: str
    growth_rate: float  # Percentage growth
    paper_count: int
    avg_citations: float
    top_papers: List[Dict[str, Any]]
    key_authors: List[str]
    emerging: bool
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "topic": self.topic,
            "growth_rate": self.growth_rate,
            "paper_count": self.paper_count,
            "avg_citations": self.avg_citations,
            "top_papers": self.top_papers[:5],
            "key_authors": self.key_authors[:5],
            "emerging": self.emerging
        }


@dataclass
class TrendAnalysis:
    """Complete trend analysis for a research field"""
    query_topic: str
    trends: List[ResearchTrend]
    hot_topics: List[str]
    declining_topics: List[str]
    paper_volume_by_year: Dict[int, int]
    top_venues: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "query_topic": self.query_topic,
            "trends": [t.to_dict() for t in self.trends],
            "hot_topics": self.hot_topics,
            "declining_topics": self.declining_topics,
            "paper_volume_by_year": self.paper_volume_by_year,
            "top_venues": self.top_venues
        }


class SemanticDiscoveryAgent(BaseAgent):
    """
    Agent for semantic paper discovery and research trend analysis.
    
    Features:
    - Find similar papers using embedding similarity
    - Discover papers solving the same problem differently
    - Find papers from same authors
    - Analyze research trends in a field
    
    Uses VectorStore for embeddings and Semantic Scholar for metadata.
    """
    
    def __init__(self, vector_store: Optional[VectorStore] = None):
        super().__init__(name="SemanticDiscoveryAgent")
        self.vector_store = vector_store or VectorStore()
        self.semantic_scholar = SemanticScholarTool()
    
    def find_similar_papers(
        self,
        paper: Paper,
        similarity_type: SimilarityType = SimilarityType.SEMANTIC,
        limit: int = 10
    ) -> List[SimilarPaper]:
        """
        Find papers similar to the given paper.
        
        Args:
            paper: Paper to find similar papers for
            similarity_type: Type of similarity to use
            limit: Maximum papers to return
            
        Returns:
            List of similar papers with scores
        """
        similar_papers = []
        
        if similarity_type == SimilarityType.SEMANTIC:
            # Use embedding similarity from vector store
            similar_papers = self._find_by_embedding(paper, limit)
        elif similarity_type == SimilarityType.PROBLEM_FOCUSED:
            similar_papers = self._find_alternative_solutions(paper, limit)
        elif similarity_type == SimilarityType.METHODOLOGY:
            similar_papers = self._find_by_methodology(paper, limit)
        elif similarity_type == SimilarityType.TOPIC:
            similar_papers = self._find_by_topic(paper, limit)
        
        return similar_papers
    
    def _find_by_embedding(self, paper: Paper, limit: int) -> List[SimilarPaper]:
        """Find similar papers using embedding similarity"""
        results = []
        
        # First try vector store for local papers
        query = f"{paper.title}. {paper.abstract or ''}"
        local_results = self.vector_store.search_similar_papers(
            query=query,
            paper_id=paper.id,
            top_k=limit
        )
        
        for result in local_results:
            results.append(SimilarPaper(
                paper_id=result.get("paper_id", ""),
                title=result.get("title", ""),
                authors=result.get("authors", []),
                year=result.get("year"),
                abstract=result.get("abstract", ""),
                similarity_score=result.get("score", 0.0),
                similarity_type=SimilarityType.SEMANTIC,
                why_similar="High semantic similarity in content"
            ))
        
        # Also search Semantic Scholar for external papers
        s2_results = self.semantic_scholar.search_papers(paper.title, limit=limit)
        
        for s2_paper in s2_results:
            if s2_paper.paper_id not in [r.paper_id for r in results]:
                results.append(SimilarPaper(
                    paper_id=s2_paper.paper_id,
                    title=s2_paper.title,
                    authors=s2_paper.authors,
                    year=s2_paper.year,
                    abstract=s2_paper.abstract or "",
                    similarity_score=0.7,  # Estimated
                    similarity_type=SimilarityType.SEMANTIC,
                    why_similar="Similar topic and keywords",
                    url=s2_paper.url or "",
                    citation_count=s2_paper.citation_count
                ))
        
        # Get recommendations from Semantic Scholar
        s2_paper = self._find_paper_in_s2(paper)
        if s2_paper:
            recommendations = self.semantic_scholar.get_recommendations(s2_paper.paper_id, limit=limit)
            for rec in recommendations:
                if rec.paper_id not in [r.paper_id for r in results]:
                    results.append(SimilarPaper(
                        paper_id=rec.paper_id,
                        title=rec.title,
                        authors=rec.authors,
                        year=rec.year,
                        abstract=rec.abstract or "",
                        similarity_score=0.8,
                        similarity_type=SimilarityType.SEMANTIC,
                        why_similar="Recommended by Semantic Scholar",
                        url=rec.url or "",
                        citation_count=rec.citation_count
                    ))
        
        return results[:limit]
    
    def _find_alternative_solutions(self, paper: Paper, limit: int) -> List[SimilarPaper]:
        """Find papers that solve the same problem differently"""
        results = []
        
        # Extract problem keywords from title/abstract
        problem_keywords = self._extract_problem_keywords(paper)
        
        if not problem_keywords:
            return results
        
        # Search for papers with similar problem but different approach
        query = " ".join(problem_keywords)
        s2_results = self.semantic_scholar.search_papers(query, limit=limit * 2)
        
        for s2_paper in s2_results:
            # Skip if same paper
            if self._is_same_paper(paper, s2_paper):
                continue
            
            # Check if it's solving same problem
            if self._has_similar_problem(paper, s2_paper):
                approach_diff = self._analyze_approach_difference(paper, s2_paper)
                results.append(SimilarPaper(
                    paper_id=s2_paper.paper_id,
                    title=s2_paper.title,
                    authors=s2_paper.authors,
                    year=s2_paper.year,
                    abstract=s2_paper.abstract or "",
                    similarity_score=0.75,
                    similarity_type=SimilarityType.PROBLEM_FOCUSED,
                    why_similar=approach_diff or "Different approach to same problem",
                    url=s2_paper.url or "",
                    citation_count=s2_paper.citation_count
                ))
        
        return results[:limit]
    
    def _find_by_methodology(self, paper: Paper, limit: int) -> List[SimilarPaper]:
        """Find papers using similar methodology"""
        results = []
        
        # Extract methodology keywords
        method_keywords = self._extract_methodology_keywords(paper)
        
        if method_keywords:
            query = " ".join(method_keywords)
            s2_results = self.semantic_scholar.search_papers(query, limit=limit)
            
            for s2_paper in s2_results:
                if not self._is_same_paper(paper, s2_paper):
                    results.append(SimilarPaper(
                        paper_id=s2_paper.paper_id,
                        title=s2_paper.title,
                        authors=s2_paper.authors,
                        year=s2_paper.year,
                        abstract=s2_paper.abstract or "",
                        similarity_score=0.7,
                        similarity_type=SimilarityType.METHODOLOGY,
                        why_similar=f"Uses similar methods: {', '.join(method_keywords[:3])}",
                        url=s2_paper.url or "",
                        citation_count=s2_paper.citation_count
                    ))
        
        return results[:limit]
    
    def _find_by_topic(self, paper: Paper, limit: int) -> List[SimilarPaper]:
        """Find papers in the same topic/field"""
        results = []
        
        # Use title keywords
        keywords = self._extract_topic_keywords(paper)
        
        if keywords:
            query = " ".join(keywords[:5])
            s2_results = self.semantic_scholar.search_papers(query, limit=limit)
            
            for s2_paper in s2_results:
                if not self._is_same_paper(paper, s2_paper):
                    results.append(SimilarPaper(
                        paper_id=s2_paper.paper_id,
                        title=s2_paper.title,
                        authors=s2_paper.authors,
                        year=s2_paper.year,
                        abstract=s2_paper.abstract or "",
                        similarity_score=0.65,
                        similarity_type=SimilarityType.TOPIC,
                        why_similar=f"Same research area: {', '.join(keywords[:2])}",
                        url=s2_paper.url or "",
                        citation_count=s2_paper.citation_count
                    ))
        
        return results[:limit]
    
    def find_author_papers(
        self,
        paper: Paper,
        author_name: Optional[str] = None
    ) -> List[AuthorProfile]:
        """
        Find other papers by the same authors.
        
        Args:
            paper: Paper to get authors from
            author_name: Specific author to search (optional)
            
        Returns:
            List of author profiles with their papers
        """
        profiles = []
        
        authors_to_search = [author_name] if author_name else paper.authors[:3]
        
        for author in authors_to_search:
            if not author:
                continue
            
            # Search for author in Semantic Scholar
            author_papers = self.semantic_scholar.search_papers(
                f'author:"{author}"',
                limit=20
            )
            
            if author_papers:
                # Compute stats
                total_citations = sum(p.citation_count for p in author_papers)
                
                papers_list = [
                    {
                        "id": p.paper_id,
                        "title": p.title,
                        "year": p.year,
                        "citations": p.citation_count
                    }
                    for p in author_papers
                ]
                
                # Extract research areas from paper titles
                all_words = []
                for p in author_papers:
                    all_words.extend(p.title.lower().split())
                word_counts = Counter(all_words)
                research_areas = [
                    word for word, count in word_counts.most_common(20)
                    if len(word) > 4 and word not in ['using', 'based', 'learning', 'neural', 'network']
                ][:5]
                
                # Compute h-index approximation
                citations = sorted([p.citation_count for p in author_papers], reverse=True)
                h_index = 0
                for i, c in enumerate(citations, 1):
                    if c >= i:
                        h_index = i
                    else:
                        break
                
                profiles.append(AuthorProfile(
                    name=author,
                    author_id="",
                    paper_count=len(author_papers),
                    citation_count=total_citations,
                    h_index=h_index,
                    papers=papers_list,
                    affiliations=[],
                    research_areas=research_areas
                ))
        
        return profiles
    
    def analyze_research_trends(
        self,
        topic: str,
        years_back: int = 5
    ) -> TrendAnalysis:
        """
        Analyze research trends for a topic.
        
        Args:
            topic: Research topic to analyze
            years_back: Number of years to look back
            
        Returns:
            TrendAnalysis with hot topics, growth rates, etc.
        """
        current_year = datetime.now().year
        
        # Search for papers in this topic
        all_papers = self.semantic_scholar.search_papers(topic, limit=100)
        
        if not all_papers:
            return TrendAnalysis(
                query_topic=topic,
                trends=[],
                hot_topics=[],
                declining_topics=[],
                paper_volume_by_year={},
                top_venues=[]
            )
        
        # Compute paper volume by year
        paper_by_year: Dict[int, List[PaperInfo]] = {}
        for p in all_papers:
            if p.year and p.year >= current_year - years_back:
                if p.year not in paper_by_year:
                    paper_by_year[p.year] = []
                paper_by_year[p.year].append(p)
        
        volume_by_year = {year: len(papers) for year, papers in paper_by_year.items()}
        
        # Extract keywords to identify sub-trends
        all_keywords = []
        for p in all_papers:
            words = self._extract_topic_keywords_from_text(p.title + " " + (p.abstract or ""))
            all_keywords.extend(words)
        
        keyword_counts = Counter(all_keywords)
        top_keywords = keyword_counts.most_common(10)
        
        # Build trends from top keywords
        trends = []
        hot_topics = []
        declining_topics = []
        
        for keyword, count in top_keywords:
            # Get papers with this keyword
            keyword_papers = [p for p in all_papers if keyword.lower() in (p.title + " " + (p.abstract or "")).lower()]
            
            if not keyword_papers:
                continue
            
            # Calculate growth (recent years vs older)
            recent = len([p for p in keyword_papers if p.year and p.year >= current_year - 2])
            older = len([p for p in keyword_papers if p.year and p.year < current_year - 2])
            
            if older > 0:
                growth_rate = ((recent - older) / older) * 100
            else:
                growth_rate = 100.0 if recent > 0 else 0.0
            
            avg_citations = sum(p.citation_count for p in keyword_papers) / len(keyword_papers) if keyword_papers else 0
            
            is_emerging = growth_rate > 50 and recent >= 3
            is_declining = growth_rate < -30 and older >= 3
            
            if is_emerging:
                hot_topics.append(keyword)
            if is_declining:
                declining_topics.append(keyword)
            
            # Get top papers for this trend
            top_papers = sorted(keyword_papers, key=lambda p: p.citation_count, reverse=True)[:5]
            
            # Get key authors
            all_authors = []
            for p in keyword_papers:
                all_authors.extend(p.authors[:2])
            author_counts = Counter(all_authors)
            key_authors = [a for a, _ in author_counts.most_common(5)]
            
            trends.append(ResearchTrend(
                topic=keyword,
                growth_rate=growth_rate,
                paper_count=len(keyword_papers),
                avg_citations=avg_citations,
                top_papers=[{"title": p.title, "year": p.year, "citations": p.citation_count} for p in top_papers],
                key_authors=key_authors,
                emerging=is_emerging
            ))
        
        # Sort trends by growth rate
        trends.sort(key=lambda t: t.growth_rate, reverse=True)
        
        # Get top venues
        venue_counts = Counter(p.venue for p in all_papers if p.venue)
        top_venues = [v for v, _ in venue_counts.most_common(5)]
        
        return TrendAnalysis(
            query_topic=topic,
            trends=trends[:10],
            hot_topics=hot_topics[:5],
            declining_topics=declining_topics[:5],
            paper_volume_by_year=volume_by_year,
            top_venues=top_venues
        )
    
    def process(
        self,
        paper: Paper,
        discovery_type: str = "similar",
        limit: int = 10
    ) -> AgentResponse:
        """
        Process paper discovery request.
        
        Args:
            paper: Paper to find related papers for
            discovery_type: "similar", "alternative", "author", "trends"
            limit: Max results
            
        Returns:
            AgentResponse with discovered papers
        """
        logger.info(f"Semantic discovery for: {paper.title} (type: {discovery_type})")
        
        try:
            if discovery_type == "similar":
                results = self.find_similar_papers(paper, SimilarityType.SEMANTIC, limit)
                content = f"Found {len(results)} similar papers"
                metadata = {"similar_papers": [r.to_dict() for r in results]}
            
            elif discovery_type == "alternative":
                results = self.find_similar_papers(paper, SimilarityType.PROBLEM_FOCUSED, limit)
                content = f"Found {len(results)} alternative approaches"
                metadata = {"alternative_solutions": [r.to_dict() for r in results]}
            
            elif discovery_type == "author":
                profiles = self.find_author_papers(paper)
                content = f"Found papers from {len(profiles)} authors"
                metadata = {"author_profiles": [p.to_dict() for p in profiles]}
            
            elif discovery_type == "trends":
                # Use paper title as topic
                topic = " ".join(paper.title.split()[:5])
                trends = self.analyze_research_trends(topic)
                content = f"Analyzed trends for: {topic}"
                metadata = trends.to_dict()
            
            else:
                return AgentResponse(
                    content=f"Unknown discovery type: {discovery_type}",
                    metadata={},
                    sources=[],
                    confidence=0.0
                )
            
            return AgentResponse(
                content=content,
                metadata=metadata,
                sources=["Semantic Scholar", "Vector Store"],
                confidence=0.8
            )
            
        except Exception as e:
            logger.error(f"Semantic discovery failed: {e}")
            return AgentResponse(
                content=f"Discovery failed: {str(e)}",
                metadata={"error": str(e)},
                sources=[],
                confidence=0.0
            )
    
    # ===== Helper Methods =====
    
    def _find_paper_in_s2(self, paper: Paper) -> Optional[PaperInfo]:
        """Find paper in Semantic Scholar"""
        if hasattr(paper, 'arxiv_id') and paper.arxiv_id:
            result = self.semantic_scholar.get_paper(f"arXiv:{paper.arxiv_id}")
            if result:
                return result
        
        results = self.semantic_scholar.search_papers(paper.title, limit=3)
        return results[0] if results else None
    
    def _is_same_paper(self, paper: Paper, s2_paper: PaperInfo) -> bool:
        """Check if two papers are the same"""
        title_lower = paper.title.lower()
        s2_title_lower = s2_paper.title.lower()
        
        # Check for high title overlap
        words1 = set(title_lower.split())
        words2 = set(s2_title_lower.split())
        
        if not words1 or not words2:
            return False
        
        overlap = len(words1 & words2) / max(len(words1), len(words2))
        return overlap > 0.8
    
    def _extract_problem_keywords(self, paper: Paper) -> List[str]:
        """Extract problem-related keywords from paper"""
        text = f"{paper.title} {paper.abstract or ''}"
        
        # Problem indicators
        problem_patterns = [
            r'problem of (\w+)',
            r'challenge of (\w+)',
            r'task of (\w+)',
            r'for (\w+ \w+)',
        ]
        
        keywords = []
        for pattern in problem_patterns:
            matches = re.findall(pattern, text.lower())
            keywords.extend(matches if isinstance(matches[0], str) else [] if not matches else matches)
        
        # Also extract nouns from title
        title_words = [w for w in paper.title.split() if len(w) > 3]
        keywords.extend(title_words[:5])
        
        return list(set(keywords))[:10]
    
    def _extract_methodology_keywords(self, paper: Paper) -> List[str]:
        """Extract methodology-related keywords"""
        text = f"{paper.title} {paper.abstract or ''}"
        
        # Common ML/research methods
        methods = [
            'transformer', 'attention', 'convolution', 'cnn', 'rnn', 'lstm', 'gru',
            'reinforcement', 'supervised', 'unsupervised', 'self-supervised',
            'generative', 'discriminative', 'adversarial', 'contrastive',
            'regression', 'classification', 'clustering', 'embedding',
            'optimization', 'gradient', 'backpropagation',
            'pretrained', 'fine-tuning', 'transfer learning'
        ]
        
        found = [m for m in methods if m.lower() in text.lower()]
        return found
    
    def _extract_topic_keywords(self, paper: Paper) -> List[str]:
        """Extract topic keywords from paper"""
        return self._extract_topic_keywords_from_text(f"{paper.title} {paper.abstract or ''}")
    
    def _extract_topic_keywords_from_text(self, text: str) -> List[str]:
        """Extract topic keywords from text"""
        # Remove common words
        stopwords = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
            'of', 'with', 'by', 'from', 'up', 'about', 'into', 'through', 'during',
            'before', 'after', 'above', 'below', 'between', 'under', 'again',
            'further', 'then', 'once', 'here', 'there', 'when', 'where', 'why',
            'how', 'all', 'each', 'both', 'few', 'more', 'most', 'other', 'some',
            'such', 'only', 'own', 'same', 'than', 'too', 'very', 'can', 'will',
            'just', 'should', 'now', 'this', 'that', 'these', 'those', 'is', 'are',
            'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'having',
            'do', 'does', 'did', 'doing', 'we', 'our', 'paper', 'approach', 'method',
            'propose', 'present', 'show', 'using', 'based', 'new', 'novel'
        }
        
        words = re.findall(r'\b[a-z]+\b', text.lower())
        keywords = [w for w in words if w not in stopwords and len(w) > 3]
        
        # Get most common
        counts = Counter(keywords)
        return [w for w, _ in counts.most_common(15)]
    
    def _has_similar_problem(self, paper: Paper, s2_paper: PaperInfo) -> bool:
        """Check if two papers address similar problems"""
        keywords1 = set(self._extract_problem_keywords(paper))
        
        # Create a mock Paper for s2_paper
        keywords2 = set(self._extract_topic_keywords_from_text(
            f"{s2_paper.title} {s2_paper.abstract or ''}"
        ))
        
        # Check overlap
        overlap = len(keywords1 & keywords2)
        return overlap >= 2
    
    def _analyze_approach_difference(self, paper: Paper, s2_paper: PaperInfo) -> str:
        """Analyze how approaches differ"""
        methods1 = set(self._extract_methodology_keywords(paper))
        
        text2 = f"{s2_paper.title} {s2_paper.abstract or ''}"
        methods = [
            'transformer', 'attention', 'cnn', 'rnn', 'lstm', 'gru',
            'reinforcement', 'supervised', 'unsupervised', 'generative'
        ]
        methods2 = set(m for m in methods if m.lower() in text2.lower())
        
        diff = methods2 - methods1
        if diff:
            return f"Uses different methods: {', '.join(list(diff)[:3])}"
        
        return "Alternative approach to same problem"
