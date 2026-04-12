"""
Vector database implementation for semantic search and paper retrieval
"""

import os
import logging
import numpy as np
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import json
import pickle
from dataclasses import asdict

from sentence_transformers import SentenceTransformer
import faiss
import chromadb
import torch
import gc

from .models import Paper

logger = logging.getLogger(__name__)

class VectorStore:
    """Vector database for semantic search and paper storage"""
    
    def __init__(self, 
                 model_name: str = None,
                 use_faiss: bool = True,
                 persist_directory: str = "data/vector_store"):
        
        self.use_faiss = use_faiss
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        
        # DUAL EMBEDDING PIPELINE
        # Text: Qwen3-0.6B (Ollama) - Ultra-Lean
        # Vision: Qwen3-VL-2B (HF) - High-Fidelity for Diagrams
        self.text_model_name = "qwen3-embedding:0.6b"
        self.vision_model_name = "Qwen/Qwen3-VL-Embedding-2B"
        
        # Initialize embedding model placeholders
        self.text_embedder = None
        self.vision_embedder = None
        
        # Storage for papers and their embeddings
        self.papers: Dict[str, Paper] = {}
        self.chunk_metadata = []
        
        # 1. Load existing data if available
        self._load_existing_data()
        
        # 2. Initialize vector storage
        if use_faiss:
            if not hasattr(self, 'faiss_index') or self.faiss_index is None:
                self._init_faiss_store()
        else:
            self._init_chroma_store()
    
    def _load_text_embedder(self):
        """Initialize Ollama text embedder (0.6B)"""
        if self.text_embedder:
            return
        
        import requests
        class OllamaEmbedder:
            def __init__(self, model):
                self.model = model
                self.url = "http://localhost:11434/api/embeddings"
            
            def encode(self, sentences, batch_size=32, **kwargs):
                if isinstance(sentences, str):
                    sentences = [sentences]
                
                all_embeddings = []
                for sentence in sentences:
                    try:
                        resp = requests.post(self.url, json={"model": self.model, "prompt": sentence})
                        all_embeddings.append(resp.json()["embedding"])
                    except Exception as e:
                        logger.error(f"Ollama embedding failed: {e}")
                        all_embeddings.append([0.0] * 1024)
                return np.array(all_embeddings)
            
            def get_sentence_embedding_dimension(self):
                return 1024
        
        self.text_embedder = OllamaEmbedder(self.text_model_name)
        logger.info(f"Loaded Text Embedder: {self.text_model_name} (Ollama)")

    def _load_vision_embedder(self):
        """Load the vision-aware embedding model (on-demand HF)"""
        if self.vision_embedder:
            return

        try:
            logger.info(f"Loading Vision-Text Embedding model: {self.vision_model_name}")
            from transformers import AutoModel, AutoTokenizer, AutoProcessor
            import torch
            
            model = AutoModel.from_pretrained(
                self.vision_model_name,
                trust_remote_code=True,
                torch_dtype=torch.float16,
                device_map="auto",
                max_memory={0: "4GiB", "cpu": "16GiB"}, # Strict cap for 2B model
                local_files_only=True,
                low_cpu_mem_usage=True
            )
            tokenizer = AutoTokenizer.from_pretrained(self.vision_model_name, trust_remote_code=True, local_files_only=True)
            processor = AutoProcessor.from_pretrained(self.vision_model_name, trust_remote_code=True, local_files_only=True)
            
            from PIL import Image
            class Qwen3VLEmbedderWrapper:
                def __init__(self, model, tokenizer, processor):
                    self.model = model
                    self.tokenizer = tokenizer
                    self.processor = processor
                    
                def encode(self, sentences, batch_size=32, **kwargs):
                    if isinstance(sentences, str):
                        sentences = [sentences]
                    embeddings_list = []
                    for i in range(0, len(sentences), batch_size):
                        batch = sentences[i:i+batch_size]
                        inputs = self.tokenizer(batch, return_tensors="pt", padding=True, truncation=True, max_length=512).to(self.model.device)
                        with torch.no_grad():
                            outputs = self.model(**inputs)
                            batch_embeddings = outputs.last_hidden_state.mean(dim=1)
                            embeddings_list.extend(batch_embeddings.cpu().numpy())
                    return np.array(embeddings_list)
                
                def encode_image(self, image_path):
                    img = Image.open(image_path).convert("RGB")
                    inputs = self.processor(text=None, images=[img], return_tensors="pt").to(self.model.device)
                    with torch.no_grad():
                        outputs = self.model(**inputs)
                        return outputs.last_hidden_state.mean(dim=1).cpu().numpy()[0]
                
                def get_sentence_embedding_dimension(self):
                    return self.model.config.hidden_size
            
            self.vision_embedder = Qwen3VLEmbedderWrapper(model, tokenizer, processor)
            logger.info("Vision Embedder loaded successfully")
        except Exception as e:
            logger.error(f"Error loading vision embedder: {e}")
            raise e
    
    def _init_faiss_store(self):
        """Initialize FAISS vector store"""
        try:
            logger.info("Initializing FAISS vector store")
            
            # Create index
            dimension = 1024 # Standard for Qwen3 Embeddings
            self.faiss_index = faiss.IndexFlatIP(dimension)
            
            # Metadata storage for chunks
            self.chunk_metadata = []
            
            logger.info(f"FAISS index created with dimension {dimension}")
            
        except Exception as e:
            logger.error(f"Error initializing FAISS store: {e}")
            raise

    def _init_chroma_store(self):
        """Initialize ChromaDB vector store"""
        try:
            logger.info("Initializing ChromaDB vector store")
            self.chroma_client = chromadb.PersistentClient(path=str(self.persist_directory))
            self.collection = self.chroma_client.get_or_create_collection(
                name="paper_chunks",
                metadata={"hnsw:space": "cosine"}
            )
            logger.info("ChromaDB collection initialized")
        except Exception as e:
            logger.error(f"Error initializing ChromaDB store: {e}")
            raise

    def _load_existing_data(self):
        """Load existing papers and embeddings from disk"""
        try:
            # Load papers metadata
            papers_file = self.persist_directory / "papers.json"
            if papers_file.exists():
                with open(papers_file, 'r') as f:
                    papers_data = json.load(f)
                    for paper_data in papers_data:
                        paper = self._dict_to_paper(paper_data)
                        self.papers[paper.paper_id] = paper
            
            # Load chunk metadata
            metadata_file = self.persist_directory / "chunk_metadata.pkl"
            if metadata_file.exists():
                with open(metadata_file, 'rb') as f:
                    self.chunk_metadata = pickle.load(f)
            
            # Rebuild vector index from persisted FAISS file or embeddings
            faiss_file = self.persist_directory / "index.faiss"
            if faiss_file.exists():
                self.faiss_index = faiss.read_index(str(faiss_file))
                logger.info("Loaded FAISS index from disk")
            
            logger.info(f"Loaded {len(self.papers)} papers and {len(self.chunk_metadata)} chunks")
        except Exception as e:
            logger.warning(f"Error loading existing data: {e}")

    async def add_paper(self, paper: Paper) -> bool:
        """Add a paper and its chunks to the vector store using Dual-Embedding"""
        try:
            # 1. Load Embedders
            self._load_text_embedder()
            self._load_vision_embedder()

            logger.info(f"Indexing paper via Dual-Embedding: {paper.title}")
            self.papers[paper.paper_id] = paper
            
            # ALL CHUNKS (Hierarchical: Text + Vision)
            all_chunks = []
            
            # Phase A: Text Chunks (HiChunk Hierarchical)
            for page in paper.pages:
                if page.text:
                    # Basic semantic split for now (HiChunk logic is complex, this is the wrapper)
                    chunks = self._split_text(page.text, max_length=1024)
                    for chunk_text in chunks:
                        all_chunks.append({
                            'paper_id': paper.paper_id,
                            'page_number': page.page_number,
                            'text': chunk_text,
                            'type': 'text',
                            'title': paper.title
                        })
            
            # Phase B: Visual Chunks (The "Images" user requested)
            if hasattr(paper, 'images') and paper.images:
                logger.info(f"Embedding {len(paper.images)} images for visual RAG...")
                for img_path in paper.images:
                    try:
                        vis_emb = self.vision_embedder.encode_image(img_path)
                        all_chunks.append({
                            'paper_id': paper.paper_id,
                            'type': 'image',
                            'image_path': img_path,
                            'embedding': vis_emb, # Store for FAISS
                            'text': f"Image from {paper.title} at {img_path}",
                            'title': paper.title
                        })
                    except Exception as ie:
                        logger.warning(f"Failed to embed image {img_path}: {ie}")

            # 2. Batch Embedding for Text
            text_chunks = [c for c in all_chunks if c['type'] == 'text']
            if text_chunks:
                text_embs = self.text_embedder.encode([c['text'] for c in text_chunks])
                for i, chunk in enumerate(text_chunks):
                    chunk['embedding'] = text_embs[i]

            # 3. Add to FAISS
            embeddings = np.array([c['embedding'] for c in all_chunks if 'embedding' in c])
            if embeddings.size > 0:
                self.faiss_index.add(embeddings.astype('float32'))
                # Clean up embeddings from metadata before archiving to save RAM
                for c in all_chunks:
                    if 'embedding' in c: del c['embedding']
                self.chunk_metadata.extend(all_chunks)

            # Persist
            await self._persist_data()
            logger.info(f"✅ Indexed {len(all_chunks)} hierarchical chunks (Text + Vision)")
            
            self.cleanup()
            return True
        except Exception as e:
            logger.error(f"Error indexing paper: {e}")
            self.cleanup()
            return False

    async def search_chunks(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Search across Dual-Embedding index"""
        try:
            self._load_text_embedder()
            
            # 1. Embed Query
            query_embedding = self.text_embedder.encode([query]).astype('float32')
            
            if self.faiss_index.ntotal == 0:
                return []

            # 2. Search
            scores, indices = self.faiss_index.search(query_embedding, top_k)
            
            results = []
            for i, idx in enumerate(indices[0]):
                if idx != -1 and idx < len(self.chunk_metadata):
                    chunk = self.chunk_metadata[idx].copy()
                    chunk['score'] = float(scores[0][i])
                    results.append(chunk)
            
            self.cleanup()
            return results
        except Exception as e:
            logger.error(f"Search failed: {e}")
            self.cleanup()
            return []
    async def search_similar_papers(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Fallback to paper-level search using chunk scoring"""
        chunks = await self.search_chunks(query, top_k=top_k*2)
        papers_seen = {}
        results = []
        for chunk in chunks:
            pid = chunk['paper_id']
            if pid not in papers_seen:
                papers_seen[pid] = True
                paper = self.papers.get(pid)
                if paper:
                    results.append({
                        'paper_id': pid,
                        'title': paper.title,
                        'authors': paper.authors,
                        'abstract': paper.abstract,
                        'similarity_score': chunk['score'],
                        'rank': len(results) + 1
                    })
            if len(results) >= top_k:
                break
        return results

    def _split_text(self, text: str, max_length: int = 600) -> List[str]:
        """Split text into manageable chunks for semantic memory"""
        chunks = []
        words = text.split()
        current_chunk = []
        current_length = 0
        
        for word in words:
            if current_length + len(word) > max_length:
                chunks.append(" ".join(current_chunk))
                # Overlap chunks by 20 words for context continuity
                current_chunk = current_chunk[-20:] + [word]
                current_length = sum(len(w) for w in current_chunk)
            else:
                current_chunk.append(word)
                current_length += len(word) + 1
        
        if current_chunk:
            chunks.append(" ".join(current_chunk))
        return chunks

    async def _persist_data(self):
        """Persist index and metadata to disk"""
        try:
            # Save papers
            papers_file = self.persist_directory / "papers.json"
            papers_data = []
            for paper in self.papers.values():
                p_dict = asdict(paper)
                p_dict['upload_time'] = paper.upload_time.isoformat()
                papers_data.append(p_dict)
            with open(papers_file, 'w') as f:
                json.dump(papers_data, f, indent=2)

            # Save FAISS index
            if self.use_faiss:
                faiss.write_index(self.faiss_index, str(self.persist_directory / "index.faiss"))
                with open(self.persist_directory / "chunk_metadata.pkl", 'wb') as f:
                    pickle.dump(self.chunk_metadata, f)
            
            logger.info("Persisted vector store data")
        except Exception as e:
            logger.error(f"Error persisting data: {e}")

    async def get_paper_by_id(self, paper_id: str) -> Optional[Paper]:
        return self.papers.get(paper_id)

    async def get_all_papers(self) -> List[Paper]:
        return list(self.papers.values())
        
    def cleanup(self):
        """Unload embedding model to free VRAM"""
        if hasattr(self, 'embedding_model') and self.embedding_model:
            # Handle if it's a wrapper or raw model
            if hasattr(self.embedding_model, 'model'):
                del self.embedding_model.model
            
            # Handle tokenizer if present
            if hasattr(self.embedding_model, 'tokenizer'):
                del self.embedding_model.tokenizer
                
            del self.embedding_model
            self.embedding_model = None
            
            import gc
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                torch.cuda.ipc_collect()
            logger.info("Embedding model unloaded from VectorStore")

    def _dict_to_paper(self, paper_dict: Dict[str, Any]) -> Paper:
        from .models import Paper, PageData, PaperMetadata
        metadata = PaperMetadata(**paper_dict['metadata'])
        
        pages = []
        for p in paper_dict.get('pages', []):
            pages.append(PageData(
                page_number=p['page_number'],
                text=p['text'],
                images=p.get('images', []),
                tables=p.get('tables', []),
                equations=p.get('equations', [])
            ))
            
        return Paper(
            paper_id=paper_dict['paper_id'],
            title=paper_dict['title'],
            authors=paper_dict['authors'],
            abstract=paper_dict['abstract'],
            text=paper_dict['text'],
            pages=pages,
            images=paper_dict.get('images', []),
            metadata=metadata,
            upload_time=datetime.fromisoformat(paper_dict['upload_time'])
        )

# Utility function for datetime import
from datetime import datetime