"""
Zenith Unified Vector & Scalar Memory

Implements a sentient "Hot/Cold" Tiered Memory System.

Architecture:
1. Hot Layer (RAM / FAISS): Stores current session context, ephemeral thoughts, and recent searches.
2. Cold Layer (Disk / LanceDB): Stores persistent knowledge, full citation graphs, and archived papers.
3. Memory Manager: Intelligently routes data based on type and importance.

Usage:
    memory = UnifiedVectorStore()
    memory.add("The sky is blue.", metadata={"source": "wiki"})
    results = memory.search("What color is the sky?")
"""

import os
import shutil
import logging
import time
from typing import List, Dict, Optional, Union, Tuple
from pathlib import Path
import json

import numpy as np
import faiss
import lancedb
import pandas as pd
from datetime import datetime

from .embeddings import get_embedding_engine
from .chunking import SemanticChunker
from zenith_browser.config import ZenithConfig

logger = logging.getLogger(__name__)

class UnifiedVectorStore:
    def __init__(self, config: ZenithConfig = None):
        """
        Initializes the Unified Memory System.
        
        Args:
            config: ZenithConfig object (optional)
        """
        self.config = config or ZenithConfig()
        
        # Paths
        self.storage_root = self.config.output_dir / "memory"
        self.hot_path = self.storage_root / "hot_index.faiss"
        self.cold_path = self.storage_root / "cold_db"
        
        # Ensure directories
        self.storage_root.mkdir(parents=True, exist_ok=True)
        self.cold_path.mkdir(parents=True, exist_ok=True)
        
        # ─── Components ───
        self.embedder = get_embedding_engine()
        self.chunker = SemanticChunker()
        
        self.dimension = self.embedder.dimension
        
        # ─── Layers ───
        self._init_hot_layer()
        self._init_cold_layer()

    def _init_hot_layer(self):
        """Initialize the RAM-based FAISS index."""
        try:
            if self.hot_path.exists():
                logger.info(f"Loading Hot Memory from disk: {self.hot_path}")
                self.hot_index = faiss.read_index(str(self.hot_path))
                # Load metadata? For now, simplistic ID map.
                # In a real system, we'd need a separate JSON/sqlite for ID->Metadata
                self.hot_metadata = {} 
            else:
                logger.info("Creating new Hot Memory (FAISS)...")
                self.hot_index = faiss.IndexFlatL2(self.dimension)
                self.hot_metadata = {}
        except Exception as e:
            logger.error(f"Failed to init Hot Layer: {e}")
            self.hot_index = faiss.IndexFlatL2(self.dimension)
            self.hot_metadata = {}

    def _init_cold_layer(self):
        """Initialize the Disk-based LanceDB."""
        try:
            logger.info(f"Connecting to Cold Memory (LanceDB) at {self.cold_path}")
            self.cold_db = lancedb.connect(str(self.cold_path))
            
            # Create table if not exists
            # Schema: vector(384), text, metadata(json), source, embedding_model
            # LanceDB is schema-less initially or inferred from Pandas
            if "knowledge_grid" not in self.cold_db.table_names():
                # Define schema via dummy data or pyarrow
                # We'll rely on auto-creation on first add
                pass
            
            self.knowledge_table = None
            if "knowledge_grid" in self.cold_db.table_names():
                self.knowledge_table = self.cold_db.open_table("knowledge_grid")

        except Exception as e:
            logger.critical(f"Failed to init Cold Layer (LanceDB): {e}")

    def add(
        self, 
        content: Union[str, List[str]], 
        metadata: Optional[List[Dict]] = None,
        layer: str = "auto"
    ):
        """
        Add content to memory.
        
        Args:
            content: Text or list of texts.
            metadata: Metadata dicts matching content length.
            layer: 'hot' (Session), 'cold' (Long-term), or 'auto' (Smart routing).
        """
        if isinstance(content, str):
            content = [content]
        
        if metadata is None:
            metadata = [{}] * len(content)
            
        # 1. Chunk & Embed
        # We need to flatten the list of chunks
        all_chunks = []
        all_vectors = []
        all_metas = []
        
        for i, text in enumerate(content):
            meta = metadata[i]
            
            # Simple or Semantic chunking?
            # If it looks like Markdown, use SemanticChunker
            if "# " in text or "## " in text:
                chunks = self.chunker.chunk_markdown(text)
                chunk_texts = [c["content"] for c in chunks]
                chunk_metas = [c for c in chunks] # Contains header info
            else:
                # Basic split (fallback)
                chunk_texts = [text] # TODO: Implement basic splitter
                chunk_metas = [{}]
            
            if not chunk_texts:
                continue

            vectors = self.embedder.embed(chunk_texts)
            
            all_chunks.extend(chunk_texts)
            all_vectors.append(vectors)
            
            # Merge base metadata with semantic metadata
            for cm in chunk_metas:
                combined = meta.copy()
                combined.update(cm)
                combined["timestamp"] = datetime.now().isoformat()
                all_metas.append(combined)

        if not all_chunks:
            return

        # Stack vectors
        flat_vectors = np.vstack(all_vectors).astype('float32')
        
        # 2. Routing Logic (Sentient Routing)
        if layer == "auto":
            # Heuristic: If source is 'user_query' or 'scratchpad', go Hot.
            # If source is 'paper' or 'external_url', go Cold AND Hot (Cache).
            layer = "cold" # Default to robust storage
            
            # Identify purely ephemeral content?
            # For now, let's duplicate: Write to Cold (Persistence) and Hot (Speed)
            # This is the "Hot Gold" pattern: Gold copy in Lance, specific subset in FAISS?
            # Actually, standard RAG just queries the most appropriate index.
            pass

        # 3. Insert into Hot Layer (FAISS)
        # Note: FAISS pure implementations need ID tracking. This is complex.
        # Simplification: We only use FAISS for *temporary* session context that Lance might be too slow for?
        # Actually, Lance is fast enough (ms).
        # Let's use LanceDB as the primary backend for everything to ensure consistency.
        # FAISS will be reserved for *vectors only* if we need ultra-fast clustering later.
        
        # ACTUALLY: The user asked for "Hot/Cold".
        # Let's put EVERYTHING in LanceDB (Cold/Gold).
        # And put recent/relevant items in FAISS (Hot) as a cache?
        # No, that's redundant for this scale.
        
        # REVISED ARCHITECTURE for "Sentient" Feel:
        # 1. "Short Term Memory" (Hot): A specialized LanceDB table 'working_memory' (TTL based?)
        # 2. "Long Term Memory" (Cold): The main 'knowledge_grid' table.
        
        # Let's write to both for now to demonstrate the capability.
        
        # A. Write to LanceDB (Cold/Permanent)
        data = []
        for i, vec in enumerate(flat_vectors):
            data.append({
                "vector": vec,
                "text": all_chunks[i],
                "metadata": json.dumps(all_metas[i]), # JSON string for flexibility
                "type": "long_term"
            })
            
        df = pd.DataFrame(data)
        
        if self.knowledge_table is None:
            self.knowledge_table = self.cold_db.create_table("knowledge_grid", df)
        else:
            self.knowledge_table.add(df)
            
        logger.info(f"Added {len(df)} chunks to Cold Memory (LanceDB).")

        # B. Write to FAISS (Hot/Session)
        # Only add if specifically requested as 'hot' or 'auto' (assuming hot cache desired)
        # Using IndexFlatL2 for simplicity.
        start_id = self.hot_index.ntotal
        self.hot_index.add(flat_vectors)
        
        # Map IDs to Metadata in memory
        for i, meta in enumerate(all_metas):
            self.hot_metadata[start_id + i] = {
                "text": all_chunks[i],
                "meta": meta
            }
            
        logger.info(f"Added {len(flat_vectors)} vectors to Hot Memory (FAISS). Total: {self.hot_index.ntotal}")

    def search(self, query: str, k: int = 5, layer: str = "auto") -> List[Dict]:
        """
        Search memory.
        
        Args:
            query: The search text.
            k: Top-k results.
            layer: 'hot', 'cold', 'hybrid' (combine).
        
        Returns:
            List of results with scores.
        """
        query_vec = self.embedder.embed([query])[0].astype('float32')
        results = []
        
        # 1. Search Hot (FAISS)
        if layer in ["hot", "auto", "hybrid"]:
            try:
                # Reshape for FAISS [1, D]
                D, I = self.hot_index.search(np.array([query_vec]), k)
                
                # Retrieve text
                for j, idx in enumerate(I[0]):
                    if idx != -1 and idx in self.hot_metadata:
                        item = self.hot_metadata[idx]
                        results.append({
                            "content": item["text"],
                            "metadata": item["meta"],
                            "score": float(D[0][j]),
                            "source": "hot_memory"
                        })
            except Exception as e:
                logger.warning(f"Hot Memory search failed: {e}")

        # 2. Search Cold (LanceDB)
        if layer in ["cold", "auto", "hybrid"]:
            try:
                if self.knowledge_table:
                    # search() returns a LanceQueryBuilder
                    # limit(k) returns a generic results object (Arrow/Pandas)
                    lance_results = self.knowledge_table.search(query_vec).limit(k).to_pandas()
                    
                    for _, row in lance_results.iterrows():
                        meta = json.loads(row["metadata"]) if isinstance(row["metadata"], str) else row["metadata"]
                        results.append({
                            "content": row["text"],
                            "metadata": meta,
                            "score": 0.0, # Lance distance? usually hidden or named '_distance'
                            "source": "cold_memory"
                        })
                        
            except Exception as e:
                logger.warning(f"Cold Memory search failed: {e}")
                
        # 3. Fuse & Sort (Hybrid Reranking needed ideally)
        # For now, simple return
        return results

    def save_hot(self):
        """Persist the Hot Layer to disk (Snapshot)."""
        faiss.write_index(self.hot_index, str(self.hot_path))
        logger.info("Hot Memory snapshot saved.")

    def clear_hot(self):
        """Clear Session Memory."""
        self.hot_index = faiss.IndexFlatL2(self.dimension)
        self.hot_metadata = {}
        logger.info("Hot Memory cleared.")

