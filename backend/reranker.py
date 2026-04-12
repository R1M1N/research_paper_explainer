import logging
import torch
import sys
import os
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

class ContentReranker:
    """
    Reranks search results using Qwen3-VL-Reranker-2B.
    Supports both text-only and multimodal (text+image) reranking.
    """
    
    def __init__(self, model_name: str = "/home/siya/.cache/huggingface/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/9887917432733561ed27603b14ea9968af048678"):
        self.model_path = model_name
        self.reranker = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        
    def load_model(self):
        """Load the reranker model using the official snapshot script"""
        if self.reranker is not None:
            return

        try:
            logger.info(f"Loading Reranker from path: {self.model_path}")
            
            # Add scripts path to sys.path to import the model class
            scripts_path = os.path.join(self.model_path, "scripts")
            if scripts_path not in sys.path:
                sys.path.append(scripts_path)
            
            from qwen3_vl_reranker import Qwen3VLReranker
            
            # Load in FP16 for memory efficiency
            self.reranker = Qwen3VLReranker(
                model_name_or_path=self.model_path,
                torch_dtype=torch.float16,
                device_map="auto"
            )
            logger.info("Qwen3-VL-Reranker loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load reranker: {e}")
            # Fallback to a dummy if loading fails
            self.reranker = "FAILED"
            raise

    def rerank(self, query: str, documents: List[Dict[str, Any]], top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Rerank a list of documents based on relevance to the query.
        """
        if self.reranker is None:
            self.load_model()
            
        if self.reranker == "FAILED" or not documents:
            return documents[:top_k]
            
        try:
            logger.info(f"Reranking {len(documents)} documents...")
            
            # Prepare inputs for Qwen3VLReranker.process
            # Query is a dict
            q_input = {"text": query}
            
            # Documents are a list of dicts
            doc_inputs = []
            for doc in documents:
                d = {"text": doc.get('text', '')}
                if doc.get('image'):
                    d["image"] = doc["image"]
                doc_inputs.append(d)
            
            inputs = {
                "query": q_input,
                "documents": doc_inputs
            }
            
            # Get scores
            with torch.no_grad():
                scores = self.reranker.process(inputs)
            
            # Attach scores and sort
            for i, score in enumerate(scores):
                if i < len(documents):
                    documents[i]['rerank_score'] = float(score)
            
            # Sort by rerank_score
            ranked_docs = sorted(documents, key=lambda x: x.get('rerank_score', 0), reverse=True)
            
            return ranked_docs[:top_k]

        except Exception as e:
            logger.error(f"Reranking execution failed: {e}")
            return documents[:top_k]

    def unload(self):
        """Unload model to free VRAM"""
        if self.reranker and self.reranker != "FAILED":
            # Explicitly delete sub-objects if they are heavy
            if hasattr(self.reranker, 'model'):
                del self.reranker.model
            if hasattr(self.reranker, 'processor'):
                del self.reranker.processor
            del self.reranker
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            self.reranker = None
            logger.info("Reranker unloaded")
