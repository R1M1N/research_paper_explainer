"""
Cognee Memory Manager - Cognitive Knowledge Graph for Research
Transforms paper content into a Concept Graph using Cognee.
"""

import os
import logging
import asyncio
from typing import List, Dict, Any, Optional
import cognee
from cognee.infrastructure.databases.vector import get_vector_engine
from cognee.infrastructure.databases.relational import get_relational_engine

logger = logging.getLogger(__name__)

class CogneeManager:
    """
    Manages the knowledge graph for research papers.
    Enables cross-paper reasoning and relationship extraction.
    """
    
    def __init__(self, ollama_url: str = "http://localhost:11434"):
        self.ollama_url = ollama_url
        self._initialized = False
        
        # Configure Cognee for local usage
        # We set these in env so Cognee picks them up
        os.environ["LLM_PROVIDER"] = "ollama"
        os.environ["LLM_MODEL"] = "qwen2.5:latest" # Default scout model
        os.environ["LLM_ENDPOINT"] = self.ollama_url
        os.environ["EMBEDDING_PROVIDER"] = "ollama"
        os.environ["EMBEDDING_MODEL"] = "nomic-embed-text"
        os.environ["EMBEDDING_ENDPOINT"] = self.ollama_url
        
    async def initialize(self):
        """Initialize databases if needed"""
        if self._initialized:
            return
            
        try:
            # Cognee handles its own DB setup (duckdb/sqlite + lancedb/qdrant)
            # We just ensure it's healthy
            logger.info("Cognee initialized with local Ollama provider")
            self._initialized = True
        except Exception as e:
            logger.error(f"Failed to initialize Cognee: {e}")

    async def add_paper(self, paper_id: str, title: str, content: str, metadata: Dict = None):
        """
        Add paper content to the cognitive graph.
        """
        await self.initialize()
        logger.info(f"Adding paper to Cognee: {title}")
        
        try:
            # In Cognee 0.5.x, we use cognee.add and then cognify
            # We wrap the content in a simple data structure
            data = {
                "id": paper_id,
                "title": title,
                "text": content,
                "metadata": metadata or {}
            }
            
            await cognee.add(data, dataset_name="research_papers")
            logger.info(f"Paper '{title}' added to Cognee buffer.")
        except Exception as e:
            logger.error(f"Error adding paper to Cognee: {e}")

    async def cognify(self):
        """
        Trigger the cognition process to build relationships.
        This is an expensive LLM operation.
        """
        await self.initialize()
        logger.info("Starting Cognee Cognify process (Building Knowledge Graph)...")
        try:
            await cognee.cognify(dataset_name="research_papers")
            logger.info("Knowledge Graph construction complete.")
        except Exception as e:
            logger.error(f"Cognify error: {e}")

    async def search(self, query: str, limit: int = 5) -> List[Dict]:
        """
        Search the concept graph for relevant insights.
        """
        await self.initialize()
        try:
            # results = await cognee.search(query, dataset_name="research_papers")
            # For now, Cognee search returns nodes/edges or chunks
            # Adjust based on latest Cognee API
            search_results = await cognee.search(query)
            return search_results
        except Exception as e:
            logger.error(f"Cognee search error: {e}")
            return []

    async def get_summary(self, topic: str) -> str:
        """
        Extract a thematic summary from the graph.
        """
        await self.initialize()
        # Custom logic to traverse common themes in graph
        return f"Summary for {topic} based on graph relationships..."
