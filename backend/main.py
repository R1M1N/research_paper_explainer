"""
Research Paper Explainer Backend
Comprehensive system for explaining and comparing research papers using AI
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
import uvicorn

# AI and ML imports
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
from sentence_transformers import SentenceTransformer
import torch

# Document processing imports
import PyMuPDF as fitz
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

class ResearchPaperExplainerApp:
    """Main application class for the research paper explainer"""
    
    def __init__(self):
        self.app = FastAPI(
            title="Research Paper Explainer",
            description="AI-powered research paper analysis and comparison tool",
            version="1.0.0"
        )
        
        # Initialize components
        self.pdf_processor = PDFProcessor()
        self.image_extractor = ImageExtractor()
        self.vector_store = VectorStore()
        
        # Initialize AI agents
        self.simple_explainer = SimpleExplainerAgent()
        self.technical_explainer = TechnicalExplainerAgent()
        self.vlm_agent = VLMAnalysisAgent()
        self.comparison_agent = ComparisonAgent()
        self.qa_agent = QAAgent()
        
        # Storage for processed papers and analyses
        self.processed_papers: Dict[str, Paper] = {}
        self.active_websockets: Dict[str, WebSocket] = {}
        
        # Setup CORS
        self.setup_cors()
        
        # Setup routes
        self.setup_routes()
        self.setup_websocket_routes()
        
        # Setup static files
        self.setup_static_files()
        
        logger.info("Research Paper Explainer App initialized")
    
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