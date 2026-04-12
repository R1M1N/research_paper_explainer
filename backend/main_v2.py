"""
Research Paper Explainer Backend - v2
Using new agentic architecture with multi-level explanations
"""

import os
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
import asyncio
import aiofiles
from dataclasses import dataclass
from datetime import datetime

# Core imports
from fastapi import FastAPI, HTTPException, UploadFile, File, WebSocket, WebSocketDisconnect, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import uvicorn

# Local imports - new agentic architecture
from .agents import Orchestrator, ExplainerAgent, ComplexityLevel, QAAgent
from .tools import PaperFetcher
from .document_processors import PDFProcessor, ImageExtractor
from .vector_database import VectorStore
from .models import Paper

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Request/Response models
class QARequest(BaseModel):
    question: str
    use_history: bool = True


class FetchRequest(BaseModel):
    source: str  # arXiv ID, arXiv URL, or PDF URL


# Status tracking
@dataclass
class ProcessingStatus:
    paper_id: str
    stage: str
    progress: float
    message: str
    timestamp: datetime
    
    def to_dict(self):
        return {
            'paper_id': self.paper_id,
            'stage': self.stage,
            'progress': self.progress,
            'message': self.message,
            'timestamp': self.timestamp.isoformat()
        }


class ResearchPaperExplainerApp:
    """Main application class with new agentic architecture"""
    
    def __init__(self):
        self.app = FastAPI(
            title="Research Paper Explainer",
            description="AI-powered research paper simplification with multi-level explanations",
            version="2.0.0"
        )
        
        # Initialize core components
        self.pdf_processor = PDFProcessor()
        self.image_extractor = ImageExtractor()
        self.vector_store = VectorStore()
        self.paper_fetcher = PaperFetcher(download_dir="data/downloads")
        
        # Initialize orchestrator (manages all agents)
        self.orchestrator = Orchestrator(vector_store=self.vector_store)
        
        # Storage
        self.processed_papers: Dict[str, Paper] = {}
        self.active_websockets: Dict[str, WebSocket] = {}
        
        # Setup
        self.setup_cors()
        self.setup_routes()
        
        logger.info("Research Paper Explainer Headless Backend initialized for ZenithOS")
    
    def setup_cors(self):
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    
    def setup_routes(self):
        """Setup HTTP routes"""
        
        # ====================
        # HEALTH & INFO
        # ====================
        
        @self.app.get("/")
        async def root():
            return {
                "name": "Research Paper Explainer",
                "version": "2.0.0",
                "features": [
                    "Multi-level explanations (ELI5, Student, Expert)",
                    "RAG-based Q&A with conversation memory",
                    "arXiv paper fetching",
                    "Visual analysis (VLM-powered)",
                    "Citation analysis (coming soon)"
                ]
            }
        
        @self.app.get("/health")
        async def health():
            return {"status": "healthy", "papers_loaded": len(self.processed_papers)}
        
        # ====================
        # PAPER MANAGEMENT
        # ====================
        
        @self.app.post("/upload")
        async def upload_paper(file: UploadFile = File(...)):
            """Upload and process a PDF research paper"""
            try:
                if not file.filename.lower().endswith('.pdf'):
                    raise HTTPException(status_code=400, detail="Only PDF files are supported")
                
                paper_id = f"paper_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{len(self.processed_papers)}"
                
                # Save file
                temp_dir = Path("data/uploads")
                temp_dir.mkdir(parents=True, exist_ok=True)
                temp_file = temp_dir / f"{paper_id}.pdf"
                
                async with aiofiles.open(temp_file, 'wb') as f:
                    content = await file.read()
                    await f.write(content)
                
                # Process paper
                asyncio.create_task(self.process_paper(paper_id, temp_file))
                
                return {
                    "paper_id": paper_id,
                    "filename": file.filename,
                    "status": "processing",
                    "message": "Paper uploaded. Processing started."
                }
                
            except Exception as e:
                logger.error(f"Upload error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/fetch")
        async def fetch_paper(request: FetchRequest):
            """Fetch a paper from arXiv or URL"""
            try:
                if not self.paper_fetcher.is_valid_source(request.source):
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid source. Use arXiv ID (e.g., 2506.18096) or PDF URL"
                    )
                
                filepath, metadata = self.paper_fetcher.fetch(request.source)
                
                if not filepath:
                    raise HTTPException(status_code=404, detail="Could not fetch paper")
                
                # Create paper ID
                paper_id = f"paper_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{len(self.processed_papers)}"
                
                # Process the downloaded file
                asyncio.create_task(self.process_paper(paper_id, Path(filepath), metadata))
                
                return {
                    "paper_id": paper_id,
                    "source": request.source,
                    "metadata": metadata,
                    "status": "processing"
                }
                
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Fetch error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/papers")
        async def list_papers():
            """List all processed papers"""
            return {
                "count": len(self.processed_papers),
                "papers": [
                    {
                        "paper_id": paper_id,
                        "title": paper.title,
                        "authors": paper.authors[:3] if paper.authors else [],
                        "upload_time": paper.upload_time.isoformat() if paper.upload_time else None
                    }
                    for paper_id, paper in self.processed_papers.items()
                ]
            }
        
        @self.app.get("/paper/{paper_id}")
        async def get_paper(paper_id: str):
            """Get paper details"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            return {
                "paper_id": paper_id,
                "title": paper.title,
                "authors": paper.authors,
                "abstract": paper.abstract,
                "pages": len(paper.pages) if paper.pages else 0,
                "keywords": paper.keywords if hasattr(paper, 'keywords') else []
            }
        
        @self.app.delete("/paper/{paper_id}")
        async def delete_paper(paper_id: str):
            """Delete a processed paper"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            del self.processed_papers[paper_id]
            self.orchestrator.clear_qa_history(paper_id)
            
            return {"status": "deleted", "paper_id": paper_id}
        
        # ====================
        # EXPLANATIONS
        # ====================
        
        @self.app.post("/explain/{paper_id}")
        async def explain_paper(
            paper_id: str,
            level: str = Query("student", regex="^(eli5|student|expert|custom)$"),
            complexity: int = Query(5, ge=1, le=10)
        ):
            """
            Generate an explanation of a paper at the specified complexity level.
            
            Levels:
            - eli5: Explain Like I'm 5 (completely non-technical)
            - student: Undergraduate level (some technical terms explained)
            - expert: Full technical detail
            - custom: Use numeric complexity (1-10)
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                result = self.orchestrator.explain_paper(paper, level, complexity)
                return result.to_dict()
            except Exception as e:
                logger.error(f"Explanation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        # ====================
        # QUESTION ANSWERING
        # ====================
        
        @self.app.post("/qa/{paper_id}")
        async def answer_question(paper_id: str, request: QARequest):
            """Answer a question about a paper using RAG"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                result = self.orchestrator.answer_question(
                    paper,
                    request.question,
                    request.use_history
                )
                return result.to_dict()
            except Exception as e:
                logger.error(f"QA error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/qa/{paper_id}/suggestions")
        async def get_suggested_questions(paper_id: str):
            """Get suggested questions for a paper"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                suggestions = self.orchestrator.get_suggested_questions(paper)
                return {"paper_id": paper_id, "suggestions": suggestions}
            except Exception as e:
                logger.error(f"Suggestions error: {e}")
                return {"paper_id": paper_id, "suggestions": [
                    "What is the main contribution of this paper?",
                    "What methodology does this paper use?",
                    "What are the key findings?"
                ]}
        
        @self.app.delete("/qa/{paper_id}/history")
        async def clear_qa_history(paper_id: str):
            """Clear Q&A conversation history for a paper"""
            self.orchestrator.clear_qa_history(paper_id)
            return {"status": "cleared", "paper_id": paper_id}
        
        # ====================
        # FULL ANALYSIS
        # ====================
        
        @self.app.post("/research/deep")
        async def deep_research(request: Dict[str, Any]):
            """
            Trigger deep research on a topic.
            """
            try:
                topic = request.get("topic")
                scope = request.get("scope", "medium")
                max_sources = request.get("max_sources", 10)
                
                # Map scope string to Enum
                from backend.agents.research_planner import ResearchScope
                scope_map = {
                    "broad": ResearchScope.BROAD,
                    "medium": ResearchScope.MEDIUM,
                    "narrow": ResearchScope.NARROW
                }
                research_scope = scope_map.get(scope.lower(), ResearchScope.MEDIUM)
                
                # Start research including WEB sources
                from backend.agents.web_crawler import SourceType
                
                # Temporary: Inject WEB source into orchestrator if not present
                if SourceType.WEB not in self.orchestrator.deep_researchor.sources:
                    self.orchestrator.deep_researchor.sources.append(SourceType.WEB)
                
                task = self.orchestrator.deep_researchor.research(
                    topic=topic,
                    scope=research_scope,
                    max_papers=max_sources
                )
                
                return task.to_dict()
                
            except Exception as e:
                logger.error(f"Deep research failed: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        @self.app.get("/research/tasks/{task_id}")
        async def get_research_status(task_id: str):
            """Get status of research task"""
            task = self.orchestrator.deep_researchor.get_task(task_id)
            if not task:
                raise HTTPException(status_code=404, detail="Task not found")
            return task.to_dict()

        @self.app.post("/analyze/{paper_id}")
        async def full_analysis(
            paper_id: str,
            level: str = Query("student", regex="^(eli5|student|expert)$"),
            include_visuals: bool = Query(True)
        ):
            """Perform comprehensive paper analysis including visual elements"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                result = self.orchestrator.full_analysis(paper, level, include_visuals)
                return result.to_dict()
            except Exception as e:
                logger.error(f"Analysis error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        # ====================
        # VISUAL ANALYSIS
        # ====================
        
        @self.app.post("/visual/{paper_id}")
        async def analyze_visuals(paper_id: str):
            """
            Analyze all visual elements (figures, charts, tables) in a paper.
            Uses VLM (Qwen2.5-VL-3B) for understanding.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            if not hasattr(paper, 'images') or not paper.images:
                return {
                    "paper_id": paper_id,
                    "total_figures": 0,
                    "message": "No figures found in this paper"
                }
            
            try:
                result = self.orchestrator.analyze_visuals(paper)
                return result.to_dict()
            except Exception as e:
                logger.error(f"Visual analysis error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/visual/{paper_id}/figure/{figure_num}")
        async def analyze_single_figure(paper_id: str, figure_num: int):
            """Analyze a specific figure in a paper (1-indexed)"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            if not hasattr(paper, 'images') or not paper.images:
                raise HTTPException(status_code=404, detail="No figures in paper")
            
            if figure_num < 1 or figure_num > len(paper.images):
                raise HTTPException(
                    status_code=404,
                    detail=f"Figure {figure_num} not found. Paper has {len(paper.images)} figures."
                )
            
            try:
                image_path = paper.images[figure_num - 1]
                result = self.orchestrator.analyze_single_figure(
                    image_path, paper.title, paper.abstract or ""
                )
                return result
            except Exception as e:
                logger.error(f"Figure analysis error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/visual/{paper_id}/figures")
        async def list_figures(paper_id: str):
            """List all figures available for analysis"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            images = paper.images if hasattr(paper, 'images') else []
            
            return {
                "paper_id": paper_id,
                "total_figures": len(images),
                "figures": [
                    {"figure_num": i + 1, "path": img, "filename": os.path.basename(img)}
                    for i, img in enumerate(images)
                ]
            }
        
        @self.app.post("/visual/{paper_id}/figure/{figure_num}/ask")
        async def ask_about_figure(
            paper_id: str,
            figure_num: int,
            request: Dict[str, Any] = Body(...)
        ):
            """
            Ask a question about a specific figure.
            
            Enables interactive figure Q&A - users can ask about
            specific aspects of a figure and get focused VLM answers.
            
            Request body:
            {
                "question": "What does the blue arrow represent?"
            }
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            if not hasattr(paper, 'images') or not paper.images:
                raise HTTPException(status_code=404, detail="No figures in paper")
            
            if figure_num < 1 or figure_num > len(paper.images):
                raise HTTPException(
                    status_code=404,
                    detail=f"Figure {figure_num} not found. Paper has {len(paper.images)} figures."
                )
            
            question = request.get("question")
            if not question:
                raise HTTPException(status_code=400, detail="Question is required")
            
            try:
                from backend.agents import VisualAnalyzerAgent
                
                analyzer = VisualAnalyzerAgent()
                image_path = paper.images[figure_num - 1]
                context = paper.abstract or ""
                
                result = analyzer.answer_about_figure(
                    image_path=image_path,
                    question=question,
                    paper_title=paper.title,
                    paper_context=context
                )
                
                return {
                    "paper_id": paper_id,
                    "figure_num": figure_num,
                    **result
                }
                
            except Exception as e:
                logger.error(f"Figure Q&A error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/visual/{paper_id}/figure/{figure_num}/caption")
        async def generate_figure_caption(
            paper_id: str,
            figure_num: int,
            style: str = Query("academic", regex="^(academic|simple|detailed)$")
        ):
            """
            Generate a publication-ready caption for a figure.
            
            Styles:
            - academic: Formal, suitable for publication
            - simple: Brief, general audience
            - detailed: Comprehensive explanation
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            if not hasattr(paper, 'images') or not paper.images:
                raise HTTPException(status_code=404, detail="No figures in paper")
            
            if figure_num < 1 or figure_num > len(paper.images):
                raise HTTPException(
                    status_code=404,
                    detail=f"Figure {figure_num} not found"
                )
            
            try:
                from backend.agents import VisualAnalyzerAgent
                
                analyzer = VisualAnalyzerAgent()
                image_path = paper.images[figure_num - 1]
                
                caption = analyzer.generate_figure_caption(
                    image_path=image_path,
                    paper_title=paper.title,
                    style=style
                )
                
                return {
                    "paper_id": paper_id,
                    "figure_num": figure_num,
                    "style": style,
                    "caption": caption
                }
                
            except Exception as e:
                logger.error(f"Caption generation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        
        # ====================
        # CITATION ANALYSIS
        # ====================
        
        @self.app.post("/citations/{paper_id}")
        async def analyze_citations(paper_id: str):
            """
            Analyze all citations and references in a paper.
            
            Returns:
            - Parsed references
            - Citation contexts (where each ref is cited)
            - Most frequently cited references
            - Key foundational works
            - Year distribution of references
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                result = self.orchestrator.analyze_citations(paper)
                return result.to_dict()
            except Exception as e:
                logger.error(f"Citation analysis error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/citations/{paper_id}/references")
        async def list_references(paper_id: str):
            """Get parsed list of all references in a paper"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import CitationAnalyzerAgent
                analyzer = CitationAnalyzerAgent()
                result = analyzer.process(paper)
                refs = result.metadata.get("references", [])
                return {
                    "paper_id": paper_id,
                    "total_references": len(refs),
                    "references": refs
                }
            except Exception as e:
                logger.error(f"Reference extraction error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/citations/{paper_id}/related")
        async def get_related_papers(paper_id: str, limit: int = Query(10, ge=1, le=50)):
            """
            Find related papers using Semantic Scholar API.
            
            Discovers papers that are similar to this one based on
            semantic similarity, citations, and topics.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                result = self.orchestrator.get_related_papers(paper, limit)
                return result
            except Exception as e:
                logger.error(f"Related papers error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        # ====================
        # KNOWLEDGE GRAPH
        # ====================
        
        @self.app.get("/graph/{paper_id}")
        async def get_citation_graph(
            paper_id: str,
            depth: int = Query(1, ge=1, le=2),
            max_citations: int = Query(20, ge=1, le=50),
            max_references: int = Query(20, ge=1, le=50)
        ):
            """
            Build a citation graph for a paper.
            
            Returns:
            - nodes: Papers in the graph with metadata
            - edges: Citation relationships (cites/cited_by/related)
            - foundational_papers: IDs of foundational works
            - future_directions: Papers that cite this work
            - mermaid_diagram: Mermaid.js visualization code
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import KnowledgeGraphAgent
                
                agent = KnowledgeGraphAgent()
                result = agent.process(
                    paper,
                    depth=depth,
                    max_citations=max_citations,
                    max_references=max_references
                )
                
                return result.metadata
                
            except Exception as e:
                logger.error(f"Knowledge graph error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/graph/{paper_id}/lineage")
        async def get_research_lineage(paper_id: str):
            """
            Trace the research lineage for a paper.
            
            Returns:
            - foundational_works: Papers this work builds on
            - current_paper: The paper being analyzed
            - building_upon: Papers that extend this work
            - related_directions: Future research directions
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import KnowledgeGraphAgent
                
                agent = KnowledgeGraphAgent()
                lineage = agent.get_research_lineage(paper)
                
                return lineage.to_dict()
                
            except Exception as e:
                logger.error(f"Research lineage error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/graph/{paper_id}/mermaid")
        async def get_graph_mermaid(paper_id: str):
            """
            Get Mermaid.js diagram code for the citation graph.
            
            Ready to render in a frontend with Mermaid.js.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import KnowledgeGraphAgent
                
                agent = KnowledgeGraphAgent()
                result = agent.process(paper, max_citations=15, max_references=15)
                
                return {
                    "paper_id": paper_id,
                    "mermaid": result.metadata.get("mermaid_diagram", "graph LR\n    A[Paper]")
                }
                
            except Exception as e:
                logger.error(f"Mermaid generation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/graph/{paper_id}/extending")
        async def get_extending_papers(
            paper_id: str,
            limit: int = Query(15, ge=1, le=50)
        ):
            """
            Find papers that build on or extend the current paper.
            
            These are papers that cite this work and potentially
            extend its methodology or findings.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import KnowledgeGraphAgent
                
                agent = KnowledgeGraphAgent()
                related = agent.find_related_work(paper, relationship_type="extends")
                
                return {
                    "paper_id": paper_id,
                    "extending_papers": related[:limit]
                }
                
            except Exception as e:
                logger.error(f"Extending papers error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/graph/{paper_id}/challenges")
        async def find_challenging_papers(
            paper_id: str,
            limit: int = Query(10, ge=1, le=20)
        ):
            """
            Find papers that challenge or contradict this work.
            
            Identifies papers that:
            - Critique the methodology
            - Report contradicting results
            - Propose alternative approaches
            - Highlight limitations
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import KnowledgeGraphAgent
                
                agent = KnowledgeGraphAgent()
                challenges = agent.find_challenging_papers(paper, max_results=limit)
                
                return {
                    "paper_id": paper_id,
                    "challenging_papers": challenges,
                    "count": len(challenges)
                }
                
            except Exception as e:
                logger.error(f"Challenge papers error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/graph/{paper_id}/full-lineage")
        async def get_full_lineage_with_challenges(paper_id: str):
            """
            Get complete research lineage including challenging works.
            
            Returns foundational, building, challenging, and related papers.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import KnowledgeGraphAgent
                
                agent = KnowledgeGraphAgent()
                result = agent.get_full_lineage_with_challenges(paper)
                
                return result
                
            except Exception as e:
                logger.error(f"Full lineage error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/diagram/{paper_id}/simplified")
        async def generate_simplified_diagram(
            paper_id: str,
            request: Dict[str, Any] = Body(default={})
        ):
            """
            Generate simplified ELI5-style diagram.
            
            Levels:
            - 1: Simple (extracts main components)
            - 2: Very simple (4-5 key steps)
            - 3: Ultra simple (just Input→Process→Output)
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            level = request.get("level", 1)
            
            try:
                from backend.agents import DiagramGeneratorAgent
                
                agent = DiagramGeneratorAgent()
                text = paper.text if hasattr(paper, 'text') and paper.text else paper.abstract or ""
                diagram = agent.generate_simplified_diagram(text, "", level)
                
                return diagram.to_dict()
                
            except Exception as e:
                logger.error(f"Simplified diagram error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/diagram/redraw")
        async def redraw_figure(
            request: Dict[str, Any] = Body(...)
        ):
            """
            Redraw a complex figure as simplified Mermaid diagram.
            
            Request body:
            {"figure_description": "Description of the figure", "paper_context": "Optional context"}
            """
            figure_desc = request.get("figure_description", "")
            if not figure_desc:
                raise HTTPException(status_code=400, detail="figure_description required")
            
            try:
                from backend.agents import DiagramGeneratorAgent
                
                agent = DiagramGeneratorAgent()
                diagram = agent.generate_figure_redraw(
                    figure_desc,
                    request.get("paper_context", "")
                )
                
                return diagram.to_dict()
                
            except Exception as e:
                logger.error(f"Figure redraw error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        
        # ====================
        # SEMANTIC DISCOVERY
        # ====================
        
        @self.app.get("/discover/{paper_id}/similar")
        async def find_similar_papers(
            paper_id: str,
            limit: int = Query(10, ge=1, le=50)
        ):
            """
            Find semantically similar papers using embeddings.
            
            Uses vector similarity to find papers with similar content,
            topics, and concepts.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import SemanticDiscoveryAgent, SimilarityType
                
                agent = SemanticDiscoveryAgent(self.vector_store)
                results = agent.find_similar_papers(
                    paper, 
                    SimilarityType.SEMANTIC,
                    limit
                )
                
                return {
                    "paper_id": paper_id,
                    "similar_papers": [r.to_dict() for r in results]
                }
                
            except Exception as e:
                logger.error(f"Similar papers error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/discover/{paper_id}/alternatives")
        async def find_alternative_solutions(
            paper_id: str,
            limit: int = Query(10, ge=1, le=30)
        ):
            """
            Find papers that solve the same problem differently.
            
            Discovers papers that address similar challenges but with
            different methodologies or approaches.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import SemanticDiscoveryAgent, SimilarityType
                
                agent = SemanticDiscoveryAgent(self.vector_store)
                results = agent.find_similar_papers(
                    paper,
                    SimilarityType.PROBLEM_FOCUSED,
                    limit
                )
                
                return {
                    "paper_id": paper_id,
                    "alternative_solutions": [r.to_dict() for r in results]
                }
                
            except Exception as e:
                logger.error(f"Alternative solutions error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/discover/{paper_id}/authors")
        async def find_author_papers(
            paper_id: str,
            author_name: Optional[str] = Query(None)
        ):
            """
            Find other papers by the same authors.
            
            Returns author profiles with their paper list,
            citation counts, and research areas.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import SemanticDiscoveryAgent
                
                agent = SemanticDiscoveryAgent(self.vector_store)
                profiles = agent.find_author_papers(paper, author_name)
                
                return {
                    "paper_id": paper_id,
                    "authors": [p.to_dict() for p in profiles]
                }
                
            except Exception as e:
                logger.error(f"Author papers error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/discover/trends/{topic}")
        async def analyze_research_trends(
            topic: str,
            years_back: int = Query(5, ge=1, le=10)
        ):
            """
            Analyze research trends for a topic.
            
            Returns:
            - Hot/emerging topics
            - Declining areas
            - Paper volume over years
            - Top venues and authors
            """
            try:
                from backend.agents import SemanticDiscoveryAgent
                
                agent = SemanticDiscoveryAgent(self.vector_store)
                trends = agent.analyze_research_trends(topic, years_back)
                
                return trends.to_dict()
                
            except Exception as e:
                logger.error(f"Trend analysis error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/discover/{paper_id}/methodology")
        async def find_methodology_similar(
            paper_id: str,
            limit: int = Query(10, ge=1, le=30)
        ):
            """
            Find papers using similar methodology.
            
            Discovers papers that use similar techniques,
            algorithms, or approaches.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import SemanticDiscoveryAgent, SimilarityType
                
                agent = SemanticDiscoveryAgent(self.vector_store)
                results = agent.find_similar_papers(
                    paper,
                    SimilarityType.METHODOLOGY,
                    limit
                )
                
                return {
                    "paper_id": paper_id,
                    "methodology_similar": [r.to_dict() for r in results]
                }
                
            except Exception as e:
                logger.error(f"Methodology similar error: {e}")
                raise HTTPException(status_code=500, detail=str(e))


        # ====================
        # INTERACTIVE PAPER EXPLORATION
        # ====================
        
        @self.app.get("/interactive/{paper_id}/glossary")
        async def get_glossary(paper_id: str):
            """
            Extract technical terms and build a glossary.
            
            Auto-detects acronyms, ML/AI terms, and explicitly
            defined terms in the paper.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import InteractivePaperAgent
                
                agent = InteractivePaperAgent()
                glossary = agent.extract_glossary(paper)
                
                return glossary.to_dict()
                
            except Exception as e:
                logger.error(f"Glossary extraction error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/interactive/{paper_id}/sections")
        async def get_sections(paper_id: str):
            """
            Extract paper sections for navigation.
            
            Returns hierarchical section structure with titles,
            positions, and content previews.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import InteractivePaperAgent
                
                agent = InteractivePaperAgent()
                sections = agent.extract_sections(paper)
                
                return {
                    "paper_id": paper_id,
                    "sections": [s.to_dict() for s in sections],
                    "section_count": len(sections)
                }
                
            except Exception as e:
                logger.error(f"Section extraction error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/interactive/equation/explain")
        async def explain_equation(request: Dict[str, Any] = Body(...)):
            """
            Get plain-English explanation for an equation.
            
            Request body:
            {
                "equation": "\\\\sum_{i=1}^{n} x_i",
                "context": "Optional surrounding text",
                "equation_id": "eq1"
            }
            
            Returns explanation with variable meanings and intuition.
            """
            equation = request.get("equation")
            if not equation:
                raise HTTPException(status_code=400, detail="Equation is required")
            
            context = request.get("context", "")
            equation_id = request.get("equation_id", "")
            
            try:
                from backend.agents import InteractivePaperAgent
                
                agent = InteractivePaperAgent()
                explanation = agent.explain_equation(equation, context, equation_id)
                
                return explanation.to_dict()
                
            except Exception as e:
                logger.error(f"Equation explanation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/interactive/{paper_id}/annotations")
        async def get_annotations(
            paper_id: str,
            user_id: Optional[str] = Query(None)
        ):
            """Get all annotations for a paper"""
            try:
                from backend.agents import InteractivePaperAgent
                
                agent = InteractivePaperAgent()
                annotations = agent.get_annotations(paper_id, user_id)
                
                return {
                    "paper_id": paper_id,
                    "annotations": [a.to_dict() for a in annotations],
                    "count": len(annotations)
                }
                
            except Exception as e:
                logger.error(f"Get annotations error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/interactive/{paper_id}/annotations")
        async def create_annotation(
            paper_id: str,
            request: Dict[str, Any] = Body(...)
        ):
            """
            Create a new annotation/highlight.
            
            Request body:
            {
                "user_id": "user123",
                "text_selection": "selected text",
                "start_offset": 100,
                "end_offset": 150,
                "note": "My note",
                "color": "yellow",
                "tags": ["important", "methodology"]
            }
            """
            required = ["user_id", "text_selection", "start_offset", "end_offset"]
            for field in required:
                if field not in request:
                    raise HTTPException(status_code=400, detail=f"{field} is required")
            
            try:
                from backend.agents import InteractivePaperAgent
                
                agent = InteractivePaperAgent()
                annotation = agent.create_annotation(
                    paper_id=paper_id,
                    user_id=request["user_id"],
                    text_selection=request["text_selection"],
                    start_offset=request["start_offset"],
                    end_offset=request["end_offset"],
                    note=request.get("note", ""),
                    color=request.get("color", "yellow"),
                    tags=request.get("tags", [])
                )
                
                return annotation.to_dict()
                
            except Exception as e:
                logger.error(f"Create annotation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.put("/interactive/{paper_id}/annotations/{annotation_id}")
        async def update_annotation(
            paper_id: str,
            annotation_id: str,
            request: Dict[str, Any] = Body(...)
        ):
            """Update an existing annotation"""
            try:
                from backend.agents import InteractivePaperAgent
                
                agent = InteractivePaperAgent()
                annotation = agent.update_annotation(
                    annotation_id=annotation_id,
                    paper_id=paper_id,
                    note=request.get("note"),
                    color=request.get("color"),
                    tags=request.get("tags")
                )
                
                if annotation:
                    return annotation.to_dict()
                else:
                    raise HTTPException(status_code=404, detail="Annotation not found")
                
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Update annotation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.delete("/interactive/{paper_id}/annotations/{annotation_id}")
        async def delete_annotation(paper_id: str, annotation_id: str):
            """Delete an annotation"""
            try:
                from backend.agents import InteractivePaperAgent
                
                agent = InteractivePaperAgent()
                deleted = agent.delete_annotation(annotation_id, paper_id)
                
                if deleted:
                    return {"status": "deleted", "annotation_id": annotation_id}
                else:
                    raise HTTPException(status_code=404, detail="Annotation not found")
                
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Delete annotation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        # ====================
        # MULTI-PAPER ANALYSIS
        # ====================
        
        @self.app.post("/compare")
        async def compare_papers(request: Dict[str, Any] = Body(...)):
            """
            Compare multiple papers simultaneously.
            
            Request body:
            {
                "paper_ids": ["paper1", "paper2", "paper3"],
                "aspects": ["methodology", "datasets", "results"]
            }
            
            Returns comparative tables, consensus findings, and contradictions.
            """
            paper_ids = request.get("paper_ids", [])
            aspects = request.get("aspects", ["methodology", "datasets", "results"])
            
            if len(paper_ids) < 2:
                raise HTTPException(status_code=400, detail="Need at least 2 paper IDs")
            
            # Collect papers
            papers = []
            for pid in paper_ids:
                if pid not in self.processed_papers:
                    raise HTTPException(status_code=404, detail=f"Paper {pid} not found")
                papers.append(self.processed_papers[pid])
            
            try:
                from backend.agents import MultiPaperAnalyzerAgent
                
                agent = MultiPaperAnalyzerAgent()
                analysis = agent.analyze_papers(papers, None)
                
                return analysis.to_dict()
                
            except Exception as e:
                logger.error(f"Multi-paper analysis error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/compare/table")
        async def get_comparison_table(request: Dict[str, Any] = Body(...)):
            """
            Generate a single comparative table.
            
            Request body:
            {
                "paper_ids": ["paper1", "paper2"],
                "aspect": "methodology"  // methodology, datasets, results, contributions
            }
            
            Returns markdown table comparing the specified aspect.
            """
            paper_ids = request.get("paper_ids", [])
            aspect = request.get("aspect", "methodology")
            
            if len(paper_ids) < 2:
                raise HTTPException(status_code=400, detail="Need at least 2 paper IDs")
            
            papers = []
            for pid in paper_ids:
                if pid not in self.processed_papers:
                    raise HTTPException(status_code=404, detail=f"Paper {pid} not found")
                papers.append(self.processed_papers[pid])
            
            try:
                from backend.agents import MultiPaperAnalyzerAgent, ComparisonAspect
                
                agent = MultiPaperAnalyzerAgent()
                
                # Convert aspect string to enum
                try:
                    aspect_enum = ComparisonAspect(aspect)
                except ValueError:
                    aspect_enum = ComparisonAspect.METHODOLOGY
                
                table = agent.generate_comparison_table(papers, aspect_enum)
                
                return {
                    **table.to_dict(),
                    "markdown": table.to_markdown()
                }
                
            except Exception as e:
                logger.error(f"Comparison table error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/compare/consensus")
        async def find_consensus(request: Dict[str, Any] = Body(...)):
            """
            Find consensus findings across multiple papers.
            
            Request body:
            {
                "paper_ids": ["paper1", "paper2", "paper3"]
            }
            
            Returns common findings, shared datasets, similar methodologies.
            """
            paper_ids = request.get("paper_ids", [])
            
            if len(paper_ids) < 2:
                raise HTTPException(status_code=400, detail="Need at least 2 paper IDs")
            
            papers = []
            for pid in paper_ids:
                if pid not in self.processed_papers:
                    raise HTTPException(status_code=404, detail=f"Paper {pid} not found")
                papers.append(self.processed_papers[pid])
            
            try:
                from backend.agents import MultiPaperAnalyzerAgent
                
                agent = MultiPaperAnalyzerAgent()
                analysis = agent.analyze_papers(papers)
                
                return {
                    "paper_count": len(papers),
                    "consensus_findings": [c.to_dict() for c in analysis.consensus_findings],
                    "consensus_count": len(analysis.consensus_findings)
                }
                
            except Exception as e:
                logger.error(f"Consensus finding error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/compare/contradictions")
        async def find_contradictions(request: Dict[str, Any] = Body(...)):
            """
            Spot contradictions between papers.
            
            Request body:
            {
                "paper_ids": ["paper1", "paper2"]
            }
            
            Returns conflicting claims, different results on same benchmarks.
            """
            paper_ids = request.get("paper_ids", [])
            
            if len(paper_ids) < 2:
                raise HTTPException(status_code=400, detail="Need at least 2 paper IDs")
            
            papers = []
            for pid in paper_ids:
                if pid not in self.processed_papers:
                    raise HTTPException(status_code=404, detail=f"Paper {pid} not found")
                papers.append(self.processed_papers[pid])
            
            try:
                from backend.agents import MultiPaperAnalyzerAgent
                
                agent = MultiPaperAnalyzerAgent()
                analysis = agent.analyze_papers(papers)
                
                return {
                    "paper_count": len(papers),
                    "contradictions": [c.to_dict() for c in analysis.contradictions],
                    "contradiction_count": len(analysis.contradictions)
                }
                
            except Exception as e:
                logger.error(f"Contradiction finding error: {e}")
                raise HTTPException(status_code=500, detail=str(e))


        # ====================
        # PAPER REPRODUCTION ASSISTANT
        # ====================
        
        @self.app.get("/reproduce/{paper_id}")
        async def get_reproduction_guide(paper_id: str):
            """
            Generate a complete reproduction guide for a paper.
            
            Returns:
            - Code snippets and pseudocode
            - Datasets with URLs
            - Hyperparameters
            - Training configuration
            - Step-by-step checklist
            - Markdown guide
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import ReproductionAssistantAgent
                
                agent = ReproductionAssistantAgent()
                guide = agent.generate_reproduction_guide(paper)
                
                return {
                    **guide.to_dict(),
                    "markdown": guide.to_markdown()
                }
                
            except Exception as e:
                logger.error(f"Reproduction guide error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/reproduce/{paper_id}/code")
        async def get_code_snippets(paper_id: str):
            """Extract code snippets and pseudocode from paper"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            text = paper.text if hasattr(paper, 'text') and paper.text else paper.abstract or ""
            
            try:
                from backend.agents import ReproductionAssistantAgent
                
                agent = ReproductionAssistantAgent()
                snippets = agent.extract_code_snippets(text)
                
                return {
                    "paper_id": paper_id,
                    "code_snippets": [s.to_dict() for s in snippets],
                    "count": len(snippets)
                }
                
            except Exception as e:
                logger.error(f"Code extraction error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/reproduce/{paper_id}/datasets")
        async def get_datasets(paper_id: str):
            """Identify datasets used in the paper with URLs"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            text = paper.text if hasattr(paper, 'text') and paper.text else paper.abstract or ""
            
            try:
                from backend.agents import ReproductionAssistantAgent
                
                agent = ReproductionAssistantAgent()
                datasets = agent.extract_datasets(text)
                
                return {
                    "paper_id": paper_id,
                    "datasets": [d.to_dict() for d in datasets],
                    "count": len(datasets)
                }
                
            except Exception as e:
                logger.error(f"Dataset extraction error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/reproduce/{paper_id}/hyperparameters")
        async def get_hyperparameters(paper_id: str):
            """Extract hyperparameters and training config from paper"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            text = paper.text if hasattr(paper, 'text') and paper.text else paper.abstract or ""
            
            try:
                from backend.agents import ReproductionAssistantAgent
                
                agent = ReproductionAssistantAgent()
                hyperparams = agent.extract_hyperparameters(text)
                config = agent.extract_training_config(text)
                
                return {
                    "paper_id": paper_id,
                    "hyperparameters": [h.to_dict() for h in hyperparams],
                    "training_config": config.to_dict()
                }
                
            except Exception as e:
                logger.error(f"Hyperparameter extraction error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/reproduce/{paper_id}/checklist")
        async def get_reproduction_checklist(paper_id: str):
            """Generate step-by-step reproduction checklist"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import ReproductionAssistantAgent
                
                agent = ReproductionAssistantAgent()
                guide = agent.generate_reproduction_guide(paper)
                
                return {
                    "paper_id": paper_id,
                    "paper_title": paper.title,
                    "checklist": [c.to_dict() for c in guide.checklist],
                    "estimated_time": guide.estimated_total_time,
                    "difficulty": guide.difficulty_level
                }
                
            except Exception as e:
                logger.error(f"Checklist generation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))


        # ====================
        # READING PRIORITIZATION
        # ====================
        
        @self.app.post("/priority/{paper_id}")
        async def should_read_paper(
            paper_id: str,
            request: Dict[str, Any] = Body(...)
        ):
            """
            "Should I read this paper?" scoring.
            
            Request body:
            {
                "interests": ["transformers", "nlp", "attention"],
                "expertise_level": "intermediate"
            }
            
            Returns relevance score and recommendation.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            interests = request.get("interests", [])
            expertise = request.get("expertise_level", "intermediate")
            
            try:
                from backend.agents import ReadingPrioritizationAgent
                
                agent = ReadingPrioritizationAgent()
                score = agent.should_read(paper, interests, expertise)
                
                return score.to_dict()
                
            except Exception as e:
                logger.error(f"Relevance scoring error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/priority/{paper_id}/estimate")
        async def estimate_reading_time(paper_id: str):
            """
            Estimate reading time and difficulty level.
            
            Returns:
            - Total minutes
            - Difficulty level (beginner/intermediate/advanced/expert)
            - Complexity factors
            - Prerequisites
            - Section breakdown
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import ReadingPrioritizationAgent
                
                agent = ReadingPrioritizationAgent()
                estimate = agent.estimate_reading_time(paper)
                
                return estimate.to_dict()
                
            except Exception as e:
                logger.error(f"Reading estimate error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/priority/order")
        async def suggest_reading_order(request: Dict[str, Any] = Body(...)):
            """
            Suggest reading order for a collection of papers.
            
            Request body:
            {
                "paper_ids": ["paper1", "paper2", "paper3"],
                "interests": ["transformers", "nlp"]  // optional
            }
            
            Returns ordered list with rankings and reasons.
            """
            paper_ids = request.get("paper_ids", [])
            interests = request.get("interests", [])
            
            if len(paper_ids) < 2:
                raise HTTPException(status_code=400, detail="Need at least 2 papers")
            
            papers = []
            for pid in paper_ids:
                if pid not in self.processed_papers:
                    raise HTTPException(status_code=404, detail=f"Paper {pid} not found")
                papers.append(self.processed_papers[pid])
            
            try:
                from backend.agents import ReadingPrioritizationAgent
                
                agent = ReadingPrioritizationAgent()
                order = agent.suggest_reading_order(papers, interests if interests else None)
                
                return {
                    "paper_count": len(papers),
                    "reading_order": [p.to_dict() for p in order],
                    "total_time_minutes": sum(p.estimated_time for p in order)
                }
                
            except Exception as e:
                logger.error(f"Reading order error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/priority/{paper_id}/sections")
        async def analyze_sections(paper_id: str):
            """
            Identify must-read vs skippable sections.
            
            Returns section list with:
            - Importance level (must_read, recommended, optional, skippable)
            - Estimated reading time
            - Key points
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import ReadingPrioritizationAgent
                
                agent = ReadingPrioritizationAgent()
                sections = agent.analyze_sections(paper)
                
                return {
                    "paper_id": paper_id,
                    "sections": [s.to_dict() for s in sections],
                    "must_read_count": sum(1 for s in sections if s.importance.value == "must_read"),
                    "skippable_count": sum(1 for s in sections if s.importance.value == "skippable")
                }
                
            except Exception as e:
                logger.error(f"Section analysis error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/priority/{paper_id}/guide")
        async def get_reading_guide(
            paper_id: str,
            request: Dict[str, Any] = Body(default={})
        ):
            """
            Get comprehensive reading guide.
            
            Request body (optional):
            {
                "interests": ["transformers", "nlp"]
            }
            
            Returns complete guide with quick-read and deep-read paths.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            interests = request.get("interests", [])
            
            try:
                from backend.agents import ReadingPrioritizationAgent
                
                agent = ReadingPrioritizationAgent()
                guide = agent.generate_reading_guide(paper, interests if interests else None)
                
                return guide.to_dict()
                
            except Exception as e:
                logger.error(f"Reading guide error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        # ====================
        # EXPORT & INTEGRATION
        # ====================
        
        @self.app.get("/export/{paper_id}/bibtex")
        async def export_bibtex(paper_id: str):
            """
            Generate BibTeX citation for a paper.
            
            Returns BibTeX string and parsed fields.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import ExportIntegrationAgent
                
                agent = ExportIntegrationAgent()
                entry = agent.generate_bibtex(paper)
                
                return entry.to_dict()
                
            except Exception as e:
                logger.error(f"BibTeX export error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/export/{paper_id}/ris")
        async def export_ris(paper_id: str):
            """
            Export to RIS format (Zotero/Mendeley compatible).
            
            Returns RIS string ready for import.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import ExportIntegrationAgent
                
                agent = ExportIntegrationAgent()
                entry = agent.generate_ris(paper)
                
                return entry.to_dict()
                
            except Exception as e:
                logger.error(f"RIS export error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/export/{paper_id}/slides")
        async def generate_slides(
            paper_id: str,
            format: str = Query("markdown", regex="^(markdown|html)$")
        ):
            """
            Create slide deck summarizing the paper.
            
            Formats:
            - markdown: Marp-compatible markdown
            - html: Simple HTML presentation
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import ExportIntegrationAgent
                
                agent = ExportIntegrationAgent()
                deck = agent.create_slide_deck(paper)
                
                if format == "html":
                    content = deck.to_html()
                else:
                    content = deck.to_markdown()
                
                return {
                    **deck.to_dict(),
                    "content": content,
                    "format": format
                }
                
            except Exception as e:
                logger.error(f"Slide generation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/export/{paper_id}/audio")
        async def generate_audio_script(
            paper_id: str,
            target_duration: int = Query(300, ge=60, le=900)
        ):
            """
            Generate podcast-style TTS script.
            
            Args:
                target_duration: Target duration in seconds (60-900)
            
            Returns script segments ready for TTS.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import ExportIntegrationAgent
                
                agent = ExportIntegrationAgent()
                script = agent.generate_audio_script(paper, target_duration)
                
                return script.to_dict()
                
            except Exception as e:
                logger.error(f"Audio script error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/export/collection")
        async def export_collection(request: Dict[str, Any] = Body(...)):
            """
            Export multiple papers to a single file.
            
            Request body:
            {
                "paper_ids": ["paper1", "paper2"],
                "format": "bibtex"  // or "ris"
            }
            """
            paper_ids = request.get("paper_ids", [])
            format_type = request.get("format", "bibtex")
            
            if not paper_ids:
                raise HTTPException(status_code=400, detail="No papers specified")
            
            papers = []
            for pid in paper_ids:
                if pid not in self.processed_papers:
                    raise HTTPException(status_code=404, detail=f"Paper {pid} not found")
                papers.append(self.processed_papers[pid])
            
            try:
                from backend.agents import ExportIntegrationAgent
                
                agent = ExportIntegrationAgent()
                content = agent.export_collection(papers, format_type)
                
                return {
                    "paper_count": len(papers),
                    "format": format_type,
                    "content": content
                }
                
            except Exception as e:
                logger.error(f"Collection export error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        # ====================
        # COLLABORATIVE FEATURES
        # ====================
        
        # Paper Clubs
        @self.app.post("/clubs")
        async def create_club(request: Dict[str, Any] = Body(...)):
            """Create a new paper club"""
            try:
                from backend.agents import CollaborationAgent
                
                agent = CollaborationAgent()
                club = agent.create_club(
                    name=request.get("name", "New Club"),
                    description=request.get("description", ""),
                    created_by=request.get("user_id", "anonymous"),
                    is_private=request.get("is_private", False),
                    tags=request.get("tags", [])
                )
                
                return club.to_dict()
                
            except Exception as e:
                logger.error(f"Club creation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/clubs")
        async def list_clubs(user_id: str = None):
            """List all paper clubs"""
            try:
                from backend.agents import CollaborationAgent
                
                agent = CollaborationAgent()
                clubs = agent.list_clubs(user_id)
                
                return {
                    "clubs": [c.to_dict() for c in clubs],
                    "count": len(clubs)
                }
                
            except Exception as e:
                logger.error(f"Club list error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/clubs/{club_id}")
        async def get_club(club_id: str):
            """Get a specific paper club"""
            try:
                from backend.agents import CollaborationAgent
                
                agent = CollaborationAgent()
                club = agent.get_club(club_id)
                
                if not club:
                    raise HTTPException(status_code=404, detail="Club not found")
                
                return club.to_dict()
                
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Club get error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/clubs/{club_id}/papers")
        async def add_paper_to_club(club_id: str, request: Dict[str, Any] = Body(...)):
            """Add a paper to club's reading list"""
            paper_id = request.get("paper_id")
            if not paper_id or paper_id not in self.processed_papers:
                raise HTTPException(status_code=400, detail="Invalid paper_id")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import CollaborationAgent
                
                agent = CollaborationAgent()
                item = agent.add_paper_to_club(
                    club_id=club_id,
                    paper_id=paper_id,
                    paper_title=paper.title,
                    added_by=request.get("user_id", "anonymous"),
                    notes=request.get("notes", ""),
                    priority=request.get("priority", 1)
                )
                
                if not item:
                    raise HTTPException(status_code=404, detail="Club not found")
                
                return item.to_dict()
                
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Add paper to club error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/clubs/{club_id}/join")
        async def join_club(club_id: str, request: Dict[str, Any] = Body(...)):
            """Join a paper club"""
            try:
                from backend.agents import CollaborationAgent
                
                agent = CollaborationAgent()
                success = agent.join_club(
                    club_id=club_id,
                    user_id=request.get("user_id", "anonymous"),
                    username=request.get("username", "Anonymous")
                )
                
                if not success:
                    raise HTTPException(status_code=404, detail="Club not found")
                
                return {"status": "joined", "club_id": club_id}
                
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Join club error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        # Discussion Threads
        @self.app.post("/discuss/{paper_id}")
        async def create_thread(paper_id: str, request: Dict[str, Any] = Body(...)):
            """Create a discussion thread for a paper"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            try:
                from backend.agents import CollaborationAgent
                
                agent = CollaborationAgent()
                thread = agent.create_thread(
                    paper_id=paper_id,
                    title=request.get("title", "Discussion"),
                    content=request.get("content", ""),
                    author_id=request.get("user_id", "anonymous"),
                    author_name=request.get("username", "Anonymous"),
                    section=request.get("section"),
                    tags=request.get("tags", [])
                )
                
                return thread.to_dict()
                
            except Exception as e:
                logger.error(f"Thread creation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/discuss/{paper_id}")
        async def get_threads(paper_id: str, section: str = None):
            """Get discussion threads for a paper"""
            try:
                from backend.agents import CollaborationAgent
                
                agent = CollaborationAgent()
                threads = agent.get_threads(paper_id, section)
                
                return {
                    "paper_id": paper_id,
                    "threads": [t.to_dict() for t in threads],
                    "count": len(threads)
                }
                
            except Exception as e:
                logger.error(f"Get threads error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/discuss/reply/{thread_id}")
        async def add_reply(thread_id: str, request: Dict[str, Any] = Body(...)):
            """Add a reply to a discussion thread"""
            try:
                from backend.agents import CollaborationAgent
                
                agent = CollaborationAgent()
                reply = agent.add_reply(
                    thread_id=thread_id,
                    author_id=request.get("user_id", "anonymous"),
                    author_name=request.get("username", "Anonymous"),
                    content=request.get("content", ""),
                    is_expert=request.get("is_expert", False)
                )
                
                if not reply:
                    raise HTTPException(status_code=404, detail="Thread not found")
                
                return reply.to_dict()
                
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Add reply error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        # Expert Annotations
        @self.app.post("/expert/{paper_id}/annotate")
        async def add_expert_annotation(paper_id: str, request: Dict[str, Any] = Body(...)):
            """Add an expert annotation to a paper"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            try:
                from backend.agents import CollaborationAgent
                
                agent = CollaborationAgent()
                annotation = agent.add_expert_annotation(
                    paper_id=paper_id,
                    expert_id=request.get("expert_id", ""),
                    expert_name=request.get("expert_name", ""),
                    expert_affiliation=request.get("affiliation", ""),
                    expertise_areas=request.get("expertise_areas", []),
                    text_selection=request.get("text_selection", ""),
                    start_offset=request.get("start_offset", 0),
                    end_offset=request.get("end_offset", 0),
                    annotation=request.get("annotation", ""),
                    annotation_type=request.get("type", "clarification"),
                    section=request.get("section")
                )
                
                return annotation.to_dict()
                
            except Exception as e:
                logger.error(f"Expert annotation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/expert/{paper_id}/annotations")
        async def get_expert_annotations(paper_id: str, section: str = None):
            """Get expert annotations for a paper"""
            try:
                from backend.agents import CollaborationAgent
                
                agent = CollaborationAgent()
                annotations = agent.get_expert_annotations(paper_id, section)
                
                return {
                    "paper_id": paper_id,
                    "annotations": [a.to_dict() for a in annotations],
                    "count": len(annotations)
                }
                
            except Exception as e:
                logger.error(f"Get annotations error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/expert/vote/{annotation_id}")
        async def vote_annotation(annotation_id: str, helpful: bool = True):
            """Vote on an expert annotation"""
            try:
                from backend.agents import CollaborationAgent
                
                agent = CollaborationAgent()
                success = agent.vote_annotation(annotation_id, helpful)
                
                if not success:
                    raise HTTPException(status_code=404, detail="Annotation not found")
                
                return {"status": "voted", "annotation_id": annotation_id}
                
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Vote error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        # ====================
        # PEDAGOGICAL TEACHING
        # ====================
        
        @self.app.post("/teach/{paper_id}/scaffold")
        async def progressive_scaffold(
            paper_id: str,
            request: Dict[str, Any] = Body(default={})
        ):
            """
            Progressive scaffolding - build understanding step by step.
            
            Levels:
            - 0: Vocabulary (key terms)
            - 1: Basic (one sentence)
            - 2: Expanded (paragraph)
            - 3: Complete (full explanation)
            - 4: Mastery (critical analysis)
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            target_level = request.get("level", 3)
            
            try:
                from backend.agents import TeachingAgent, ScaffoldLevel
                
                agent = TeachingAgent()
                level = ScaffoldLevel(target_level) if isinstance(target_level, int) else ScaffoldLevel.COMPLETE
                result = agent.scaffold_explanation(paper, level)
                
                return result.to_dict()
                
            except Exception as e:
                logger.error(f"Scaffold error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/teach/{paper_id}/analogy")
        async def generate_analogies(
            paper_id: str,
            request: Dict[str, Any] = Body(default={})
        ):
            """
            Generate everyday analogies for technical concepts.
            
            Request body (optional):
            {"concepts": ["attention", "transformer"]}
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            concepts = request.get("concepts")
            
            try:
                from backend.agents import TeachingAgent
                
                agent = TeachingAgent()
                analogies = agent.generate_analogies(paper, concepts)
                
                return {
                    "paper_id": paper_id,
                    "analogies": [a.to_dict() for a in analogies],
                    "count": len(analogies)
                }
                
            except Exception as e:
                logger.error(f"Analogy error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/teach/{paper_id}/chunks")
        async def get_concept_chunks(paper_id: str):
            """
            Break paper into digestible concept chunks.
            Each chunk is 3-5 sentences on one atomic concept.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import TeachingAgent
                
                agent = TeachingAgent()
                chunks = agent.chunk_concepts(paper)
                
                return {
                    "paper_id": paper_id,
                    "chunks": [c.to_dict() for c in chunks],
                    "count": len(chunks)
                }
                
            except Exception as e:
                logger.error(f"Chunking error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/teach/{paper_id}/explain")
        async def multimodal_explain(
            paper_id: str,
            request: Dict[str, Any] = Body(default={})
        ):
            """
            Multi-modal explanation for different learning styles.
            
            Modes:
            - "visual": Diagram descriptions, mental images
            - "verbal": Narrative explanations
            - "kinesthetic": Hands-on examples, code
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            mode = request.get("mode", "verbal")
            
            try:
                from backend.agents import TeachingAgent, ExplanationMode
                
                agent = TeachingAgent()
                exp_mode = ExplanationMode(mode)
                result = agent.explain_multimodal(paper, exp_mode)
                
                return result
                
            except Exception as e:
                logger.error(f"Multimodal error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/teach/{paper_id}/eli5")
        async def true_eli5(paper_id: str):
            """
            True ELI5 - Explain Like I'm 5 years old.
            
            Ultra-simple explanation with:
            - Max 8th-grade vocabulary
            - Real-world analogies only
            - Max 3 sentences per concept
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import TeachingAgent
                
                agent = TeachingAgent()
                result = agent.explain_eli5(paper)
                
                return result.to_dict()
                
            except Exception as e:
                logger.error(f"ELI5 error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/teach/{paper_id}/questions")
        async def get_comprehension_questions(
            paper_id: str,
            level: str = Query(None, regex="^(recall|understanding|application)$")
        ):
            """
            Generate comprehension questions.
            
            Levels (Bloom's taxonomy):
            - recall: What is...?
            - understanding: Why does...?
            - application: How would you...?
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import TeachingAgent, QuestionLevel
                
                agent = TeachingAgent()
                q_level = QuestionLevel(level) if level else None
                questions = agent.generate_questions(paper, q_level)
                
                return {
                    "paper_id": paper_id,
                    "questions": [q.to_dict() for q in questions],
                    "count": len(questions)
                }
                
            except Exception as e:
                logger.error(f"Questions error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/teach/{paper_id}/path")
        async def get_learning_path(paper_id: str):
            """
            Generate structured learning path through the paper.
            
            Includes:
            - Prerequisites
            - Ordered steps with time estimates
            - Practice questions
            - Checkpoints
            - Mastery criteria
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import TeachingAgent
                
                agent = TeachingAgent()
                path = agent.generate_learning_path(paper)
                
                return path.to_dict()
                
            except Exception as e:
                logger.error(f"Learning path error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/teach/{paper_id}/prereqs")
        async def get_prerequisites(paper_id: str):
            """
            Identify required background knowledge.
            
            Returns prerequisites with:
            - Importance (essential/helpful/optional)
            - Learning resources
            - Estimated time to learn
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import TeachingAgent
                
                agent = TeachingAgent()
                prereqs = agent.identify_prerequisites(paper)
                
                return {
                    "paper_id": paper_id,
                    "prerequisites": [p.to_dict() for p in prereqs],
                    "total_time": sum(p.estimated_learning_time for p in prereqs)
                }
                
            except Exception as e:
                logger.error(f"Prerequisites error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/teach/{paper_id}/feynman")
        async def validate_feynman(
            paper_id: str,
            request: Dict[str, Any] = Body(default={})
        ):
            """
            Feynman technique - validate understanding by teaching back.
            
            Request body (optional):
            {"explanation": "Your attempt to explain the paper"}
            
            Returns gaps, unclear concepts, and improvement suggestions.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            user_explanation = request.get("explanation")
            
            try:
                from backend.agents import TeachingAgent
                
                agent = TeachingAgent()
                result = agent.validate_feynman(paper, user_explanation)
                
                return result.to_dict()
                
            except Exception as e:
                logger.error(f"Feynman error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        @self.app.post("/report/{paper_id}")
        async def generate_report(
            paper_id: str,
            level: str = Query("student", regex="^(eli5|student|expert)$")
        ):
            """
            Generate a comprehensive analysis report for a paper.
            
            Combines:
            - Paper explanation
            - Visual analysis (if available)
            - Citation analysis
            - Q&A insights
            
            Returns the full report as JSON with markdown content.
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import ReportGeneratorAgent
                
                # Get explanation
                explanation_result = self.orchestrator.explain_paper(paper, level)
                explanation = explanation_result.content if explanation_result else None
                
                # Get visual summary
                visual_summary = None
                if hasattr(paper, 'images') and paper.images:
                    try:
                        visual_result = self.orchestrator.analyze_visuals(paper)
                        visual_summary = visual_result.metadata
                    except:
                        pass
                
                # Get citation summary
                citation_summary = None
                try:
                    citation_result = self.orchestrator.analyze_citations(paper)
                    citation_summary = citation_result.metadata
                except:
                    pass
                
                # Generate report
                report_agent = ReportGeneratorAgent()
                result = report_agent.process(
                    paper, explanation, visual_summary, citation_summary, None
                )
                
                return result.to_dict()
                
            except Exception as e:
                logger.error(f"Report generation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/report/{paper_id}/markdown")
        async def get_report_markdown(
            paper_id: str,
            level: str = Query("student", regex="^(eli5|student|expert)$")
        ):
            """Download report as markdown file"""
            from fastapi.responses import PlainTextResponse
            
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import ReportGeneratorAgent
                
                explanation_result = self.orchestrator.explain_paper(paper, level)
                explanation = explanation_result.content if explanation_result else None
                
                report_agent = ReportGeneratorAgent()
                result = report_agent.process(paper, explanation, None, None, None)
                
                return PlainTextResponse(
                    content=result.content,
                    media_type="text/markdown",
                    headers={
                        "Content-Disposition": f'attachment; filename="report_{paper_id}.md"'
                    }
                )
                
            except Exception as e:
                logger.error(f"Markdown report error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/report/{paper_id}/slides")
        async def get_slides(paper_id: str):
            """Generate slide deck outline for paper"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import ReportGeneratorAgent
                
                # Get explanation for content
                explanation_result = self.orchestrator.explain_paper(paper, "student")
                explanation = explanation_result.content if explanation_result else None
                
                report_agent = ReportGeneratorAgent()
                slides = report_agent.generate_slides(paper, explanation)
                
                return {
                    "paper_id": paper_id,
                    "paper_title": paper.title,
                    "slides_markdown": slides
                }
                
            except Exception as e:
                logger.error(f"Slides generation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        # ====================
        # DEEP RESEARCH (GPT-Researcher style)
        # ====================
        
        @self.app.post("/research")
        async def start_research(request: Dict[str, Any] = Body(...)):
            """
            Start a deep research task on a topic.
            
            This GPT-Researcher-style workflow:
            1. Decomposes topic into sub-questions
            2. Searches arXiv and Semantic Scholar
            3. Analyzes found papers
            4. Generates comprehensive literature review
            
            Request body:
            {
                "topic": "attention mechanisms in transformers",
                "max_papers": 15  (optional)
            }
            
            Returns task_id to track progress.
            """
            topic = request.get("topic")
            if not topic:
                raise HTTPException(status_code=400, detail="Topic is required")
            
            max_papers = request.get("max_papers", 15)
            
            try:
                from backend.agents import DeepResearchOrchestrator
                
                orchestrator = DeepResearchOrchestrator()
                result = orchestrator.research(topic, max_papers=max_papers)
                
                return {
                    "task_id": result.task_id,
                    "topic": result.topic,
                    "status": result.status.value,
                    "papers_found": len(result.papers_found),
                    "papers_analyzed": len(result.papers_analyzed),
                    "literature_review": result.literature_review.to_dict() if result.literature_review else None
                }
                
            except Exception as e:
                logger.error(f"Deep research error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/research/plan")
        async def plan_research(request: Dict[str, Any] = Body(...)):
            """
            Plan research without executing (dry run).
            Returns sub-questions and search queries.
            """
            topic = request.get("topic")
            if not topic:
                raise HTTPException(status_code=400, detail="Topic is required")
            
            try:
                from backend.agents import ResearchPlannerAgent
                
                planner = ResearchPlannerAgent()
                result = planner.process(topic)
                
                return {
                    "topic": topic,
                    "plan": result.metadata
                }
                
            except Exception as e:
                logger.error(f"Research planning error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/research/search")
        async def search_papers(request: Dict[str, Any] = Body(...)):
            """
            Search for papers across multiple sources.
            
            Request body:
            {
                "queries": ["transformer attention", "self-attention mechanism"],
                "max_per_query": 5,
                "max_total": 20
            }
            """
            queries = request.get("queries", [])
            if not queries:
                raise HTTPException(status_code=400, detail="Queries are required")
            
            max_per_query = request.get("max_per_query", 5)
            max_total = request.get("max_total", 20)
            
            try:
                from backend.agents import WebCrawlerAgent
                
                crawler = WebCrawlerAgent()
                result = crawler.process(
                    queries=queries,
                    max_results_per_query=max_per_query,
                    max_total=max_total
                )
                
                return result.to_dict()
                
            except Exception as e:
                logger.error(f"Paper search error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/research/synthesize")
        async def synthesize_papers(request: Dict[str, Any] = Body(...)):
            """
            Synthesize papers into a literature review.
            
            Request body:
            {
                "topic": "research topic",
                "papers": [
                    {"title": "...", "abstract": "...", "year": 2024},
                    ...
                ]
            }
            """
            topic = request.get("topic")
            papers = request.get("papers", [])
            
            if not topic or not papers:
                raise HTTPException(status_code=400, detail="Topic and papers are required")
            
            try:
                from backend.agents import SynthesisAgent
                
                synthesizer = SynthesisAgent()
                result = synthesizer.process(topic, papers)
                
                return {
                    "topic": topic,
                    "papers_analyzed": len(papers),
                    "literature_review": result.content,
                    "metadata": result.metadata
                }
                
            except Exception as e:
                logger.error(f"Synthesis error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        # ====================
        # DIAGRAM GENERATION
        # ====================
        
        @self.app.get("/diagrams/{paper_id}")
        async def get_paper_diagrams(paper_id: str):
            """
            Generate visual Mermaid.js diagrams explaining the paper.
            
            Returns:
            - Architecture diagram (model/system structure)
            - Concept map (key concepts and relationships)
            - Pipeline diagram (processing flow)
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import DiagramGeneratorAgent, DiagramType
                
                generator = DiagramGeneratorAgent()
                result = generator.process(
                    paper_text=paper.full_text if hasattr(paper, 'full_text') else "",
                    paper_id=paper_id,
                    paper_title=paper.title,
                    diagram_types=[DiagramType.ARCHITECTURE, DiagramType.CONCEPT_MAP, DiagramType.PIPELINE]
                )
                
                return {
                    "paper_id": paper_id,
                    "paper_title": paper.title,
                    "diagrams": result.metadata.get("diagrams", []),
                    "message": result.content
                }
                
            except Exception as e:
                logger.error(f"Diagram generation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/diagrams/{paper_id}/{diagram_type}")
        async def get_specific_diagram(
            paper_id: str,
            diagram_type: str = Query(..., regex="^(architecture|pipeline|concept_map)$")
        ):
            """Generate a specific type of diagram for a paper"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import DiagramGeneratorAgent, DiagramType
                
                type_map = {
                    "architecture": DiagramType.ARCHITECTURE,
                    "pipeline": DiagramType.PIPELINE,
                    "concept_map": DiagramType.CONCEPT_MAP
                }
                
                generator = DiagramGeneratorAgent()
                result = generator.process(
                    paper_text=paper.full_text if hasattr(paper, 'full_text') else "",
                    paper_id=paper_id,
                    paper_title=paper.title,
                    diagram_types=[type_map[diagram_type]]
                )
                
                diagrams = result.metadata.get("diagrams", [])
                return diagrams[0] if diagrams else {"error": "Could not generate diagram"}
                
            except Exception as e:
                logger.error(f"Diagram generation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        # ====================
        # EQUATION EXPLANATION
        # ====================
        
        @self.app.get("/equations/{paper_id}")
        async def get_paper_equations(paper_id: str, max_equations: int = Query(10, ge=1, le=50)):
            """
            Extract and explain all equations in a paper.
            
            Returns for each equation:
            - Original LaTeX
            - Plain English explanation
            - Variable meanings
            - Numerical examples
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import EquationExplainerAgent
                
                explainer = EquationExplainerAgent()
                paper_text = paper.full_text if hasattr(paper, 'full_text') else ""
                
                explanations = explainer.explain_all_equations(paper_text, max_equations)
                
                return {
                    "paper_id": paper_id,
                    "total_equations": len(explanations),
                    "equations": [e.to_dict() for e in explanations]
                }
                
            except Exception as e:
                logger.error(f"Equation extraction error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/equations/explain")
        async def explain_single_equation(request: Dict[str, Any] = Body(...)):
            """
            Explain a specific equation.
            
            Request body:
            {
                "equation": "E = mc^2",
                "context": "From a physics paper about relativity"
            }
            """
            equation = request.get("equation")
            context = request.get("context", "")
            
            if not equation:
                raise HTTPException(status_code=400, detail="Equation is required")
            
            try:
                from backend.agents import EquationExplainerAgent
                
                explainer = EquationExplainerAgent()
                explanation = explainer.explain_equation(equation, context)
                
                return explanation.to_dict()
                
            except Exception as e:
                logger.error(f"Equation explanation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        # ====================
        # WRITING ASSISTANT (Phase 17)
        # ====================
        
        @self.app.post("/write/lit-review")
        async def generate_literature_review(request: Dict[str, Any] = Body(...)):
            """
            Generate a literature review from multiple papers.
            
            Request body:
            {
                "paper_ids": ["id1", "id2", ...],
                "topic": "Machine Learning for NLP",
                "style": "thematic" | "chronological" | "methodological"
            }
            """
            paper_ids = request.get("paper_ids", [])
            topic = request.get("topic", "Research Topic")
            style = request.get("style", "thematic")
            
            if not paper_ids:
                raise HTTPException(status_code=400, detail="paper_ids required")
            
            try:
                from backend.agents import WritingAssistantAgent, ReviewStyle
                
                # Gather paper data
                papers = []
                for pid in paper_ids:
                    if pid in self.processed_papers:
                        paper = self.processed_papers[pid]
                        papers.append({
                            "id": pid,
                            "title": paper.title if hasattr(paper, 'title') else "Unknown",
                            "abstract": paper.abstract if hasattr(paper, 'abstract') else "",
                            "authors": paper.authors if hasattr(paper, 'authors') else [],
                            "year": paper.year if hasattr(paper, 'year') else 2020
                        })
                
                if not papers:
                    raise HTTPException(status_code=404, detail="No valid papers found")
                
                agent = WritingAssistantAgent()
                review_style = ReviewStyle(style) if style in ["thematic", "chronological", "methodological", "theoretical"] else ReviewStyle.THEMATIC
                review = agent.generate_literature_review(papers, topic, review_style)
                
                return review.to_dict()
                
            except Exception as e:
                logger.error(f"Literature review error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/write/cite-suggest")
        async def suggest_citations(request: Dict[str, Any] = Body(...)):
            """
            Suggest citations for a draft.
            
            Request body:
            {
                "draft_text": "Your draft text needing citations...",
                "paper_ids": ["id1", "id2", ...] (available papers to cite)
            }
            """
            draft = request.get("draft_text", "")
            paper_ids = request.get("paper_ids", [])
            
            if not draft:
                raise HTTPException(status_code=400, detail="draft_text required")
            
            try:
                from backend.agents import WritingAssistantAgent
                
                # Gather available papers
                papers = []
                for pid in paper_ids or list(self.processed_papers.keys())[:20]:
                    if pid in self.processed_papers:
                        paper = self.processed_papers[pid]
                        papers.append({
                            "id": pid,
                            "title": paper.title if hasattr(paper, 'title') else "",
                            "abstract": paper.abstract if hasattr(paper, 'abstract') else "",
                            "authors": paper.authors if hasattr(paper, 'authors') else [],
                            "year": paper.year if hasattr(paper, 'year') else 2020
                        })
                
                agent = WritingAssistantAgent()
                suggestions = agent.suggest_citations(draft, papers)
                
                return {
                    "suggestions": [s.to_dict() for s in suggestions],
                    "count": len(suggestions)
                }
                
            except Exception as e:
                logger.error(f"Citation suggestion error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/write/abstract")
        async def generate_abstract(request: Dict[str, Any] = Body(...)):
            """
            Generate abstract versions from a draft.
            
            Request body:
            {
                "draft_text": "Your paper draft...",
                "paper_type": "research" | "review" | "method"
            }
            """
            draft = request.get("draft_text", "")
            paper_type = request.get("paper_type", "research")
            
            if not draft:
                raise HTTPException(status_code=400, detail="draft_text required")
            
            try:
                from backend.agents import WritingAssistantAgent
                
                agent = WritingAssistantAgent()
                abstract = agent.generate_abstract(draft, paper_type)
                
                return abstract.to_dict()
                
            except Exception as e:
                logger.error(f"Abstract generation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/write/{paper_id}/methodology")
        async def extract_methodology(paper_id: str):
            """
            Extract a methodology template from a paper.
            
            Returns a reusable template with:
            - Approach type
            - Data collection method
            - Preprocessing steps
            - Model architecture
            - Training procedure
            - Evaluation metrics
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                from backend.agents import WritingAssistantAgent
                
                agent = WritingAssistantAgent()
                paper_data = {
                    "id": paper_id,
                    "title": paper.title if hasattr(paper, 'title') else "",
                    "abstract": paper.abstract if hasattr(paper, 'abstract') else "",
                    "text": paper.full_text if hasattr(paper, 'full_text') else ""
                }
                
                template = agent.extract_methodology_template(paper_data)
                
                return template.to_dict()
                
            except Exception as e:
                logger.error(f"Methodology extraction error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/write/visualize")
        async def visualize_results(request: Dict[str, Any] = Body(...)):
            """
            Generate visualizations for experimental results.
            
            Request body:
            {
                "data": {
                    "comparison": {"Method A": 0.85, "Method B": 0.92},
                    "metrics": {"Accuracy": 0.92, "F1": 0.89}
                },
                "chart_types": ["bar", "line"]
            }
            """
            data = request.get("data", {})
            chart_types = request.get("chart_types", ["bar"])
            
            if not data:
                raise HTTPException(status_code=400, detail="data required")
            
            try:
                from backend.agents import WritingAssistantAgent
                
                agent = WritingAssistantAgent()
                viz = agent.visualize_results(data, chart_types)
                
                return viz.to_dict()
                
            except Exception as e:
                logger.error(f"Visualization error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        # ====================
        # PERSONALIZED LEARNING (Phase 19)
        # ====================
        
        @self.app.get("/learn/{user_id}/profile")
        async def get_user_profile(user_id: str):
            """Get user's knowledge profile."""
            try:
                from backend.agents import UserProfileAgent
                
                agent = UserProfileAgent()
                profile = agent.get_or_create_profile(user_id)
                return profile.to_dict()
            except Exception as e:
                logger.error(f"Profile error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/learn/{user_id}/track")
        async def track_concept(user_id: str, request: Dict[str, Any] = Body(...)):
            """
            Track user's understanding of a concept.
            
            Request body:
            {
                "concept": "attention mechanism",
                "understood": true
            }
            """
            concept = request.get("concept", "")
            understood = request.get("understood", True)
            
            if not concept:
                raise HTTPException(status_code=400, detail="concept required")
            
            try:
                from backend.agents import UserProfileAgent
                
                agent = UserProfileAgent()
                agent.track_concept(user_id, concept, understood)
                
                return {"status": "tracked", "concept": concept, "understood": understood}
            except Exception as e:
                logger.error(f"Track concept error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/learn/{user_id}/review")
        async def get_spaced_repetition(user_id: str, limit: int = Query(10, ge=1, le=50)):
            """Get concepts due for spaced repetition review."""
            try:
                from backend.agents import UserProfileAgent
                
                agent = UserProfileAgent()
                items = agent.get_spaced_repetition_items(user_id, limit)
                
                return {
                    "user_id": user_id,
                    "due_items": [i.to_dict() for i in items],
                    "count": len(items)
                }
            except Exception as e:
                logger.error(f"Spaced repetition error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/learn/{user_id}/adapt")
        async def adapt_explanation(user_id: str, request: Dict[str, Any] = Body(...)):
            """
            Get an explanation adapted to user's knowledge level.
            
            Request body:
            {
                "paper_abstract": "...",
                "explanation": "Original explanation...",
                "concepts": ["attention", "transformer"]
            }
            """
            try:
                from backend.agents import UserProfileAgent
                
                agent = UserProfileAgent()
                adapted = agent.adapt_explanation(
                    user_id=user_id,
                    paper_abstract=request.get("paper_abstract", ""),
                    original_explanation=request.get("explanation", ""),
                    paper_concepts=request.get("concepts", [])
                )
                
                return adapted.to_dict()
            except Exception as e:
                logger.error(f"Adapt explanation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/learn/{user_id}/analytics")
        async def get_learning_analytics(user_id: str):
            """Get reading analytics for a user."""
            try:
                from backend.agents import UserProfileAgent
                
                agent = UserProfileAgent()
                analytics = agent.get_reading_analytics(user_id)
                
                return analytics
            except Exception as e:
                logger.error(f"Analytics error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/learn/{user_id}/recommend")
        async def recommend_papers(user_id: str, request: Dict[str, Any] = Body(...)):
            """
            Get paper recommendations based on user profile.
            
            Request body:
            {
                "paper_ids": ["id1", "id2", ...],  # Papers to consider
                "limit": 5
            }
            """
            paper_ids = request.get("paper_ids", list(self.processed_papers.keys()))
            limit = request.get("limit", 5)
            
            try:
                from backend.agents import UserProfileAgent
                
                # Build paper list
                papers = []
                for pid in paper_ids[:50]:
                    if pid in self.processed_papers:
                        paper = self.processed_papers[pid]
                        papers.append({
                            "id": pid,
                            "title": paper.title if hasattr(paper, 'title') else "",
                            "abstract": paper.abstract if hasattr(paper, 'abstract') else "",
                            "concepts": []
                        })
                
                agent = UserProfileAgent()
                recommendations = agent.recommend_papers(user_id, papers, limit)
                
                return {
                    "user_id": user_id,
                    "recommendations": [r.to_dict() for r in recommendations]
                }
            except Exception as e:
                logger.error(f"Recommendation error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        # ====================
        # ADVANCED SEARCH (Phase 20)
        # ====================
        
        @self.app.post("/search/parse")
        async def parse_nl_query(request: Dict[str, Any] = Body(...)):
            """
            Parse a natural language search query.
            
            Request body:
            {
                "query": "papers about attention in vision from 2020-2023"
            }
            """
            query = request.get("query", "")
            
            if not query:
                raise HTTPException(status_code=400, detail="query required")
            
            try:
                from backend.agents import AdvancedSearchAgent
                
                agent = AdvancedSearchAgent()
                parsed = agent.parse_query(query)
                
                return parsed.to_dict()
            except Exception as e:
                logger.error(f"Query parse error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/search/faceted")
        async def faceted_search(request: Dict[str, Any] = Body(...)):
            """
            Search with faceted filtering.
            
            Request body:
            {
                "query": "attention mechanisms",
                "filters": {
                    "year": ["2022", "2023"],
                    "topic": ["nlp"]
                }
            }
            """
            query = request.get("query", "")
            
            try:
                from backend.agents import AdvancedSearchAgent
                
                agent = AdvancedSearchAgent()
                parsed = agent.parse_query(query)
                
                # Build paper list from processed papers
                papers = []
                for pid, paper in list(self.processed_papers.items())[:100]:
                    papers.append({
                        "id": pid,
                        "title": paper.title if hasattr(paper, 'title') else "",
                        "abstract": paper.abstract if hasattr(paper, 'abstract') else "",
                        "year": paper.year if hasattr(paper, 'year') else 2020,
                        "authors": paper.authors if hasattr(paper, 'authors') else []
                    })
                
                result = agent.search_with_facets(papers, parsed)
                
                return result.to_dict()
            except Exception as e:
                logger.error(f"Faceted search error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/search/save")
        async def save_search(request: Dict[str, Any] = Body(...)):
            """
            Save a search for later use.
            
            Request body:
            {
                "user_id": "user123",
                "name": "My Search",
                "query": "attention mechanisms",
                "alert_enabled": true
            }
            """
            user_id = request.get("user_id", "")
            name = request.get("name", "")
            query = request.get("query", "")
            
            if not all([user_id, name, query]):
                raise HTTPException(status_code=400, detail="user_id, name, and query required")
            
            try:
                from backend.agents import AdvancedSearchAgent
                
                agent = AdvancedSearchAgent()
                saved = agent.save_search(
                    user_id=user_id,
                    name=name,
                    query=query,
                    alert_enabled=request.get("alert_enabled", False),
                    alert_frequency=request.get("alert_frequency", "weekly")
                )
                
                return saved.to_dict()
            except Exception as e:
                logger.error(f"Save search error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/search/saved/{user_id}")
        async def get_saved_searches(user_id: str):
            """Get all saved searches for a user."""
            try:
                from backend.agents import AdvancedSearchAgent
                
                agent = AdvancedSearchAgent()
                searches = agent.get_saved_searches(user_id)
                
                return {
                    "user_id": user_id,
                    "searches": [s.to_dict() for s in searches]
                }
            except Exception as e:
                logger.error(f"Get saved searches error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        # ====================
        # DOMAIN SPECIALIZATION (Feature #10)
        # ====================
        
        @self.app.get("/domain/{paper_id}/detect")
        async def detect_domain(paper_id: str):
            """Detect the primary domain of a paper."""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            try:
                from backend.agents import DomainSpecializerAgent
                
                paper = self.processed_papers[paper_id]
                agent = DomainSpecializerAgent()
                domain, confidence = agent.detect_domain(paper)
                
                return {
                    "paper_id": paper_id,
                    "domain": domain.value,
                    "confidence": confidence
                }
            except Exception as e:
                logger.error(f"Domain detection error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/domain/{domain_type}/vocabulary")
        async def get_domain_vocabulary(domain_type: str):
            """Get vocabulary for a specific domain."""
            try:
                from backend.agents import DomainSpecializerAgent, DomainType
                
                # Parse domain type
                try:
                    domain = DomainType(domain_type)
                except ValueError:
                    raise HTTPException(status_code=400, detail=f"Unknown domain: {domain_type}")
                
                agent = DomainSpecializerAgent()
                vocab = agent.get_vocabulary(domain)
                
                return vocab.to_dict()
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Vocabulary error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/domain/{paper_id}/explain")
        async def domain_explain(
            paper_id: str,
            audience: str = Query("student", regex="^(beginner|student|researcher|expert)$")
        ):
            """Get domain-specialized explanation for a paper."""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            try:
                from backend.agents import DomainSpecializerAgent
                
                paper = self.processed_papers[paper_id]
                agent = DomainSpecializerAgent()
                explanation = agent.explain_with_domain_context(paper, audience)
                
                return explanation.to_dict()
            except Exception as e:
                logger.error(f"Domain explain error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/domain/{paper_id}/training-data")
        async def generate_training_data(paper_id: str, num_examples: int = Query(5, ge=1, le=20)):
            """Generate training examples from a paper for fine-tuning."""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            try:
                from backend.agents import DomainSpecializerAgent
                
                paper = self.processed_papers[paper_id]
                agent = DomainSpecializerAgent()
                examples = agent.generate_training_examples(paper, num_examples)
                
                return {
                    "paper_id": paper_id,
                    "examples": [e.to_dict() for e in examples],
                    "count": len(examples)
                }
            except Exception as e:
                logger.error(f"Training data error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/domain/training/stats")
        async def get_training_stats():
            """Get statistics about collected training data."""
            try:
                from backend.training.domain_finetuning import DomainTrainingManager
                
                manager = DomainTrainingManager()
                stats = manager.get_dataset_stats()
                
                return stats
            except Exception as e:
                logger.error(f"Training stats error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/domain/training/collect")
        async def collect_training_example(request: Dict[str, Any] = Body(...)):
            """
            Add a training example for fine-tuning.
            
            Request body:
            {
                "domain": "machine_learning",
                "input_text": "What is backpropagation?",
                "output_text": "Backpropagation is...",
                "task_type": "explanation"
            }
            """
            domain = request.get("domain", "")
            input_text = request.get("input_text", "")
            output_text = request.get("output_text", "")
            
            if not all([domain, input_text, output_text]):
                raise HTTPException(status_code=400, detail="domain, input_text, and output_text required")
            
            try:
                from backend.training.domain_finetuning import DomainTrainingManager
                
                manager = DomainTrainingManager()
                example_id = manager.add_example(
                    domain=domain,
                    input_text=input_text,
                    output_text=output_text,
                    task_type=request.get("task_type", "explanation"),
                    metadata=request.get("metadata", {})
                )
                
                return {"status": "collected", "example_id": example_id}
            except Exception as e:
                logger.error(f"Training collect error: {e}")
                raise HTTPException(status_code=500, detail=str(e))

    
    def setup_websocket_routes(self):
        """Setup WebSocket routes for real-time updates"""
        
        @self.app.websocket("/ws/{paper_id}")
        async def websocket_endpoint(websocket: WebSocket, paper_id: str):
            await websocket.accept()
            self.active_websockets[paper_id] = websocket
            
            try:
                while True:
                    await websocket.receive_text()
            except WebSocketDisconnect:
                if paper_id in self.active_websockets:
                    del self.active_websockets[paper_id]
        
        # ====================
        # REAL-TIME COLLABORATION (Phase 18)
        # ====================
        
        @self.app.websocket("/ws/collab/{paper_id}")
        async def collab_websocket(websocket: WebSocket, paper_id: str, user_id: str = "", user_name: str = "Anonymous"):
            """
            Real-time collaboration WebSocket.
            
            Supports:
            - Presence tracking
            - Cursor synchronization
            - Annotation sync
            - Comment notifications
            """
            try:
                from backend.collab_ws_manager import collab_manager
                
                await collab_manager.connect(websocket, paper_id, user_id or f"user_{id(websocket)}", user_name)
                
                try:
                    while True:
                        data = await websocket.receive_json()
                        event_type = data.get("type")
                        
                        if event_type == "cursor":
                            await collab_manager.update_cursor(
                                paper_id=paper_id,
                                user_id=data.get("user_id", user_id),
                                user_name=data.get("user_name", user_name),
                                section=data.get("section", ""),
                                offset=data.get("offset", 0)
                            )
                        elif event_type == "annotation":
                            await collab_manager.add_annotation(
                                paper_id=paper_id,
                                user_id=data.get("user_id", user_id),
                                user_name=data.get("user_name", user_name),
                                content=data.get("content", ""),
                                section=data.get("section", ""),
                                start_offset=data.get("start_offset", 0),
                                end_offset=data.get("end_offset", 0)
                            )
                        elif event_type == "reply":
                            await collab_manager.add_reply(
                                paper_id=paper_id,
                                annotation_id=data.get("annotation_id"),
                                user_id=data.get("user_id", user_id),
                                user_name=data.get("user_name", user_name),
                                content=data.get("content", "")
                            )
                        elif event_type == "resolve":
                            await collab_manager.resolve_annotation(
                                paper_id=paper_id,
                                annotation_id=data.get("annotation_id"),
                                user_id=data.get("user_id", user_id)
                            )
                            
                except WebSocketDisconnect:
                    await collab_manager.disconnect(paper_id, user_id or f"user_{id(websocket)}", websocket)
                    
            except Exception as e:
                logger.error(f"Collaboration WebSocket error: {e}")
        
        @self.app.get("/collab/{paper_id}/presence")
        async def get_presence(paper_id: str):
            """Get users currently viewing a paper."""
            try:
                from backend.collab_ws_manager import collab_manager
                
                presence = collab_manager.get_presence(paper_id)
                return {
                    "paper_id": paper_id,
                    "users": [p.to_dict() for p in presence],
                    "count": len(presence)
                }
            except Exception as e:
                logger.error(f"Presence error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/collab/{paper_id}/cursors")
        async def get_cursors(paper_id: str):
            """Get all cursor positions for a paper."""
            try:
                from backend.collab_ws_manager import collab_manager
                
                cursors = collab_manager.get_cursors(paper_id)
                return {
                    "paper_id": paper_id,
                    "cursors": [c.to_dict() for c in cursors]
                }
            except Exception as e:
                logger.error(f"Cursors error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/collab/{paper_id}/annotations")
        async def get_collab_annotations(paper_id: str):
            """Get all collaborative annotations for a paper."""
            try:
                from backend.collab_ws_manager import collab_manager
                
                annotations = collab_manager.get_annotations(paper_id)
                return {
                    "paper_id": paper_id,
                    "annotations": [a.to_dict() for a in annotations],
                    "count": len(annotations)
                }
            except Exception as e:
                logger.error(f"Annotations error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/collab/{paper_id}/history")
        async def get_version_history(paper_id: str, limit: int = Query(50, ge=1, le=200)):
            """Get version history for a paper's collaborative edits."""
            try:
                from backend.collab_ws_manager import collab_manager
                
                history = collab_manager.get_version_history(paper_id, limit)
                return {
                    "paper_id": paper_id,
                    "versions": [v.to_dict() for v in history],
                    "count": len(history)
                }
            except Exception as e:
                logger.error(f"Version history error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
    
    async def broadcast_status(self, paper_id: str, stage: str, progress: float, message: str):
        """Broadcast status update"""
        status = ProcessingStatus(
            paper_id=paper_id,
            stage=stage,
            progress=progress,
            message=message,
            timestamp=datetime.now()
        )
        
        if paper_id in self.active_websockets:
            try:
                await self.active_websockets[paper_id].send_json(status.to_dict())
            except Exception as e:
                logger.error(f"Broadcast error: {e}")
    
    async def process_paper(
        self,
        paper_id: str,
        file_path: Path,
        fetch_metadata: Optional[Dict[str, Any]] = None
    ):
        """Process uploaded/fetched paper"""
        try:
            await self.broadcast_status(paper_id, "processing", 0.1, "Starting...")
            
            # Extract from PDF
            await self.broadcast_status(paper_id, "extraction", 0.3, "Extracting text...")
            paper_data = await self.pdf_processor.process_pdf(file_path)
            
            # Extract images
            await self.broadcast_status(paper_id, "extraction", 0.5, "Extracting figures...")
            images = await self.image_extractor.extract_images(file_path)
            
            # Merge with fetch metadata if available
            title = paper_data.get("title") or (fetch_metadata.get("title") if fetch_metadata else "Untitled")
            authors = paper_data.get("authors") or (fetch_metadata.get("authors") if fetch_metadata else [])
            abstract = paper_data.get("abstract") or (fetch_metadata.get("abstract") if fetch_metadata else "")
            
            # Create paper object
            paper = Paper(
                id=paper_id,
                title=title,
                authors=authors,
                abstract=abstract,
                text=paper_data.get("text", ""),
                pages=paper_data.get("pages", []),
                images=images,
                metadata=paper_data.get("metadata", {}),
                upload_time=datetime.now()
            )
            
            # Store
            self.processed_papers[paper_id] = paper
            
            # Add to vector store
            await self.broadcast_status(paper_id, "indexing", 0.8, "Creating search index...")
            await self.vector_store.add_paper(paper)
            
            await self.broadcast_status(paper_id, "completed", 1.0, "Ready!")
            logger.info(f"Processed paper: {title}")
            
        except Exception as e:
            logger.error(f"Processing error: {e}")
            await self.broadcast_status(paper_id, "error", 0, str(e))


# Create app instance
app_instance = ResearchPaperExplainerApp()
app = app_instance.app

if __name__ == "__main__":
    uvicorn.run("main_v2:app", host="0.0.0.0", port=8000, reload=True)
