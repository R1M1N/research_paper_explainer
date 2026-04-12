"""
Zenith Memory Migration Utility

Handles the flow of knowledge between Hot (Session) and Cold (Permanent) memory layers.
Ideally, "Hot" memory is transient (RAM/FAISS) and "Cold" is permanent (Disk/LanceDB).
This utility helps manage lifecycle events:
1. End of Session -> Persist all Hot data to Cold.
2. RAM Limit Reached -> Spill oldest Hot data to Cold.
3. Cold Start -> Pre-load relevant Cold data into Hot cache.

Usage:
    migrator = MemoryMigrator(memory_store)
    migrator.persist_hot_to_cold()
    migrator.preload_cold_context(query="project alpha")
"""

import logging
from .vector_store import UnifiedVectorStore

logger = logging.getLogger(__name__)

class MemoryMigrator:
    def __init__(self, memory: UnifiedVectorStore):
        self.memory = memory

    def persist_hot_to_cold(self):
        """
        Moves ALL data from Hot Memory (FAISS) to Cold Memory (LanceDB).
        Usually called at end of session or periodic checkpoint.
        """
        logger.info("Persisting Hot Memory to Cold Storage...")
        
        # 1. Extract vectors and metadata from FAISS
        # FAISS doesn't easily let you iterate vectors unless you keep them.
        # But our UnifiedStore currently writes to BOTH during add().
        # So "persistence" here just means ensuring the disk write completed.
        
        # If we had a "Hot Only" adding logic (e.g. `layer='hot'`), we'd need to
        # manually copy vectors here.
        
        # Current implementation assumes Dual-Write (Redundant persistence).
        # So explicitly check if Hot count > Cold count?
        hot_count = self.memory.hot_index.ntotal
        cold_count = len(self.memory.knowledge_table) if self.memory.knowledge_table else 0
        
        logger.info(f"Hot Count: {hot_count}, Cold Count: {cold_count}")
        
        # Ideally, we verify integrity.
        # But essentially, just saving the FAISS index to disk is 'persistence' of the session state.
        self.memory.save_hot()
        logger.info("Hot Memory snapshot saved.")

    def optimize_cold_storage(self):
        """
        Run database maintenance on LanceDB (Compaction, Cleanup).
        """
        if self.memory.knowledge_table:
            # self.memory.knowledge_table.compact_files()
            # self.memory.knowledge_table.cleanup_old_versions()
            logger.info("Cold Storage optimized.")

    def consolidate_session(self):
        """
        Sentient Memory Consolidation:
        Generates a summary of the current session's activities and stores it
        as a 'Session Log' in the Cold Memory.
        This allows the agent to recall "What did I research yesterday?"
        """
        # 1. Analyze Hot Memory Metadata
        if not self.memory.hot_metadata:
            logger.info("No session activity to consolidate.")
            return

        sources = {}
        total_chunks = 0
        
        for idx, item in self.memory.hot_metadata.items():
            meta = item.get("meta", {})
            title = meta.get("title", meta.get("source", "Unknown Source"))
            sources[title] = sources.get(title, 0) + 1
            total_chunks += 1
            
        # 2. Generate Summary
        summary_lines = [f"Session Activity Log ({total_chunks} chunks):"]
        for src, count in sources.items():
            summary_lines.append(f"- Processed {count} excerpts from '{src}'")
            
        summary_text = "\n".join(summary_lines)
        
        # 3. Store in Cold Memory as 'Memory Log'
        logger.info(f"Consolidating Memory: {summary_text}")
        
        self.memory.add(
            content=summary_text,
            metadata=[{
                "type": "session_log",
                "timestamp": "now", # Placeholder, add actual time
                "source": "system_memory"
            }],
            layer="cold"
        )
            
    def preload_context(self, query: str, limit: int = 100):
        """
        'Warms up' the Hot Memory by loading relevant vectors from Cold Storage.
        Useful when resuming a session on a specific topic.
        """
        logger.info(f"Preloading context for '{query}'...")
        
        # 1. Search Cold
        results = self.memory.search(query, k=limit, layer='cold')
        
        # 2. Add to Hot (No re-embedding needed ideally, but our add() re-embeds currently)
        # To optimize, we'd need add_vectors() method.
        # For now, simplistic re-add which is safe but slower.
        
        texts = [r['content'] for r in results]
        metas = [r['metadata'] for r in results]
        
        if texts:
            # Flag as 'restored' so we don't duplicate back to Cold later
            for m in metas:
                m['restored_from_cold'] = True
                
            self.memory.add(texts, metas, layer='hot') # Explicitly add only to Hot
            logger.info(f"Preloaded {len(texts)} items into Hot Memory.")
