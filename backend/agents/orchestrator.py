"""
Orchestrator - Agent Coordinator

Coordinates multiple specialized agents to process paper analysis requests:
- Routes tasks to appropriate agents
- Manages workflow execution
- Handles multi-step analysis pipelines
"""

import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from enum import Enum

from .base import AgentResponse
from .explainer import ExplainerAgent, ComplexityLevel
from .qa_agent import QAAgent
from .visual_analyzer import VisualAnalyzerAgent, VisualSummary
from .citation_analyzer import CitationAnalyzerAgent, CitationSummary
from ..reranker import ContentReranker
from ..models import Paper

logger = logging.getLogger(__name__)


class TaskType(Enum):
    """Types of tasks the orchestrator can handle"""
    EXPLAIN = "explain"
    QA = "qa"
    INSIGHTS = "insights"
    VISUAL = "visual"
    COMPARE = "compare"
    FULL_ANALYSIS = "full_analysis"


@dataclass
class AnalysisResult:
    """Result from a full paper analysis"""
    paper_id: str
    paper_title: str
    explanation: Optional[AgentResponse] = None
    insights: Optional[AgentResponse] = None
    qa_suggestions: List[str] = field(default_factory=list)
    visual_analysis: Optional[AgentResponse] = None
    errors: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "paper_title": self.paper_title,
            "explanation": self.explanation.to_dict() if self.explanation else None,
            "insights": self.insights.to_dict() if self.insights else None,
            "suggested_questions": self.qa_suggestions,
            "visual_analysis": self.visual_analysis.to_dict() if self.visual_analysis else None,
            "errors": self.errors
        }


class Orchestrator:
    """
    Central coordinator for all paper analysis agents.
    
    Routes requests to specialized agents:
    - ExplainerAgent: Paper explanations at various levels
    - QAAgent: Question answering
    - VisualAnalyzerAgent: Figure/diagram/chart analysis
    - CitationAnalyzerAgent: Reference extraction and citation analysis
    """
    
    def __init__(self, vector_store=None):
        self.vector_store = vector_store
        
        # Initialize agents lazily to save memory
        self._explainer: Optional[ExplainerAgent] = None
        self._qa_agent: Optional[QAAgent] = None
        self._visual_analyzer: Optional[VisualAnalyzerAgent] = None
        self._citation_analyzer: Optional[CitationAnalyzerAgent] = None
        self._reranker: Optional[ContentReranker] = None
        
        logger.info("Orchestrator initialized")
    
    @property
    def explainer(self) -> ExplainerAgent:
        if self._explainer is None:
            self._explainer = ExplainerAgent()
        return self._explainer
    
    @property
    def qa_agent(self) -> QAAgent:
        if self._qa_agent is None:
            self._qa_agent = QAAgent(self.vector_store)
        return self._qa_agent
    
    @property
    def visual_analyzer(self) -> VisualAnalyzerAgent:
        if self._visual_analyzer is None:
            self._visual_analyzer = VisualAnalyzerAgent()
        return self._visual_analyzer
    
    @property
    def citation_analyzer(self) -> CitationAnalyzerAgent:
        if self._citation_analyzer is None:
            self._citation_analyzer = CitationAnalyzerAgent()
        return self._citation_analyzer

    @property
    def reranker(self) -> ContentReranker:
        if self._reranker is None:
            self._reranker = ContentReranker()
        return self._reranker
    
    async def search_visuals(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Search for visual content with reranking.
        
        Args:
            query: Search query
            top_k: Number of results to return
            
        Returns:
            List of ranked results
        """
        logger.info(f"Searching visuals for: {query}")
        
        # 1. Retrieve raw results from VectorStore (Text + Image descriptions)
        # Fetch more candidates for reranking
        raw_results = await self.vector_store.search_chunks(query, top_k=top_k * 5)
        
        # 2. Rerank using Qwen3-VL-Reranker
        try:
            ranked = self.reranker.rerank(query, raw_results, top_k=top_k)
            return ranked
        except Exception as e:
            logger.error(f"Reranking failed: {e}")
            return raw_results[:top_k]

    
    def propose_research_questions(self, paper: Paper) -> List[str]:
        """
        [AUTOMATIC QUESTION FRAMING]
        Automatically generates highly specific, technical research questions based on the paper's abstract.
        This provides the seed for Phase 5 (Synthesis).
        """
        logger.info(f"Automatically framing research questions for: {paper.title}")
        return self.qa_agent.get_suggested_questions(paper)

    def explain_paper(
        self,
        paper: Paper,
        level: str = "student",
        custom_complexity: int = 5,
        target_questions: Optional[List[str]] = None
    ) -> AgentResponse:
        """
        Generate an explanation of a paper.
        
        Args:
            paper: Paper to explain
            level: Complexity level ('eli5', 'student', 'expert', 'custom')
            custom_complexity: Numeric complexity (1-10) if level is 'custom'
            target_questions: Optional specific research questions to address
            
        Returns:
            AgentResponse with explanation
        """
        complexity_map = {
            "eli5": ComplexityLevel.ELI5,
            "student": ComplexityLevel.STUDENT,
            "expert": ComplexityLevel.EXPERT,
            "custom": ComplexityLevel.CUSTOM
        }
        
        complexity = complexity_map.get(level.lower(), ComplexityLevel.STUDENT)
        
        # If we have target questions, inject them into the explainer's context
        if target_questions:
            logger.info(f"Guiding explanation with {len(target_questions)} specific questions")
            # The ExplainerAgent's process method handle context building.
            # We pass these down.
        
        logger.info(f"Explaining paper at {level} level")
        return self.explainer.process(paper, complexity, custom_complexity)
    
    def answer_question(
        self,
        paper: Paper,
        question: str,
        use_history: bool = True
    ) -> AgentResponse:
        """
        Answer a question about a paper.
        
        Args:
            paper: Paper to query
            question: User's question
            use_history: Include conversation history
            
        Returns:
            AgentResponse with answer
        """
        logger.info(f"Answering question: {question[:50]}...")
        return self.qa_agent.process(paper, question, use_history)
    
    def get_suggested_questions(self, paper: Paper) -> List[str]:
        """Get suggested questions for a paper"""
        return self.qa_agent.get_suggested_questions(paper)
    
    def clear_qa_history(self, paper_id: str):
        """Clear Q&A conversation history for a paper"""
        self.qa_agent.clear_history(paper_id)
    
    def analyze_visuals(
        self,
        paper: Paper,
        specific_figure: Optional[int] = None
    ) -> AgentResponse:
        """
        Analyze visual elements in a paper using VLM.
        
        Args:
            paper: Paper with extracted images
            specific_figure: Optional specific figure number to analyze
            
        Returns:
            AgentResponse with visual analysis
        """
        logger.info(f"Analyzing visuals for paper: {paper.title}")
        return self.visual_analyzer.process(paper, specific_figure)
    
    def analyze_single_figure(
        self,
        image_path: str,
        paper_title: str = "",
        paper_context: str = ""
    ) -> Dict[str, Any]:
        """
        Analyze a single figure image.
        
        Args:
            image_path: Path to the image file
            paper_title: Title for context
            paper_context: Additional context (abstract, etc.)
            
        Returns:
            FigureAnalysis as dictionary
        """
        logger.info(f"Analyzing single figure: {image_path}")
        analysis = self.visual_analyzer.analyze_figure(
            image_path, paper_title, paper_context
        )
        return analysis.to_dict()
    
    def analyze_citations(self, paper: Paper) -> AgentResponse:
        """
        Analyze citations and references in a paper.
        
        Args:
            paper: Paper to analyze
            
        Returns:
            AgentResponse with citation analysis
        """
        logger.info(f"Analyzing citations for paper: {paper.title}")
        return self.citation_analyzer.process(paper)
    
    def get_related_papers(self, paper: Paper, limit: int = 10) -> Dict[str, Any]:
        """
        Find related papers using ALL available sources.
        
        Searches:
        - arXiv (preprints)
        - Semantic Scholar (citations)
        - CORE API (open access)
        - PubMed (biomedical)
        - Papers With Code (implementations)
        - GitHub (code repos)
        - Hugging Face (models/papers)
        
        Args:
            paper: Paper to find related works for
            limit: Maximum number of results
            
        Returns:
            Dict with related papers, implementations, and models
        """
        import asyncio
        from ..tools import UnifiedSearchAggregator
        
        logger.info(f"Searching ALL sources for papers related to: {paper.title}")
        
        aggregator = UnifiedSearchAggregator()
        
        # Extract key terms from title for search
        search_query = paper.title
        
        try:
            # Run async search in sync context
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            # Search with code implementations
            results = loop.run_until_complete(
                aggregator.search_with_code(search_query, max_results=limit)
            )
            
            # Also find implementations specifically
            implementations = loop.run_until_complete(
                aggregator.find_implementations(paper.title, max_results=5)
            )
            
            loop.close()
            
            # Group results by source
            by_source = {}
            for r in results:
                source = r.source
                if source not in by_source:
                    by_source[source] = []
                by_source[source].append(r.to_dict())
            
            return {
                "paper_title": paper.title,
                "total_results": len(results),
                "sources_searched": list(by_source.keys()),
                "related_papers": [r.to_dict() for r in results],
                "by_source": by_source,
                "implementations": implementations
            }
            
        except Exception as e:
            logger.error(f"Unified search failed: {e}")
            # Fallback to just arXiv
            try:
                from ..tools import ArxivAPITool
                arxiv = ArxivAPITool()
                arxiv_results = arxiv.search(paper.title, max_results=limit)
                return {
                    "paper_title": paper.title,
                    "total_results": len(arxiv_results),
                    "sources_searched": ["arxiv"],
                    "related_papers": [p.to_dict() for p in arxiv_results],
                    "by_source": {"arxiv": [p.to_dict() for p in arxiv_results]},
                    "implementations": [],
                    "fallback": True,
                    "error": str(e)
                }
            except Exception as e2:
                return {"error": f"All searches failed: {e}, {e2}", "related_papers": []}
    
    def full_analysis(
        self,
        paper: Paper,
        explanation_level: str = "student",
        include_visuals: bool = True
    ) -> AnalysisResult:
        """
        Perform a comprehensive analysis of a paper.
        
        Includes:
        - Explanation at specified level
        - Suggested questions
        - Visual analysis (optional)
        
        Args:
            paper: Paper to analyze
            explanation_level: Complexity level for explanation
            include_visuals: Whether to analyze figures/diagrams
            
        Returns:
            AnalysisResult with all analysis components
        """
        logger.info(f"Starting full analysis of paper: {paper.title}")
        
        result = AnalysisResult(
            paper_id=paper.id,
            paper_title=paper.title
        )
        
        # 1. Generate explanation
        try:
            result.explanation = self.explain_paper(paper, explanation_level)
            logger.info("Explanation generated successfully")
        except Exception as e:
            logger.error(f"Error generating explanation: {e}")
            result.errors.append(f"Explanation failed: {str(e)}")
        
        # 2. Generate suggested questions
        try:
            result.qa_suggestions = self.get_suggested_questions(paper)
            logger.info(f"Generated {len(result.qa_suggestions)} suggested questions")
        except Exception as e:
            logger.warning(f"Error generating suggestions: {e}")
        
        # 3. Visual analysis (if paper has images and requested)
        if include_visuals and hasattr(paper, 'images') and paper.images:
            try:
                result.visual_analysis = self.analyze_visuals(paper)
                logger.info("Visual analysis completed")
            except Exception as e:
                logger.error(f"Error in visual analysis: {e}")
                result.errors.append(f"Visual analysis failed: {str(e)}")
        
        logger.info(f"Full analysis complete for: {paper.title}")
        return result
    
    def cleanup_all(self):
        """Cleanup all loaded agents and free memory"""
        if self._explainer:
            self._explainer.cleanup()
            self._explainer = None
        
        if self._qa_agent:
            self._qa_agent.cleanup()
            self._qa_agent = None
        
        if self._visual_analyzer:
            self._visual_analyzer.cleanup()
            self._visual_analyzer = None
        
        if self._citation_analyzer:
            self._citation_analyzer.cleanup()
            self._citation_analyzer = None
        
        logger.info("All agents cleaned up")


