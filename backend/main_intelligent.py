"""
Intelligent Research Paper Explainer Backend with RAG Q&A
Complete rewrite with automatic model selection and memory management
"""

import os
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
import asyncio
from datetime import datetime
from dataclasses import asdict

# Core imports
from fastapi import FastAPI, HTTPException, UploadFile, File, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import uvicorn

# Local imports
from .model_manager import get_model_manager, TaskType
from .rag_qa import RAGQASystem, QAResponse
from .document_processors import PDFProcessor, ImageExtractor
from .vector_database import VectorStore
from .models import Paper, PageData, PaperMetadata

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Request/Response Models
class QuestionRequest(BaseModel):
    question: str
    use_history: bool = True

class QAResponseModel(BaseModel):
    question: str
    answer: str
    relevant_chunks: List[str]
    confidence: float
    sources: List[str]

class IntelligentPaperExplainerApp:
    """
    Intelligent Paper Explainer with:
    - Automatic model selection based on GPU/RAM
    - RAG-based Q&A system
    - Memory-efficient model management
    - Vision-language analysis
    """
    
    def __init__(self):
        self.app = FastAPI(
            title="Intelligent Research Paper Explainer",
            description="AI-powered paper analysis with RAG-based Q&A",
            version="2.0.0"
        )
        
        # Initialize core components
        logger.info("Initializing Intelligent Paper Explainer...")
        
        self.pdf_processor = PDFProcessor()
        self.image_extractor = ImageExtractor()
        self.vector_store = VectorStore()
        
        # Initialize intelligent model manager
        self.model_manager = get_model_manager()
        logger.info("Model manager initialized with selected models:")
        for task_type, model_info in self.model_manager.get_all_selected_models().items():
            if model_info:
                logger.info(f"  {task_type}: {model_info['name']}")
        
        # Initialize RAG Q&A system
        self.qa_system = RAGQASystem(self.vector_store)
        
        # Storage
        self.processed_papers: Dict[str, Paper] = {}
        self.active_websockets: Dict[str, WebSocket] = {}
        
        # Setup app
        self.setup_cors()
        self.setup_routes()
        
        logger.info("✅ Intelligent Paper Explainer ready!")
    
    def setup_cors(self):
        """Configure CORS"""
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    
    def setup_routes(self):
        """Setup all API routes"""
        
        @self.app.get("/")
        async def root():
            return {
                "message": "Intelligent Research Paper Explainer API",
                "version": "2.0.0",
                "features": [
                    "Automatic model selection",
                    "RAG-based Q&A",
                    "Vision-language analysis",
                    "Memory-efficient processing"
                ],
                "models": self.model_manager.get_all_selected_models()
            }
        
        @self.app.post("/upload")
        async def upload_paper(file: UploadFile = File(...)):
            """Upload and process a research paper"""
            try:
                if not file.filename.lower().endswith('.pdf'):
                    raise HTTPException(status_code=400, detail="Only PDF files supported")
                
                # Create paper ID
                paper_id = f"paper_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{len(self.processed_papers)}"
                
                # Save file
                temp_dir = Path("data/temp")
                temp_dir.mkdir(parents=True, exist_ok=True)
                temp_file = temp_dir / f"{paper_id}.pdf"
                
                content = await file.read()
                with open(temp_file, 'wb') as f:
                    f.write(content)
                
                # Process paper asynchronously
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
                        "status": "processed"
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
            return paper.to_dict()
        
        @self.app.post("/qa/{paper_id}")
        async def ask_question(paper_id: str, request: QuestionRequest):
            """
            Ask a question about a paper using RAG
            
            This endpoint:
            1. Retrieves relevant paper chunks using vector similarity
            2. Generates answer using LLM with retrieved context
            3. Maintains conversation history
            4. Provides source attribution
            """
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                # Use RAG system to answer question
                qa_response: QAResponse = self.qa_system.answer_question(
                    paper=paper,
                    question=request.question,
                    use_conversation_history=request.use_history
                )
                
                return QAResponseModel(
                    question=qa_response.question,
                    answer=qa_response.answer,
                    relevant_chunks=qa_response.relevant_chunks,
                    confidence=qa_response.confidence,
                    sources=qa_response.sources
                )
                
            except Exception as e:
                logger.error(f"Q&A error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/qa/{paper_id}/suggestions")
        async def get_suggested_questions(paper_id: str):
            """Get suggested questions for a paper"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            suggestions = self.qa_system.get_suggested_questions(paper)
            
            return {"suggestions": suggestions}
        
        @self.app.delete("/qa/{paper_id}/history")
        async def clear_conversation_history(paper_id: str):
            """Clear conversation history for a paper"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            self.qa_system.clear_conversation(paper_id)
            return {"message": "Conversation history cleared"}
        
        @self.app.post("/analyze/{paper_id}")
        async def analyze_paper(paper_id: str):
            """Analyze paper with vision and text models"""
            if paper_id not in self.processed_papers:
                raise HTTPException(status_code=404, detail="Paper not found")
            
            paper = self.processed_papers[paper_id]
            
            try:
                # Generate simple explanation using LLM
                simple_explanation = await self._generate_simple_explanation(paper)
                
                # Unload model to free memory
                self.model_manager.unload_model(TaskType.TEXT_GENERATION)
                
                return {
                    "paper_id": paper_id,
                    "simple_explanation": simple_explanation,
                    "status": "completed"
                }
                
            except Exception as e:
                logger.error(f"Analysis error: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/system/info")
        async def get_system_info():
            """Get system information and selected models"""
            return {
                "gpu": self.model_manager.resources.gpu_name,
                "vram_total_gb": round(self.model_manager.resources.gpu_total_vram_gb, 2),
                "vram_free_gb": round(self.model_manager.resources.gpu_free_vram_gb, 2),
                "ram_total_gb": round(self.model_manager.resources.cpu_ram_total_gb, 2),
                "ram_free_gb": round(self.model_manager.resources.cpu_ram_free_gb, 2),
                "selected_models": self.model_manager.get_all_selected_models()
            }
    
    async def process_paper(self, paper_id: str, file_path: Path):
        """Process uploaded paper"""
        try:
            logger.info(f"Processing paper: {paper_id}")
            
            # Extract text and metadata
            paper_data = await self.pdf_processor.process_pdf(file_path)
            
            # Extract images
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
            
            # Store paper
            self.processed_papers[paper_id] = paper
            
            # Add to vector store
            await self.vector_store.add_paper(paper)
            
            # Index for Q&A
            self.qa_system.index_paper_for_qa(paper)
            
            logger.info(f"✅ Paper {paper_id} processed successfully")
            
        except Exception as e:
            logger.error(f"Error processing paper {paper_id}: {e}")
    
    async def _generate_simple_explanation(self, paper: Paper) -> str:
        """Generate simple explanation using LLM"""
        llm = self.model_manager.load_model_for_task(TaskType.TEXT_GENERATION)
        
        if not llm:
            return "Model not available for explanation generation."
        
        tokenizer = llm["tokenizer"]
        model = llm["model"]
        
        prompt = f"""You are an expert at explaining research papers in simple language.

Paper Title: {paper.title}
Authors: {', '.join(paper.authors[:5])}
Abstract: {paper.abstract[:500]}...

Provide a simple, easy-to-understand explanation of this research paper that anyone can understand. Focus on:
1. What problem does it solve?
2. What did they do?
3. What did they find?
4. Why does it matter?

Keep it conversational and avoid jargon.

Explanation:"""
        
        try:
            inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=1024)
            
            if model.device.type == "cuda":
                inputs = {k: v.to("cuda") for k, v in inputs.items()}
            
            outputs = model.generate(
                **inputs,
                max_new_tokens=300,
                temperature=0.7,
                do_sample=True,
                top_p=0.9,
                pad_token_id=tokenizer.eos_token_id
            )
            
            explanation = tokenizer.decode(outputs[0][inputs['input_ids'].shape[1]:], skip_special_tokens=True)
            return explanation.strip()
            
        except Exception as e:
            logger.error(f"Error generating explanation: {e}")
            return "Error generating explanation."


# Create and configure the application
app = IntelligentPaperExplainerApp().app

if __name__ == "__main__":
    uvicorn.run(
        "main_intelligent:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )
