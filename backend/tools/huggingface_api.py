"""
Hugging Face Hub API Tool
Search models, datasets, and papers from Hugging Face.
Free API - no auth required for search.
API Docs: https://huggingface.co/docs/huggingface_hub/
"""

import logging
import time
import requests
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)


@dataclass
class HFModel:
    """Model from Hugging Face Hub"""
    model_id: str
    author: str
    downloads: int
    likes: int
    tags: List[str]
    pipeline_tag: Optional[str]
    library_name: Optional[str]
    created_at: str
    last_modified: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "model_id": self.model_id,
            "author": self.author,
            "downloads": self.downloads,
            "likes": self.likes,
            "tags": self.tags,
            "pipeline_tag": self.pipeline_tag,
            "library_name": self.library_name,
            "created_at": self.created_at,
            "last_modified": self.last_modified,
            "url": f"https://huggingface.co/{self.model_id}",
            "source": "huggingface"
        }


@dataclass
class HFDataset:
    """Dataset from Hugging Face Hub"""
    dataset_id: str
    author: str
    downloads: int
    likes: int
    tags: List[str]
    description: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "dataset_id": self.dataset_id,
            "author": self.author,
            "downloads": self.downloads,
            "likes": self.likes,
            "tags": self.tags,
            "description": self.description,
            "url": f"https://huggingface.co/datasets/{self.dataset_id}",
            "source": "huggingface"
        }


@dataclass
class HFPaper:
    """Paper from Hugging Face Daily Papers"""
    paper_id: str
    title: str
    authors: List[str]
    summary: str
    published_at: str
    arxiv_id: Optional[str]
    upvotes: int
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "title": self.title,
            "authors": self.authors,
            "summary": self.summary,
            "published_at": self.published_at,
            "arxiv_id": self.arxiv_id,
            "upvotes": self.upvotes,
            "pdf_url": f"https://arxiv.org/pdf/{self.arxiv_id}.pdf" if self.arxiv_id else None,
            "url": f"https://huggingface.co/papers/{self.paper_id}",
            "source": "huggingface_papers"
        }


class HuggingFaceAPITool:
    """
    Tool for Hugging Face Hub API.
    
    Usage:
        tool = HuggingFaceAPITool()
        models = tool.search_models("llama text-generation")
        datasets = tool.search_datasets("image-classification")
        papers = tool.get_daily_papers()
    """
    
    BASE_URL = "https://huggingface.co/api"
    
    def __init__(self, token: Optional[str] = None):
        self.token = token
        self.headers = {}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"
        
        self.last_request_time = 0
        self.min_interval = 0.2
        logger.info("HuggingFaceAPITool initialized")
    
    def _rate_limit(self):
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self.last_request_time = time.time()
    
    def _request(self, endpoint: str, params: Dict = None) -> Optional[Any]:
        """Make API request"""
        self._rate_limit()
        
        url = f"{self.BASE_URL}/{endpoint}"
        
        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=None)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"HuggingFace API error: {e}")
            return None
    
    def search_models(
        self,
        query: str = None,
        author: str = None,
        task: str = None,
        library: str = None,
        sort: str = "downloads",
        limit: int = 20
    ) -> List[HFModel]:
        """
        Search for models.
        
        Args:
            query: Search query
            author: Filter by author/organization
            task: Filter by pipeline task (e.g., 'text-generation', 'image-classification')
            library: Filter by library (e.g., 'transformers', 'diffusers')
            sort: Sort by 'downloads', 'likes', 'lastModified'
            limit: Max results
        """
        params = {
            "limit": min(limit, 100),
            "sort": sort,
            "direction": -1
        }
        
        if query:
            params["search"] = query
        if author:
            params["author"] = author
        if task:
            params["pipeline_tag"] = task
        if library:
            params["library"] = library
        
        data = self._request("models", params)
        
        if not data:
            return []
        
        models = []
        for item in data:
            models.append(HFModel(
                model_id=item.get("id", ""),
                author=item.get("author", ""),
                downloads=item.get("downloads", 0),
                likes=item.get("likes", 0),
                tags=item.get("tags", []),
                pipeline_tag=item.get("pipeline_tag"),
                library_name=item.get("library_name"),
                created_at=item.get("createdAt", ""),
                last_modified=item.get("lastModified", "")
            ))
        
        return models
    
    def search_datasets(
        self,
        query: str = None,
        task: str = None,
        sort: str = "downloads",
        limit: int = 20
    ) -> List[HFDataset]:
        """
        Search for datasets.
        
        Args:
            query: Search query
            task: Filter by task
            sort: Sort by 'downloads', 'likes', 'lastModified'
            limit: Max results
        """
        params = {
            "limit": min(limit, 100),
            "sort": sort,
            "direction": -1
        }
        
        if query:
            params["search"] = query
        if task:
            params["task"] = task
        
        data = self._request("datasets", params)
        
        if not data:
            return []
        
        datasets = []
        for item in data:
            datasets.append(HFDataset(
                dataset_id=item.get("id", ""),
                author=item.get("author", ""),
                downloads=item.get("downloads", 0),
                likes=item.get("likes", 0),
                tags=item.get("tags", []),
                description=item.get("description", "")
            ))
        
        return datasets
    
    def get_daily_papers(self, limit: int = 20) -> List[HFPaper]:
        """Get featured papers from HF Daily Papers"""
        # HF Daily Papers API
        try:
            response = requests.get(
                "https://huggingface.co/api/daily_papers",
                timeout=None
            )
            response.raise_for_status()
            data = response.json()
        except Exception as e:
            logger.error(f"HF Daily Papers error: {e}")
            return []
        
        papers = []
        for item in data[:limit]:
            paper = item.get("paper", {})
            papers.append(HFPaper(
                paper_id=paper.get("id", ""),
                title=paper.get("title", ""),
                authors=[a.get("name", "") for a in paper.get("authors", [])],
                summary=paper.get("summary", ""),
                published_at=paper.get("publishedAt", ""),
                arxiv_id=paper.get("id"),  # Usually the arXiv ID
                upvotes=item.get("numUpvotes", 0)
            ))
        
        return papers
    
    def get_model_info(self, model_id: str) -> Optional[Dict]:
        """Get detailed model information"""
        data = self._request(f"models/{model_id}")
        return data
    
    def search_spaces(
        self,
        query: str = None,
        sort: str = "likes",
        limit: int = 20
    ) -> List[Dict]:
        """Search for Spaces (demo apps)"""
        params = {
            "limit": min(limit, 100),
            "sort": sort,
            "direction": -1
        }
        
        if query:
            params["search"] = query
        
        data = self._request("spaces", params)
        
        if not data:
            return []
        
        spaces = []
        for item in data:
            spaces.append({
                "id": item.get("id", ""),
                "author": item.get("author", ""),
                "likes": item.get("likes", 0),
                "sdk": item.get("sdk"),
                "url": f"https://huggingface.co/spaces/{item.get('id', '')}",
                "source": "huggingface_spaces"
            })
        
        return spaces


# Convenience functions
def search_hf_models(query: str, max_results: int = 10) -> List[Dict]:
    """Quick search for HuggingFace models"""
    tool = HuggingFaceAPITool()
    results = tool.search_models(query, limit=max_results)
    return [m.to_dict() for m in results]

def get_hf_papers(max_results: int = 10) -> List[Dict]:
    """Get latest HuggingFace daily papers"""
    tool = HuggingFaceAPITool()
    results = tool.get_daily_papers(limit=max_results)
    return [p.to_dict() for p in results]
