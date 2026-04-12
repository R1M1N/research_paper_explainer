"""
Retrieval Tool

Provides vector similarity search and hybrid retrieval for paper chunks.
Used by QAAgent for context retrieval.
"""

import logging
from typing import List, Dict, Any, Optional
import numpy as np

logger = logging.getLogger(__name__)


class RetrievalTool:
    """
    Tool for retrieving relevant paper chunks using vector similarity.
    
    Supports:
    - Vector similarity search (via VectorStore)
    - Keyword matching fallback
    - Hybrid retrieval (vector + keyword)
    """
    
    def __init__(self, vector_store=None, embedding_model=None):
        self.vector_store = vector_store
        self.embedding_model = embedding_model
        logger.info("RetrievalTool initialized")
    
    def search(
        self,
        paper_id: str,
        query: str,
        top_k: int = 5,
        method: str = "vector"
    ) -> List[Dict[str, Any]]:
        """
        Search for relevant chunks.
        
        Args:
            paper_id: ID of the paper to search within
            query: Search query
            top_k: Number of results to return
            method: 'vector', 'keyword', or 'hybrid'
            
        Returns:
            List of relevant chunks with metadata
        """
        if method == "vector":
            return self._vector_search(paper_id, query, top_k)
        elif method == "keyword":
            return self._keyword_search(paper_id, query, top_k)
        else:  # hybrid
            return self._hybrid_search(paper_id, query, top_k)
    
    def _vector_search(
        self,
        paper_id: str,
        query: str,
        top_k: int
    ) -> List[Dict[str, Any]]:
        """Vector similarity search"""
        if not self.vector_store:
            logger.warning("No vector store available, falling back to keyword search")
            return self._keyword_search(paper_id, query, top_k)
        
        try:
            # Get query embedding
            if self.embedding_model:
                query_embedding = self.embedding_model.encode(query)
            else:
                # Try to get embedding from vector store
                query_embedding = self.vector_store.get_embedding(query)
            
            # Search in vector store
            results = self.vector_store.search_by_paper(
                paper_id=paper_id,
                query_embedding=query_embedding,
                top_k=top_k
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Vector search failed: {e}")
            return self._keyword_search(paper_id, query, top_k)
    
    def _keyword_search(
        self,
        paper_id: str,
        query: str,
        top_k: int
    ) -> List[Dict[str, Any]]:
        """Simple keyword-based search (fallback)"""
        if not self.vector_store:
            return []
        
        try:
            # Get all chunks for this paper
            chunks = self.vector_store.get_paper_chunks(paper_id)
            
            # Score by keyword overlap
            query_words = set(query.lower().split())
            scored_chunks = []
            
            for chunk in chunks:
                content = chunk.get('content', '').lower()
                chunk_words = set(content.split())
                
                # Calculate overlap score
                overlap = len(query_words & chunk_words)
                if overlap > 0:
                    scored_chunks.append((overlap, chunk))
            
            # Sort by score and return top_k
            scored_chunks.sort(key=lambda x: x[0], reverse=True)
            return [chunk for _, chunk in scored_chunks[:top_k]]
            
        except Exception as e:
            logger.error(f"Keyword search failed: {e}")
            return []
    
    def _hybrid_search(
        self,
        paper_id: str,
        query: str,
        top_k: int
    ) -> List[Dict[str, Any]]:
        """Hybrid search combining vector and keyword results"""
        # Get both result sets
        vector_results = self._vector_search(paper_id, query, top_k)
        keyword_results = self._keyword_search(paper_id, query, top_k)
        
        # Merge and deduplicate
        seen_ids = set()
        merged = []
        
        # Interleave results, preferring vector
        for v, k in zip(vector_results + [None] * top_k, keyword_results + [None] * top_k):
            if v and v.get('id') not in seen_ids:
                seen_ids.add(v.get('id'))
                merged.append(v)
            if k and k.get('id') not in seen_ids:
                seen_ids.add(k.get('id'))
                merged.append(k)
            
            if len(merged) >= top_k:
                break
        
        return merged[:top_k]
    
    def index_paper(
        self,
        paper_id: str,
        chunks: List[Dict[str, Any]]
    ) -> bool:
        """
        Index paper chunks in the vector store.
        
        Args:
            paper_id: Paper ID
            chunks: List of chunk dicts with 'content' key
            
        Returns:
            Success status
        """
        if not self.vector_store:
            logger.warning("No vector store available for indexing")
            return False
        
        try:
            # Generate embeddings for chunks
            if self.embedding_model:
                for chunk in chunks:
                    chunk['embedding'] = self.embedding_model.encode(chunk['content'])
            
            # Add to vector store
            self.vector_store.add_paper_chunks(paper_id, chunks)
            logger.info(f"Indexed {len(chunks)} chunks for paper {paper_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to index paper: {e}")
            return False
