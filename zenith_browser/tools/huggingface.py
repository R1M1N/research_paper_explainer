"""
Zenith Browser Agent — HuggingFace API Tool
=============================================
Search HuggingFace Hub for models, datasets, and spaces
without needing a browser. Used by the Scout agent.
"""

import requests
from typing import Optional, List, Dict, Any
from datetime import datetime


HF_API_BASE = "https://huggingface.co/api"


def search_models(
    query: str = "",
    author: str = "",
    task: str = "",
    sort_by: str = "lastModified",
    direction: str = "-1",
    limit: int = 20,
    tags: Optional[List[str]] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    Search HuggingFace models via API.
    
    Args:
        query: Search query string
        author: Filter by author/organization
        task: Filter by pipeline task (e.g., "image-to-3d")
        sort_by: Sort field (lastModified, downloads, likes)
        direction: Sort direction (-1 desc, 1 asc)
        limit: Max results
        tags: Filter by tags
        
    Returns:
        List of model info dicts
    """
    params = {
        "limit": limit,
        "sort": sort_by,
        "direction": direction,
    }
    
    if sort_by == "date":
        params["sort"] = "lastModified"
    
    if query:
        params["search"] = query
    if author:
        params["author"] = author
    if task:
        params["pipeline_tag"] = task
    if tags:
        params["tags"] = ",".join(tags)

    try:
        response = requests.get(f"{HF_API_BASE}/models", params=params, timeout=30)
        response.raise_for_status()
        models = response.json()
        
        results = []
        for m in models:
            results.append({
                "id": m.get("modelId", m.get("id", "")),
                "title": m.get("modelId", ""),
                "url": f"https://huggingface.co/{m.get('modelId', '')}",
                "author": m.get("author", ""),
                "pipeline_tag": m.get("pipeline_tag", ""),
                "downloads": m.get("downloads", 0),
                "likes": m.get("likes", 0),
                "last_modified": m.get("lastModified", ""),
                "tags": m.get("tags", []),
                "description": f"Model {m.get('modelId', '')} by {m.get('author', 'unknown')} "
                               f"({m.get('pipeline_tag', 'unknown')} task, "
                               f"{m.get('downloads', 0)} downloads)",
            })
        
        return results
    except Exception as e:
        print(f"⚠️ HuggingFace API error: {e}")
        return []


def get_model_info(model_id: str) -> Optional[Dict[str, Any]]:
    """Get detailed info about a specific model."""
    try:
        response = requests.get(f"{HF_API_BASE}/models/{model_id}", timeout=30)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"⚠️ HuggingFace model info error: {e}")
        return None


def search_datasets(
    query: str = "",
    author: str = "",
    limit: int = 10,
    **kwargs,
) -> List[Dict[str, Any]]:
    """Search HuggingFace datasets."""
    params = {"limit": limit, "sort": "lastModified", "direction": "-1"}
    if query:
        params["search"] = query
    if author:
        params["author"] = author

    try:
        response = requests.get(f"{HF_API_BASE}/datasets", params=params, timeout=30)
        response.raise_for_status()
        datasets = response.json()
        
        return [
            {
                "id": d.get("id", ""),
                "title": d.get("id", ""),
                "url": f"https://huggingface.co/datasets/{d.get('id', '')}",
                "description": f"Dataset {d.get('id', '')}",
                "downloads": d.get("downloads", 0),
            }
            for d in datasets
        ]
    except Exception as e:
        print(f"⚠️ HuggingFace datasets error: {e}")
        return []
