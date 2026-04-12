"""
Synthetic Brain: Vectorized Thought Storage for Infinite Iteration Research

This module implements a persistent memory system that allows the AI to:
1. Store insights (thoughts) as embeddings in a dedicated vector index
2. Query its own past reasoning across sessions
3. Build knowledge graphs of research findings
4. Track research goals and progress
"""

import logging
import json
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path
import chromadb
from chromadb.config import Settings

logger = logging.getLogger(__name__)

class ThoughtMemory:
    """
    Persistent thought storage using vector embeddings.
    
    Unlike VectorStore (which stores paper content), this stores the AI's
    own insights, conclusions, and intermediate reasoning states.
    """
    
    def __init__(self, persist_dir: str = "./data/thought_memory"):
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize ChromaDB for thought storage
        self.client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Collections for different thought types
        self.insights = self.client.get_or_create_collection("insights")
        self.comparisons = self.client.get_or_create_collection("comparisons")
        self.hypotheses = self.client.get_or_create_collection("hypotheses")
        self.conclusions = self.client.get_or_create_collection("conclusions")
        
        logger.info(f"💭 Thought Memory initialized at {self.persist_dir}")
    
    def store_insight(
        self,
        content: str,
        paper_id: str,
        iteration: int,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Store a single insight/thought with automatic vectorization.
        
        Args:
            content: The insight text
            paper_id: Which paper this relates to
            iteration: Which iteration produced this
            metadata: Additional context
            
        Returns:
            Unique ID of stored thought
        """
        thought_id = f"{paper_id}_iter{iteration}_{datetime.now().timestamp()}"
        
        meta = {
            "paper_id": paper_id,
            "iteration": iteration,
            "timestamp": datetime.now().isoformat(),
            "type": "insight"
        }
        if metadata:
            meta.update(metadata)
        
        # ChromaDB auto-generates embeddings
        self.insights.add(
            documents=[content],
            metadatas=[meta],
            ids=[thought_id]
        )
        
        logger.debug(f"Stored insight: {thought_id}")
        return thought_id
    
    def store_comparison(
        self,
        paper_a: str,
        paper_b: str,
        comparison_text: str,
        winner: Optional[str] = None
    ) -> str:
        """Store a comparison between two papers/approaches"""
        comp_id = f"comp_{paper_a}_vs_{paper_b}_{datetime.now().timestamp()}"
        
        self.comparisons.add(
            documents=[comparison_text],
            metadatas=[{
                "paper_a": paper_a,
                "paper_b": paper_b,
                "winner": winner or "undefined",
                "timestamp": datetime.now().isoformat()
            }],
            ids=[comp_id]
        )
        
        return comp_id
    
    def query_past_thoughts(
        self,
        query: str,
        n_results: int = 5,
        thought_type: str = "insights"
    ) -> List[Dict[str, Any]]:
        """
        Query the AI's own memory.
        
        Example: "What did I conclude about hierarchical chunking?"
        
        Returns:
            List of past thoughts ranked by relevance
        """
        collection = getattr(self, thought_type, self.insights)
        
        results = collection.query(
            query_texts=[query],
            n_results=n_results
        )
        
        thoughts = []
        if results['documents']:
            for i, doc in enumerate(results['documents'][0]):
                thoughts.append({
                    'content': doc,
                    'metadata': results['metadatas'][0][i],
                    'distance': results['distances'][0][i] if 'distances' in results else None
                })
        
        logger.info(f"Retrieved {len(thoughts)} past thoughts for: {query[:50]}...")
        return thoughts
    
    def create_condensed_state(
        self,
        paper_id: str,
        start_iter: int,
        end_iter: int
    ) -> Dict[str, Any]:
        """
        Create a condensed summary of thoughts from iteration range.
        
        This is the "Memory Flush & Refresh" mechanism.
        Returns a compressed state that can replace N iterations.
        """
        # Get all thoughts from this iteration range
        all_thoughts = self.insights.get(
            where={
                "$and": [
                    {"paper_id": paper_id},
                    {"iteration": {"$gte": start_iter}},
                    {"iteration": {"$lte": end_iter}}
                ]
            }
        )
        
        if not all_thoughts['documents']:
            return {"summary": "No thoughts in range", "key_insights": []}
        
        # Extract key insights (simplified - in production, use LLM to summarize)
        key_insights = all_thoughts['documents'][:10]  # Top 10 most important
        
        condensed = {
            "paper_id": paper_id,
            "iteration_range": f"{start_iter}-{end_iter}",
            "total_thoughts": len(all_thoughts['documents']),
            "key_insights": key_insights,
            "timestamp": datetime.now().isoformat()
        }
        
        # Store the condensed state itself
        condensed_id = f"condensed_{paper_id}_{start_iter}_{end_iter}"
        self.conclusions.add(
            documents=[json.dumps(condensed)],
            metadatas=[{"type": "condensed_state", "paper_id": paper_id}],
            ids=[condensed_id]
        )
        
        logger.info(f"Created condensed state for iterations {start_iter}-{end_iter}")
        return condensed
    
    def get_research_timeline(self, paper_id: str) -> List[Dict[str, Any]]:
        """Get chronological view of research on a paper"""
        results = self.insights.get(
            where={"paper_id": paper_id}
        )
        
        if not results['documents']:
            return []
        
        timeline = []
        for i, doc in enumerate(results['documents']):
            timeline.append({
                'iteration': results['metadatas'][i].get('iteration', 0),
                'content': doc,
                'timestamp': results['metadatas'][i].get('timestamp')
            })
        
        # Sort by iteration
        timeline.sort(key=lambda x: x['iteration'])
        return timeline
    
    def clear_paper_memory(self, paper_id: str):
        """Clear all thoughts related to a specific paper"""
        # ChromaDB doesn't support easy deletion by metadata, so we track IDs
        results = self.insights.get(where={"paper_id": paper_id})
        if results['ids']:
            self.insights.delete(ids=results['ids'])
        
        logger.info(f"Cleared memory for paper: {paper_id}")
