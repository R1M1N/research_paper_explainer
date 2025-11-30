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

from .models import Paper

logger = logging.getLogger(__name__)

class VectorStore:
    """Vector database for semantic search and paper storage"""
    
    def __init__(self, 
                 model_name: str = "sentence-transformers/all-mpnet-base-v2",
                 use_faiss: bool = True,
                 persist_directory: str = "data/vector_store"):
        
        self.model_name = model_name
        self.use_faiss = use_faiss
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        
        # Initialize embedding model
        self.embedding_model = None
        self.load_embedding_model()
        
        # Initialize vector storage
        if use_faiss:
            self._init_faiss_store()
        else:
            self._init_chroma_store()
        
        # Storage for papers and their embeddings
        self.papers: Dict[str, Paper] = {}
        self.paper_embeddings: Dict[str, np.ndarray] = {}
        
        # Load existing data if available
        self._load_existing_data()
    
    def load_embedding_model(self):
        """Load the sentence transformer model for embeddings"""
        try:
            logger.info(f"Loading embedding model: {self.model_name}")
            self.embedding_model = SentenceTransformer(self.model_name)
            logger.info("Embedding model loaded successfully")
        except Exception as e:
            logger.error(f"Error loading embedding model: {e}")
            raise
    
    def _init_faiss_store(self):
        """Initialize FAISS vector store"""
        try:
            logger.info("Initializing FAISS vector store")
            
            # Create index
            dimension = self.embedding_model.get_sentence_embedding_dimension()
            self.faiss_index = faiss.IndexFlatIP(dimension)  # Inner Product for cosine similarity
            
            # Initialize metadata storage
            self.metadata_store = {}
            
            logger.info(f"FAISS index created with dimension {dimension}")
            
        except Exception as e:
            logger.error(f"Error initializing FAISS store: {e}")
            raise
    
    def _init_chroma_store(self):
        """Initialize ChromaDB vector store"""
        try:
            logger.info("Initializing ChromaDB vector store")
            
            self.chroma_client = chromadb.PersistentClient(path=str(self.persist_directory))
            
            # Create or get collection
            self.collection = self.chroma_client.get_or_create_collection(
                name="papers",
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
            
            # Load embeddings
            embeddings_file = self.persist_directory / "embeddings.pkl"
            if embeddings_file.exists():
                with open(embeddings_file, 'rb') as f:
                    self.paper_embeddings = pickle.load(f)
            
            # Rebuild vector index
            if self.use_faiss and self.paper_embeddings:
                self._rebuild_faiss_index()
            
            logger.info(f"Loaded {len(self.papers)} existing papers")
            
        except Exception as e:
            logger.warning(f"Error loading existing data: {e}")
    
    async def add_paper(self, paper: Paper) -> bool:
        """Add a paper to the vector store"""
        try:
            logger.info(f"Adding paper to vector store: {paper.paper_id}")
            
            # Store paper metadata
            self.papers[paper.paper_id] = paper
            
            # Generate embeddings for different content types
            embeddings = await self._generate_embeddings(paper)
            
            # Store embeddings
            self.paper_embeddings[paper.paper_id] = embeddings
            
            # Add to vector database
            if self.use_faiss:
                self._add_to_faiss(paper.paper_id, embeddings)
            else:
                self._add_to_chroma(paper.paper_id, embeddings, paper)
            
            # Persist to disk
            await self._persist_data()
            
            logger.info(f"Successfully added paper: {paper.paper_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error adding paper {paper.paper_id}: {e}")
            return False
    
    async def _generate_embeddings(self, paper: Paper) -> np.ndarray:
        """Generate embeddings for a paper"""
        try:
            # Combine different text content
            texts = []
            
            # Title
            texts.append(paper.title)
            
            # Abstract
            if paper.abstract:
                texts.append(paper.abstract)
            
            # Page content (first few pages for efficiency)
            for page in paper.pages[:5]:  # Limit to first 5 pages
                if page.text:
                    # Split long text into chunks
                    chunks = self._split_text(page.text, max_length=500)
                    texts.extend(chunks)
            
            # Generate embeddings
            if texts:
                embeddings = self.embedding_model.encode(
                    texts,
                    convert_to_numpy=True,
                    normalize_embeddings=True
                )
                
                # Average embeddings to get a single vector per paper
                paper_embedding = np.mean(embeddings, axis=0)
                return paper_embedding
            else:
                # Fallback: just use title
                embeddings = self.embedding_model.encode(
                    [paper.title],
                    convert_to_numpy=True,
                    normalize_embeddings=True
                )
                return embeddings[0]
            
        except Exception as e:
            logger.error(f"Error generating embeddings for {paper.paper_id}: {e}")
            # Return zero vector as fallback
            dimension = self.embedding_model.get_sentence_embedding_dimension()
            return np.zeros(dimension)
    
    def _split_text(self, text: str, max_length: int = 500) -> List[str]:
        """Split text into chunks for embedding"""
        # Simple split by sentences
        sentences = text.split('. ')
        chunks = []
        current_chunk = ""
        
        for sentence in sentences:
            if len(current_chunk + sentence) < max_length:
                current_chunk += sentence + ". "
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = sentence + ". "
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks[:10]  # Limit chunks per page
    
    def _add_to_faiss(self, paper_id: str, embedding: np.ndarray):
        """Add embedding to FAISS index"""
        try:
            # Normalize embedding for cosine similarity
            normalized_embedding = embedding / np.linalg.norm(embedding)
            
            # Add to index
            self.faiss_index.add(normalized_embedding.reshape(1, -1))
            
            # Store metadata
            self.metadata_store[paper_id] = {
                'id': paper_id,
                'title': self.papers[paper_id].title,
                'authors': self.papers[paper_id].authors,
                'embedding_shape': embedding.shape
            }
            
        except Exception as e:
            logger.error(f"Error adding to FAISS index: {e}")
    
    def _add_to_chroma(self, paper_id: str, embedding: np.ndarray, paper: Paper):
        """Add embedding to ChromaDB"""
        try:
            # Store document and metadata
            self.collection.add(
                embeddings=[embedding.tolist()],
                documents=[paper.abstract or paper.title],
                metadatas=[{
                    'paper_id': paper_id,
                    'title': paper.title,
                    'authors': paper.authors,
                    'upload_time': paper.upload_time.isoformat()
                }],
                ids=[paper_id]
            )
            
        except Exception as e:
            logger.error(f"Error adding to ChromaDB: {e}")
    
    def _rebuild_faiss_index(self):
        """Rebuild FAISS index from existing embeddings"""
        try:
            if not self.paper_embeddings:
                return
            
            # Get embedding dimension
            first_embedding = next(iter(self.paper_embeddings.values()))
            dimension = first_embedding.shape[0]
            
            # Create new index
            self.faiss_index = faiss.IndexFlatIP(dimension)
            
            # Add all embeddings
            embeddings_list = []
            for paper_id, embedding in self.paper_embeddings.items():
                normalized_embedding = embedding / np.linalg.norm(embedding)
                embeddings_list.append(normalized_embedding)
            
            if embeddings_list:
                embeddings_array = np.vstack(embeddings_list)
                self.faiss_index.add(embeddings_array)
            
            # Rebuild metadata store
            self.metadata_store = {}
            for paper_id in self.paper_embeddings.keys():
                if paper_id in self.papers:
                    paper = self.papers[paper_id]
                    self.metadata_store[paper_id] = {
                        'id': paper_id,
                        'title': paper.title,
                        'authors': paper.authors,
                        'embedding_shape': self.paper_embeddings[paper_id].shape
                    }
            
            logger.info(f"Rebuilt FAISS index with {len(embeddings_list)} papers")
            
        except Exception as e:
            logger.error(f"Error rebuilding FAISS index: {e}")
    
    async def search_similar_papers(self, 
                                  query: str, 
                                  paper_id: Optional[str] = None,
                                  top_k: int = 5) -> List[Dict[str, Any]]:
        """Search for similar papers"""
        try:
            # Generate query embedding
            query_embedding = self.embedding_model.encode(
                [query],
                convert_to_numpy=True,
                normalize_embeddings=True
            )[0]
            
            if self.use_faiss:
                return self._search_faiss(query_embedding, top_k)
            else:
                return self._search_chroma(query, top_k)
            
        except Exception as e:
            logger.error(f"Error searching for similar papers: {e}")
            return []
    
    def _search_faiss(self, query_embedding: np.ndarray, top_k: int) -> List[Dict[str, Any]]:
        """Search using FAISS index"""
        try:
            # Normalize query
            normalized_query = query_embedding / np.linalg.norm(query_embedding)
            
            # Search index
            scores, indices = self.faiss_index.search(
                normalized_query.reshape(1, -1), 
                min(top_k, len(self.papers))
            )
            
            results = []
            paper_ids = list(self.paper_embeddings.keys())
            
            for i, (score, idx) in enumerate(zip(scores[0], indices[0])):
                if idx < len(paper_ids):
                    paper_id = paper_ids[idx]
                    paper = self.papers[paper_id]
                    
                    results.append({
                        'paper_id': paper_id,
                        'title': paper.title,
                        'authors': paper.authors,
                        'abstract': paper.abstract,
                        'similarity_score': float(score),
                        'rank': i + 1
                    })
            
            return results
            
        except Exception as e:
            logger.error(f"Error searching FAISS index: {e}")
            return []
    
    def _search_chroma(self, query: str, top_k: int) -> List[Dict[str, Any]]:
        """Search using ChromaDB"""
        try:
            # Query the collection
            results = self.collection.query(
                query_texts=[query],
                n_results=top_k
            )
            
            # Format results
            formatted_results = []
            for i in range(len(results['ids'][0])):
                paper_id = results['ids'][0][i]
                metadata = results['metadatas'][0][i]
                distance = results['distances'][0][i]
                document = results['documents'][0][i]
                
                # Convert distance to similarity score (Chroma uses distance)
                similarity_score = 1.0 - distance
                
                formatted_results.append({
                    'paper_id': paper_id,
                    'title': metadata['title'],
                    'authors': metadata['authors'],
                    'abstract': document,
                    'similarity_score': float(similarity_score),
                    'rank': i + 1
                })
            
            return formatted_results
            
        except Exception as e:
            logger.error(f"Error searching ChromaDB: {e}")
            return []
    
    async def get_paper_by_id(self, paper_id: str) -> Optional[Paper]:
        """Retrieve a paper by ID"""
        return self.papers.get(paper_id)
    
    async def get_all_papers(self) -> List[Paper]:
        """Get all stored papers"""
        return list(self.papers.values())
    
    async def _persist_data(self):
        """Persist papers and embeddings to disk"""
        try:
            # Save papers metadata
            papers_file = self.persist_directory / "papers.json"
            papers_data = []
            for paper in self.papers.values():
                paper_dict = asdict(paper)
                # Convert datetime to string
                paper_dict['upload_time'] = paper.upload_time.isoformat()
                papers_data.append(paper_dict)
            
            with open(papers_file, 'w') as f:
                json.dump(papers_data, f, indent=2)
            
            # Save embeddings
            embeddings_file = self.persist_directory / "embeddings.pkl"
            with open(embeddings_file, 'wb') as f:
                pickle.dump(self.paper_embeddings, f)
            
            logger.info("Vector store data persisted to disk")
            
        except Exception as e:
            logger.error(f"Error persisting vector store data: {e}")
    
    def _dict_to_paper(self, paper_dict: Dict[str, Any]) -> Paper:
        """Convert dictionary to Paper object"""
        from .models import Paper, PageData, PaperMetadata
        
        # Reconstruct PaperMetadata
        metadata = PaperMetadata(**paper_dict['metadata'])
        
        # Reconstruct PageData
        pages = []
        for page_dict in paper_dict.get('pages', []):
            page = PageData(
                page_number=page_dict['page_number'],
                text=page_dict['text'],
                images=page_dict.get('images', []),
                tables=page_dict.get('tables', []),
                equations=page_dict.get('equations', [])
            )
            pages.append(page)
        
        # Create Paper object
        paper = Paper(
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
        
        return paper

# Utility function for datetime import
from datetime import datetime