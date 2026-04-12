"""
QA (Question-Answering) Agent

Enhanced RAG-based agent for answering questions about papers:
- Semantic chunking for better context retrieval
- Citation-backed answers with source attribution
- Conversation memory for follow-up questions
- Suggested questions generation
"""

import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from .base import BaseAgent, AgentResponse
from ..models import Paper
from ..model_manager import TaskType, get_model_manager

logger = logging.getLogger(__name__)


@dataclass
class QAContext:
    """Context for Q&A including relevant chunks and conversation history"""
    chunks: List[Dict[str, Any]]
    history: List[Dict[str, str]]
    paper_metadata: Dict[str, Any]


class QAAgent(BaseAgent):
    """
    Agent for answering questions about papers using RAG.
    
    Features:
    - Vector similarity retrieval of relevant chunks
    - Citation-backed answers
    - Conversation memory (last 5 exchanges)
    - Suggested follow-up questions
    """
    
    # System prompt for Q&A
    SYSTEM_PROMPT = """You are a helpful research assistant that answers questions about academic papers.

Your responses should:
1. Be accurate and grounded in the paper content provided
2. Cite specific sections or pages when possible (e.g., "According to Section 3...")
3. Admit when information is not available in the provided context
4. Be concise but comprehensive
5. Use the conversation history to understand follow-up questions

Format:
- Start with a direct answer
- Provide supporting details from the paper
- End with a source reference if applicable

If the question cannot be answered from the provided context, say: "Based on the available paper content, I cannot find information about [topic]. The paper might discuss this in a section not included in my context, or it may not be covered."
"""
    
    def __init__(self, vector_store=None):
        super().__init__(name="QAAgent")
        self.vector_store = vector_store
        self.conversation_history: Dict[str, List[Dict[str, str]]] = {}
        self.max_history = 5
    
    def process(
        self,
        paper: Paper,
        question: str,
        use_history: bool = True,
        top_k: int = 5
    ) -> AgentResponse:
        """
        Answer a question about a paper.
        
        Args:
            paper: Paper object
            question: User's question
            use_history: Whether to include conversation history
            top_k: Number of relevant chunks to retrieve
            
        Returns:
            AgentResponse with answer and sources
        """
        logger.info(f"Answering question about paper '{paper.title}': {question[:50]}...")
        
        try:
            # Get relevant chunks
            relevant_chunks = self._retrieve_relevant_chunks(paper, question, top_k)
            
            # Get conversation history
            history = []
            if use_history and paper.id in self.conversation_history:
                history = self.conversation_history[paper.id][-self.max_history:]
            
            # Build context
            context = self._build_context(paper, relevant_chunks, history)
            
            # Build user prompt
            user_prompt = self._build_prompt(paper, question, context)
            
            # Generate answer
            answer = self.generate_text(
                prompt=user_prompt,
                system_prompt=self.SYSTEM_PROMPT,
                max_new_tokens=1024,
                temperature=0.5,  # Lower temp for factual answers
                task_type=TaskType.TEXT_GENERATION
            )
            
            # Update conversation history
            self._update_history(paper.id, question, answer)
            
            # Extract source info
            sources = self._extract_sources(relevant_chunks)
            
            return AgentResponse(
                content=answer,
                metadata={
                    "paper_id": paper.id,
                    "paper_title": paper.title,
                    "question": question,
                    "num_chunks_used": len(relevant_chunks),
                    "history_used": use_history
                },
                sources=sources,
                confidence=self._calculate_confidence(relevant_chunks)
            )
            
        except Exception as e:
            logger.error(f"Error answering question: {e}")
            return AgentResponse(
                content="I encountered an error trying to answer your question. Please try rephrasing or ask a different question.",
                metadata={"paper_id": paper.id, "error": str(e)},
                sources=[],
                confidence=0.0
            )
        
        finally:
            self.cleanup()
    
    def _retrieve_relevant_chunks(
        self,
        paper: Paper,
        question: str,
        top_k: int
    ) -> List[Dict[str, Any]]:
        """Retrieve the most relevant chunks for a question"""
        # If we have a vector store, use it
        if self.vector_store:
            try:
                import asyncio
                # search_chunks takes (query, top_k) - paper filtering done via results
                chunks = asyncio.get_event_loop().run_until_complete(
                    self.vector_store.search_chunks(question, top_k * 2)
                )
                # Filter to only chunks from this paper
                paper_chunks = [c for c in chunks if c.get('paper_id') == paper.paper_id]
                # Reformat to expected structure
                return [
                    {
                        'content': c.get('text', ''),
                        'page': c.get('page_number', 0),
                        'section': 'content',
                        'score': c.get('score', 0)
                    }
                    for c in paper_chunks[:top_k]
                ]
            except Exception as e:
                logger.warning(f"Vector search failed: {e}")
        
        # Fallback: simple text chunking
        chunks = self._simple_chunk_paper(paper)
        
        # Score chunks by keyword overlap (simple fallback)
        question_words = set(question.lower().split())
        scored_chunks = []
        for chunk in chunks:
            chunk_words = set(chunk['content'].lower().split())
            overlap = len(question_words & chunk_words)
            scored_chunks.append((overlap, chunk))
        
        scored_chunks.sort(key=lambda x: x[0], reverse=True)
        return [chunk for _, chunk in scored_chunks[:top_k]]
    
    def _simple_chunk_paper(self, paper: Paper, chunk_size: int = 500, overlap: int = 50) -> List[Dict[str, Any]]:
        """Simple text chunking fallback"""
        text = paper.text if hasattr(paper, 'text') and paper.text else paper.abstract or ""
        chunks = []
        
        for i in range(0, len(text), chunk_size - overlap):
            chunk_text = text[i:i + chunk_size]
            if chunk_text.strip():
                chunks.append({
                    'content': chunk_text,
                    'start_char': i,
                    'page': i // 3000 + 1,  # Rough page estimate
                    'section': 'unknown'
                })
        
        return chunks
    
    def _build_context(
        self,
        paper: Paper,
        chunks: List[Dict[str, Any]],
        history: List[Dict[str, str]]
    ) -> str:
        """Build the context string for the LLM"""
        context_parts = []
        
        # Add paper metadata
        context_parts.append(f"Paper Title: {paper.title}")
        context_parts.append(f"Authors: {', '.join(paper.authors) if paper.authors else 'Unknown'}")
        context_parts.append("")
        
        # Add relevant chunks
        context_parts.append("RELEVANT PAPER SECTIONS:")
        for i, chunk in enumerate(chunks, 1):
            page_info = f"(Page {chunk.get('page', 'N/A')})" if chunk.get('page') else ""
            section_info = f"[{chunk.get('section', 'Content')}]" if chunk.get('section') else ""
            context_parts.append(f"\n--- Chunk {i} {section_info} {page_info} ---")
            context_parts.append(chunk['content'])
        
        # Add conversation history
        if history:
            context_parts.append("\n\nPREVIOUS CONVERSATION:")
            for exchange in history:
                context_parts.append(f"User: {exchange['question']}")
                context_parts.append(f"Assistant: {exchange['answer'][:200]}...")
        
        return "\n".join(context_parts)
    
    def _build_prompt(self, paper: Paper, question: str, context: str) -> str:
        """Build the user prompt"""
        return f"""Based on the following paper content, please answer the question.

{context}

---

QUESTION: {question}

Please provide a helpful, accurate answer based on the paper content above. If the information is not available in the provided context, say so."""
    
    def _update_history(self, paper_id: str, question: str, answer: str):
        """Update conversation history for a paper"""
        if paper_id not in self.conversation_history:
            self.conversation_history[paper_id] = []
        
        self.conversation_history[paper_id].append({
            'question': question,
            'answer': answer
        })
        
        # Keep only last N exchanges
        if len(self.conversation_history[paper_id]) > self.max_history:
            self.conversation_history[paper_id] = self.conversation_history[paper_id][-self.max_history:]
    
    def _extract_sources(self, chunks: List[Dict[str, Any]]) -> List[str]:
        """Extract source references from chunks"""
        sources = []
        for chunk in chunks:
            page = chunk.get('page')
            section = chunk.get('section')
            if page:
                source = f"Page {page}"
                if section and section != 'unknown':
                    source += f" ({section})"
                if source not in sources:
                    sources.append(source)
        return sources
    
    def _calculate_confidence(self, chunks: List[Dict[str, Any]]) -> float:
        """Calculate confidence score based on retrieved chunks"""
        if not chunks:
            return 0.3
        
        # More chunks = higher confidence (up to a point)
        chunk_factor = min(len(chunks) / 5, 1.0)
        
        # Average chunk length factor
        avg_length = sum(len(c.get('content', '')) for c in chunks) / len(chunks)
        length_factor = min(avg_length / 300, 1.0)
        
        return 0.5 + (chunk_factor * 0.3) + (length_factor * 0.2)
    
    def clear_history(self, paper_id: str):
        """Clear conversation history for a paper"""
        if paper_id in self.conversation_history:
            del self.conversation_history[paper_id]
            logger.info(f"Cleared conversation history for paper {paper_id}")
    
    def get_suggested_questions(self, paper: Paper) -> List[str]:
        """Generate suggested questions based on paper content"""
        suggestions = []
        
        # Default suggestions based on common paper structure
        default_suggestions = [
            f"What is the main contribution of this paper?",
            f"What methodology does this paper use?",
            f"What are the key findings or results?",
            f"What are the limitations of this research?",
            f"How does this work compare to previous research?",
        ]
        
        # If we have abstract, generate custom suggestions
        if hasattr(paper, 'abstract') and paper.abstract:
            try:
                prompt = f"""Given this research paper abstract, suggest 3 specific questions a reader might want to ask about this paper:

ABSTRACT: {paper.abstract[:1000]}

Generate exactly 3 questions, one per line. Make them specific to this paper's content."""
                
                response = self.generate_text(
                    prompt=prompt,
                    max_new_tokens=200,
                    temperature=0.7
                )
                
                # Parse questions from response
                lines = response.strip().split('\n')
                for line in lines:
                    line = line.strip()
                    if line and '?' in line:
                        # Clean up numbering
                        clean = line.lstrip('0123456789.-) ').strip()
                        if clean:
                            suggestions.append(clean)
                
                self.cleanup()
            except Exception as e:
                logger.warning(f"Error generating custom suggestions: {e}")
        
        # Combine custom + default, limit to 5
        all_suggestions = suggestions[:3] + default_suggestions[:2]
        return all_suggestions[:5]
