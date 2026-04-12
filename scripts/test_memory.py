"""
Zenith Integrated Memory Test

Verifies the end-to-end functionality of the "Hot/Cold" Memory System:
1. Markdown-aware Parsing (ReaderLM Style) -> Semantic Chunker
2. Embedding Generation (BGE-Small)
3. Storage Routing (FAISS + LanceDB)
4. Contextual Recall (Search)
"""

import sys
import logging
import asyncio

# Adjust path for execution from root
sys.path.insert(0, ".")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from backend.memory.vector_store import UnifiedVectorStore
from backend.memory.migration import MemoryMigrator

def test_memory_system():
    print("\n🧠 Initializing Zenith Memory System...")
    memory = UnifiedVectorStore()
    
    # 1. Simulate "Content Ingestion"
    # A research paper structure (Markdown)
    paper_content = """
# Deep Learning for Protein Folding
## Abstract
This paper introduces AlphaFold, a novel deep learning system...

## Introduction
Protein folding is a grand challenge in biology.
The structure of a protein determines its function.

## Methods
### Data Preparation
We utilized the PDB database...
### Architecture
The model consists of two main tracks...
    """
    
    print("\n📚 Absorbing Knowledge (Simulated Paper)...")
    # Metadata includes source, timestamp, extraction method
    memory.add(
        content=paper_content,
        metadata=[{
            "title": "AlphaFold Paper",
            "source": "Nature 2021",
            "extraction_method": "readerlm"
        }],
        layer="auto"
    )
    
    print(f"✅ Knowledge stored. Hot vectors: {memory.hot_index.ntotal}")
    
    # 2. Simulate "Contextual Recall" (Search)
    query = "What data source was used?"
    print(f"\n🔍 Querying Memory: '{query}'")
    
    results = memory.search(query, k=3, layer="hybrid")
    
    found = False
    for res in results:
        head = res['metadata'].get('header', 'Unknown')
        print(f"   - [{head}] {res['content'][:60]}...")
        if "PDB database" in res['content']:
            found = True
            
    if found:
        print("✅ Relevant context retrieved successfully!")
    else:
        print("❌ Failed to retrieve relevant context.")
        
    # 3. Simulate "Session End" (Migration)
    print("\n💾 Persisting Session Memory...")
    migrator = MemoryMigrator(memory)
    migrator.persist_hot_to_cold()
    
    # 4. Simulate "New Session" (Recall)
    print("🔄 Simulating New Session (Recall)...")
    memory.clear_hot()
    print(f"   Hot Memory Cleared. Vectors: {memory.hot_index.ntotal}")
    
    print(f"   Recalling context for '{query}'...")
    migrator.preload_context(query)
    
    print(f"   Hot Memory Restored. Vectors: {memory.hot_index.ntotal}")
    
    # Verify recall
    results_2 = memory.search(query, k=1, layer="hot")
    if results_2 and "PDB database" in results_2[0]['content']:
        print("✅ Context successfully recalled from Cold Storage!")
    else:
        print("❌ Failed to recall context.")

if __name__ == "__main__":
    test_memory_system()
