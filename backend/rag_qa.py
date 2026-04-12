"""
RAG (Retrieval-Augmented Generation) System for Paper Q&A
Provides intelligent question answering with context retrieval
"""

import logging
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
import numpy as np
from pathlib import Path

from .model_manager import get_model_manager, TaskType
from .models import Paper
from .vector_database import VectorStore

logger = logging.getLogger(__name__)

@dataclass
class QAResponse:
    """Response from Q&A system"""
    question: str
    answer: str
    relevant_chunks: List[str]
    confidence: float
    sources: List[str]  # Section names where answer was found

class RAGQASystem:
    """
    RAG-based Question Answering system
    
    Features:
    - Retrieves relevant paper sections using vector similarity
    - Generates answers using LLM with retrieved context
    - Provides source attribution
    - Maintains conversation history for follow-up questions
    """
    
    def __init__(self, vector_store: VectorStore):
        self.vector_store = vector_store
        self.model_manager = get_model_manager()
        self.conversation_history: Dict[str, List[Dict[str, str]]] = {}
        
        # Paper chunks for fine-grained retrieval
        self.paper_chunks: Dict[str, List[Dict[str, Any]]] = {}
    
    def index_paper_for_qa(self, paper: Paper):
        """
        Index a paper for Q&A by chunking it into smaller pieces
        
        Args:
            paper: Paper object to index
        """
        logger.info(f"Indexing paper for Q&A: {paper.paper_id}")
        
        chunks = []
        
        # Chunk the abstract
        if paper.abstract:
            chunks.append({
                "text": paper.abstract,
                "source": "Abstract",
                "page": 0
            })
        
        # Chunk each page with context
        chunk_size = 500  # characters
        overlap = 50  # character overlap between chunks
        
        for page_idx, page in enumerate(paper.pages):
            page_text = page.text
            page_num = page.page_number
            
            # Split into overlapping chunks
            start = 0
            while start < len(page_text):
                end = start + chunk_size
                chunk_text = page_text[start:end]
                
                if chunk_text.strip():
                    chunks.append({
                        "text": chunk_text,
                        "source": f"Page {page_num}",
                        "page": page_num
                    })
                
                start = end - overlap
        
        # Generate embeddings for all chunks
        embedding_model = self.model_manager.load_model_for_task(TaskType.EMBEDDINGS)
        
        if embedding_model:
            chunk_texts = [c["text"] for c in chunks]
            embeddings = embedding_model.encode(chunk_texts, show_progress_bar=False)
            
            # Store chunks with embeddings
            for i, chunk in enumerate(chunks):
                chunk["embedding"] = embeddings[i]
            
            self.paper_chunks[paper.paper_id] = chunks
            logger.info(f"Indexed {len(chunks)} chunks for paper {paper.paper_id}")
        else:
            logger.error("Failed to load embedding model for Q&A indexing")
    
    def answer_question(
        self, 
        paper: Paper, 
        question: str,
        top_k: int = 5,
        use_conversation_history: bool = True
    ) -> QAResponse:
        """
        Answer a question about a paper using RAG
        
        Args:
            paper: Paper to ask about
            question: User's question
            top_k: Number of relevant chunks to retrieve
            use_conversation_history: Whether to use conversation history
            
        Returns:
            QAResponse with answer and sources
        """
        # Index paper if not already done
        if paper.paper_id not in self.paper_chunks:
            self.index_paper_for_qa(paper)
        
        # Retrieve relevant chunks
        relevant_chunks = self._retrieve_relevant_chunks(paper.paper_id, question, top_k)
        
        if not relevant_chunks:
            return QAResponse(
                question=question,
                answer="I couldn't find relevant information to answer this question.",
                relevant_chunks=[],
                confidence=0.0,
                sources=[]
            )
        
        # Generate answer using LLM
        answer, confidence = self._generate_answer(
            paper, 
            question, 
            relevant_chunks,
            use_conversation_history
        )
        
        # Update conversation history
        if paper.paper_id not in self.conversation_history:
            self.conversation_history[paper.paper_id] = []
        
        self.conversation_history[paper.paper_id].append({
            "question": question,
            "answer": answer
        })
        
        # Keep only last 5 exchanges
        if len(self.conversation_history[paper.paper_id]) > 5:
            self.conversation_history[paper.paper_id] = self.conversation_history[paper.paper_id][-5:]
        
        return QAResponse(
            question=question,
            answer=answer,
            relevant_chunks=[c["text"] for c in relevant_chunks],
            confidence=confidence,
            sources=list(set([c["source"] for c in relevant_chunks]))
        )
    
    def _retrieve_relevant_chunks(
        self, 
        paper_id: str, 
        query: str, 
        top_k: int
    ) -> List[Dict[str, Any]]:
        """Retrieve most relevant chunks for a query"""
        if paper_id not in self.paper_chunks:
            return []
        
        # Get query embedding
        embedding_model = self.model_manager.load_model_for_task(TaskType.EMBEDDINGS)
        
        if not embedding_model:
            logger.error("Failed to load embedding model for retrieval")
            return []
        
        query_embedding = embedding_model.encode([query], show_progress_bar=False)[0]
        
        # Calculate similarity with all chunks
        chunks = self.paper_chunks[paper_id]
        similarities = []
        
        for chunk in chunks:
            chunk_embedding = chunk["embedding"]
            similarity = np.dot(query_embedding, chunk_embedding) / (
                np.linalg.norm(query_embedding) * np.linalg.norm(chunk_embedding)
            )
            similarities.append(similarity)
        
        # Get top-k most similar chunks
        top_indices = np.argsort(similarities)[-top_k:][::-1]
        relevant_chunks = [chunks[i] for i in top_indices]
        
        sim_values = [f"{similarities[i]:.3f}" for i in top_indices]
        logger.info(f"Retrieved {len(relevant_chunks)} relevant chunks (similarities: {sim_values})")
        
        return relevant_chunks
    
    def _generate_answer(
        self,
        paper: Paper,
        question: str,
        relevant_chunks: List[Dict[str, Any]],
        use_conversation_history: bool
    ) -> tuple[str, float]:
        """Generate answer using LLM with retrieved context"""
        
        # Load LLM
        llm = self.model_manager.load_model_for_task(TaskType.TEXT_GENERATION)
        
        if not llm:
            logger.error("Failed to load LLM for answer generation")
            return "Unable to generate answer - model not available.", 0.0
        
        tokenizer = llm["tokenizer"]
        model = llm["model"]
        
        # Build context from relevant chunks
        context = "\n\n".join([
            f"[{chunk['source']}]\n{chunk['text']}"
            for chunk in relevant_chunks
        ])
        
        # Build conversation history if requested
        history_text = ""
        if use_conversation_history and paper.paper_id in self.conversation_history:
            history = self.conversation_history[paper.paper_id][-3:]  # Last 3 exchanges
            if history:
                history_text = "\nPrevious conversation:\n"
                for exchange in history:
                    history_text += f"Q: {exchange['question']}\nA: {exchange['answer']}\n\n"
        
        # Create prompt
        prompt = f"""You are an expert research assistant analyzing a research paper.

Paper Title: {paper.title}
Authors: {', '.join(paper.authors[:5])}

Relevant Context from Paper:
{context}
{history_text}
Question: {question}

Based on the paper context provided above, provide a clear, accurate, and comprehensive answer to the question. If the context doesn't contain enough information to fully answer the question, say so explicitly. Always cite which sections (Page numbers) you're referencing.

Answer:"""
        
        # Generate answer
        try:
            inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=2048)
            
            if model.device.type == "cuda":
                inputs = {k: v.to("cuda") for k, v in inputs.items()}
            
            outputs = model.generate(
                **inputs,
                max_new_tokens=512,
                temperature=0.7,
                do_sample=True,
                top_p=0.9,
                pad_token_id=tokenizer.eos_token_id
            )
            
            answer = tokenizer.decode(outputs[0][inputs['input_ids'].shape[1]:], skip_special_tokens=True)
            
            # Estimate confidence based on answer quality (simple heuristic)
            confidence = min(0.9, len(answer.split()) / 100)
            
            return answer.strip(), confidence
            
        except Exception as e:
            logger.error(f"Error generating answer: {e}")
            return "Error generating answer. Please try again.", 0.0
    
    def clear_conversation(self, paper_id: str):
        """Clear conversation history for a paper"""
        if paper_id in self.conversation_history:
            del self.conversation_history[paper_id]
            logger.info(f"Cleared conversation history for {paper_id}")
    
    def get_suggested_questions(self, paper: Paper) -> List[str]:
        """Generate suggested questions based on paper content"""
        suggestions = [
            "What is the main contribution of this paper?",
            "What methodology was used in this research?",
            "What were the key findings or results?",
            "What are the limitations mentioned in the paper?",
            "What future work is suggested?",
        ]
        
        # Could enhance this with actual analysis of paper content
        return suggestions
