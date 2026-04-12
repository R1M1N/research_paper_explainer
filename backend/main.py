"""
Research Paper Explainer Backend
Comprehensive system for explaining and comparing research papers using AI.

Integrated with zenith_cortex MissionController (Batch 2.1) for autonomous,
self-healing research workflows via the MissionBridge adapter.
"""

import os
import logging
from pathlib import Path
from typing import Dict, List, Optional, Union, Any
import asyncio
import aiofiles
import tempfile
from dataclasses import dataclass, asdict
from datetime import datetime

# Core imports
from fastapi import FastAPI, HTTPException, UploadFile, File, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import uvicorn

# AI and ML imports
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
from sentence_transformers import SentenceTransformer
import torch

# Document processing imports
import fitz  # PyMuPDF
import pdfplumber
from PIL import Image
import cv2
import numpy as np

# Vector database imports
import faiss
import chromadb

# Local imports
from .agents import SimpleExplainerAgent, TechnicalExplainerAgent, VLMAnalysisAgent, ComparisonAgent, QAAgent
from .document_processors import PDFProcessor, ImageExtractor
from .vector_database import VectorStore
from .models import Paper, AnalysisResult, ComparisonResult

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ProcessingStatus:
    """Track processing status for real-time updates"""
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

# =========================================================================
# REQUEST / RESPONSE MODELS for the Mission Controller API
# =========================================================================

class ResearchRequest(BaseModel):
    """Request body for starting a research mission."""
    query: str = Field(..., description="Natural language research query")
    max_time_seconds: Optional[float] = Field(
        None, description="Maximum mission runtime in seconds"
    )
    max_api_calls: Optional[int] = Field(
        None, description="Maximum API calls budget"
    )
    max_concurrent_actions: Optional[int] = Field(
        None, description="Maximum concurrent actions"
    )
    auto_heal: Optional[bool] = Field(
        True, description="Enable self-healing on failures"
    )


class ResearchPaperExplainerApp:
    """Main application class for the research paper explainer"""
    
    def __init__(self):
        self.app = FastAPI(
            title="Research Paper Explainer",
            description=(
                "AI-powered research paper analysis and comparison tool. "
                "Powered by zenith_cortex MissionController for autonomous, "
                "self-healing research workflows."
            ),
            version="2.0.0"
        )
        
        # Initialize components
        self.pdf_processor = PDFProcessor()
        self.image_extractor = ImageExtractor()
        self.vector_store = VectorStore()
        
        # Initialize AI agents (paper analysis — existing pipeline)
        self.simple_explainer = SimpleExplainerAgent()
        self.technical_explainer = TechnicalExplainerAgent()
        self.vlm_agent = VLMAnalysisAgent()
        self.comparison_agent = ComparisonAgent()
        self.qa_agent = QAAgent()
        
        # Storage for processed papers and analyses
        self.processed_papers: Dict[str, Paper] = {}
        self.active_websockets: Dict[str, WebSocket] = {}
        
        # ── Zenith Cortex: MissionBridge (lazy-loaded) ──────────────────
        self._mission_bridge = None
        
        # Setup CORS
        self.setup_cors()
        
        # Setup routes
        self.setup_routes()
        self.setup_research_routes()     # NEW: MissionController routes
        self.setup_websocket_routes()
        self.setup_mission_ws_routes()   # NEW: Mission WebSocket
        
        # Setup static files
        self.setup_static_files()
        
        # Register shutdown handler
        @self.app.on_event("shutdown")
        async def _shutdown():
            if self._mission_bridge:
                await self._mission_bridge.shutdown()
        
        logger.info("Research Paper Explainer App initialized (v2.0 + MissionController)")
    
    # =====================================================================
    # MISSION BRIDGE (LAZY)
    # =====================================================================
    
    @property
    def mission_bridge(self):
        """Lazy-initialize the MissionBridge on first access."""
        if self._mission_bridge is None:
            from .mission_bridge import MissionBridge
            self._mission_bridge = MissionBridge()
            logger.info("🌐 MissionBridge initialized via lazy property")
        return self._mission_bridge
    
    def setup_cors(self):
        """Configure CORS middleware"""
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    
    def setup_routes(self):
        """Setup HTTP routes"""
        
        @self.app.get("/")
        async def root():
            return {"message": "Research Paper Explainer API", "version": "1.0.0"}
        
        @self.app.post("/upload")
        async def upload_paper(file: UploadFile = File(...)):
            """Upload and process a research paper"""
            try:
                # Validate file type
                if not file.filename.lower().endswith('.pdf'):
                    raise HTTPException(status_code=400, detail="Only PDF files are supported")
                
                # Create unique paper ID
                paper_id = f"paper_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{len(self.processed_papers)}"
                
                # Save uploaded file temporarily
                temp_dir = Path("data/temp")
                temp_dir.mkdir(parents=True, exist_ok=True)
                temp_file = temp_dir / f"{paper_id}.pdf"
                
                async with aiofiles.open(temp_file, 'wb') as f:
                    content = await file.read()
                    await f.write(content)
                
                # Start processing pipeline
                asyncio.create_task(self.process_paper(paper_id, temp_file))
                
                return {
                    "paper_id": paper_id,
                    "filename": file.filename,
                    "status": "processing",
                    "message": "Paper uploaded successfully. Processing has started."
                }
                
            except Exception as e:
                logger.error(f"Error uploading paper: {str(e)}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/analyze/{paper_id}")
        async def analyze_paper(paper_id: str):
            """Perform comprehensive analysis of a paper"""
            try:
                if paper_id not in self.processed_papers:
                    raise HTTPException(status_code=404, detail="Paper not found")
                
                paper = self.processed_papers[paper_id]
                
                # Send progress update
                await self.broadcast_status(paper_id, "analysis", 0.2, "Starting analysis...")
                
                # Generate simple explanation
                await self.broadcast_status(paper_id, "analysis", 0.4, "Generating simple explanation...")
                simple_result = await self.simple_explainer.explain(paper)
                
                # Generate technical explanation
                await self.broadcast_status(paper_id, "analysis", 0.6, "Generating technical explanation...")
                technical_result = await self.technical_explainer.explain(paper)
                
                # Analyze diagrams and figures
                await self.broadcast_status(paper_id, "analysis", 0.8, "Analyzing diagrams and figures...")
                vlm_results = await self.vlm_agent.analyze_images(paper.images)
                
                # Create comprehensive analysis result
                analysis_result = AnalysisResult(
                    paper_id=paper_id,
                    simple_explanation=simple_result,
                    technical_explanation=technical_result,
                    diagram_analysis=vlm_results,
                    metadata={
                        "processing_time": (datetime.now() - paper.upload_time).total_seconds(),
                        "pages_analyzed": len(paper.pages),
                        "diagrams_found": len(paper.images)
                    }
                )
                
                await self.broadcast_status(paper_id, "completed", 1.0, "Analysis completed successfully!")
                
                return analysis_result.to_dict()
                
            except Exception as e:
                logger.error(f"Error analyzing paper {paper_id}: {str(e)}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/compare/{paper_id1}/{paper_id2}")
        async def compare_papers(paper_id1: str, paper_id2: str):
            """Compare two research papers"""
            try:
                if paper_id1 not in self.processed_papers or paper_id2 not in self.processed_papers:
                    raise HTTPException(status_code=404, detail="One or both papers not found")
                
                paper1 = self.processed_papers[paper_id1]
                paper2 = self.processed_papers[paper_id2]
                
                # Perform comparison
                comparison_result = await self.comparison_agent.compare(paper1, paper2)
                
                return comparison_result.to_dict()
                
            except Exception as e:
                logger.error(f"Error comparing papers {paper_id1} and {paper_id2}: {str(e)}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/papers")
        async def list_papers():
            """List all processed papers"""
            return {
                "papers": [
                    {
                        "paper_id": paper_id,
                        "title": paper.title,
                        "authors": paper.authors,
                        "upload_time": paper.upload_time.isoformat(),
                        "status": "processed" if paper_id in self.processed_papers else "unknown"
                    }
                    for paper_id, paper in self.processed_papers.items()
                ]
            }
        
        @self.app.get("/paper/{paper_id}")
        async def get_paper(paper_id: str):
            """Get processed paper details"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            return paper.to_dict()
    
    # =================================================================
    # RESEARCH ROUTES — MissionController-powered (Batch 2.1)
    # =================================================================
    
    def setup_research_routes(self):
        """Setup routes for the autonomous research pipeline."""
        
        @self.app.post("/research", tags=["research"])
        async def start_research(req: ResearchRequest):
            """
            Start an autonomous research mission.
            
            The MissionController decomposes the query into a goal tree,
            plans actions via MCTS, executes them with self-healing,
            and learns from the results.
            
            Returns immediately with a mission_id for tracking.
            """
            try:
                # Build config overrides from request
                overrides = {}
                if req.max_time_seconds is not None:
                    overrides["max_time_seconds"] = req.max_time_seconds
                if req.max_api_calls is not None:
                    overrides["max_api_calls"] = req.max_api_calls
                if req.max_concurrent_actions is not None:
                    overrides["max_concurrent_actions"] = req.max_concurrent_actions
                if req.auto_heal is not None:
                    overrides["auto_heal"] = req.auto_heal
                
                mission_id = await self.mission_bridge.start_mission(
                    query=req.query,
                    config_overrides=overrides if overrides else None,
                )
                
                return {
                    "mission_id": mission_id,
                    "status": "launched",
                    "query": req.query,
                    "message": (
                        "Research mission launched. "
                        "Use GET /research/{mission_id} to track progress."
                    ),
                }
            except Exception as e:
                logger.error(f"Failed to start research mission: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/research/{mission_id}", tags=["research"])
        async def get_research_status(mission_id: str):
            """
            Get the status of a research mission.
            
            Returns progress, completed/failed nodes, and partial results.
            """
            status = self.mission_bridge.get_status(mission_id)
            if status is None:
                raise HTTPException(
                    status_code=404,
                    detail=f"Mission '{mission_id}' not found"
                )
            return status
        
        @self.app.get("/research/{mission_id}/results", tags=["research"])
        async def get_research_results(mission_id: str):
            """
            Get the full results of a completed research mission.
            
            Returns the comprehensive report with all collected data.
            """
            results = self.mission_bridge.get_results(mission_id)
            if results is None:
                # Check if it's still running
                status = self.mission_bridge.get_status(mission_id)
                if status:
                    return {
                        "mission_id": mission_id,
                        "status": status.get("status", "in_progress"),
                        "message": "Mission is still in progress. Results not yet available.",
                        "progress": status.get("progress", 0),
                    }
                raise HTTPException(
                    status_code=404,
                    detail=f"Mission '{mission_id}' not found"
                )
            return results
        
        @self.app.delete("/research/{mission_id}", tags=["research"])
        async def cancel_research(mission_id: str):
            """Cancel a running research mission."""
            cancelled = self.mission_bridge.cancel(mission_id)
            if cancelled:
                return {
                    "mission_id": mission_id,
                    "status": "cancelled",
                    "message": "Mission cancellation initiated.",
                }
            raise HTTPException(
                status_code=404,
                detail=f"No active mission '{mission_id}' found to cancel"
            )
        
        @self.app.get("/research/missions/list", tags=["research"])
        async def list_missions():
            """List all active and recently completed missions."""
            return self.mission_bridge.list_missions()
        
        @self.app.get("/research/statistics", tags=["research"])
        async def get_statistics():
            """Get MissionController statistics (success rates, healing stats, etc.)."""
            return self.mission_bridge.get_statistics()
    
    # =================================================================
    # MISSION WEBSOCKET (Batch 2.1)
    # =================================================================
    
    def setup_mission_ws_routes(self):
        """WebSocket endpoint for real-time mission progress streaming."""
        
        @self.app.websocket("/ws/mission/{mission_id}")
        async def mission_ws(websocket: WebSocket, mission_id: str):
            await websocket.accept()
            logger.info(f"🔌 Mission WebSocket connected: {mission_id}")
            
            try:
                # Send initial status
                status = self.mission_bridge.get_status(mission_id)
                if status:
                    await websocket.send_json({
                        "type": "initial_status",
                        **status,
                    })
                
                # Keep alive and listen for commands
                while True:
                    try:
                        data = await asyncio.wait_for(
                            websocket.receive_text(), timeout=5.0
                        )
                        # Handle client commands
                        if data == "status":
                            status = self.mission_bridge.get_status(mission_id)
                            if status:
                                await websocket.send_json({
                                    "type": "status_update",
                                    **status,
                                })
                            else:
                                await websocket.send_json({
                                    "type": "mission_not_found",
                                    "mission_id": mission_id,
                                })
                        elif data == "cancel":
                            self.mission_bridge.cancel(mission_id)
                            await websocket.send_json({
                                "type": "cancelled",
                                "mission_id": mission_id,
                            })
                        elif data == "results":
                            results = self.mission_bridge.get_results(mission_id)
                            if results:
                                await websocket.send_json({
                                    "type": "results",
                                    **results,
                                })
                    except asyncio.TimeoutError:
                        # Periodic status push
                        status = self.mission_bridge.get_status(mission_id)
                        if status:
                            await websocket.send_json({
                                "type": "heartbeat",
                                "mission_id": mission_id,
                                "status": status.get("status", "unknown"),
                                "progress": status.get("progress", 0),
                            })
                        else:
                            # Mission completed and evicted
                            results = self.mission_bridge.get_results(
                                mission_id
                            )
                            if results:
                                await websocket.send_json({
                                    "type": "mission_complete",
                                    **results,
                                })
                                break
                
            except WebSocketDisconnect:
                logger.info(
                    f"🔌 Mission WebSocket disconnected: {mission_id}"
                )
            except Exception as e:
                logger.error(
                    f"Mission WebSocket error for {mission_id}: {e}"
                )
    
    def setup_websocket_routes(self):
        """Setup WebSocket routes for real-time updates"""
        
        @self.app.websocket("/ws/{paper_id}")
        async def websocket_endpoint(websocket: WebSocket, paper_id: str):
            await websocket.accept()
            self.active_websockets[paper_id] = websocket
            
            try:
                while True:
                    # Keep connection alive and handle any incoming messages
                    data = await websocket.receive_text()
                    
            except WebSocketDisconnect:
                if paper_id in self.active_websockets:
                    del self.active_websockets[paper_id]
    
    async def broadcast_status(self, paper_id: str, stage: str, progress: float, message: str):
        """Broadcast status update to connected websockets"""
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
                logger.error(f"Error broadcasting status: {str(e)}")
    
    async def process_paper(self, paper_id: str, file_path: Path):
        """Process uploaded paper asynchronously"""
        try:
            # Send initial status
            await self.broadcast_status(paper_id, "upload", 0.1, "Processing uploaded file...")
            
            # Extract text and metadata from PDF
            await self.broadcast_status(paper_id, "extraction", 0.3, "Extracting text and metadata...")
            paper_data = await self.pdf_processor.process_pdf(file_path)
            
            # Extract images from PDF
            await self.broadcast_status(paper_id, "extraction", 0.5, "Extracting diagrams and figures...")
            images = await self.image_extractor.extract_images(file_path)
            
            # Create paper object
            paper = Paper(
                paper_id=paper_id,
                title=paper_data["title"],
                authors=paper_data["authors"],
                abstract=paper_data["abstract"],
                text=paper_data["text"],
                pages=paper_data["pages"],
                images=images,
                metadata=paper_data["metadata"],
                upload_time=datetime.now()
            )
            
            # Store processed paper
            self.processed_papers[paper_id] = paper
            
            # Add to vector database for semantic search
            await self.vector_store.add_paper(paper)
            
            await self.broadcast_status(paper_id, "completed", 1.0, "Paper processing completed!")
            
        except Exception as e:
            logger.error(f"Error processing paper {paper_id}: {str(e)}")
            await self.broadcast_status(paper_id, "error", 0, f"Error: {str(e)}")
    
    def setup_static_files(self):
        """Setup static file serving"""
        static_dir = Path("frontend/dist")
        if static_dir.exists():
            self.app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

# Create and configure the application
app = ResearchPaperExplainerApp().app

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )