"""
LinkUp Search Tool - Deep Web Search

LinkUp provides 1:1 access to premium sources and deep web content.
Requires: LINKUP_API_KEY environment variable.
"""

import logging
import os
import requests
from typing import List, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    title: str
    link: str
    snippet: str
    source: str = "linkup"


class LinkUpSearchTool:
    """
    Search using LinkUp API.
    """
    
    BASE_URL = "https://api.linkup.so/v1/search"
    
    def __init__(self, api_key: str = None):
        # Use LINKUP_KEY to match .env.keys
        self.api_key = api_key or os.getenv("LINKUP_KEY") or os.getenv("LINKUP_API_KEY", "")
        if not self.api_key:
            logger.warning("LINKUP_KEY not set")
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def search(self, query: str, max_results: int = 10) -> List[SearchResult]:
        """Search LinkUp."""
        if not self.api_key:
            return []
        
        logger.info(f"Searching LinkUp for: {query}")
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
            }
            
            params = {
                "q": query,
                "limit": max_results,
                "depth": "standard", # or 'deep'
                "output": "json"
            }
            
            response = requests.get(self.BASE_URL, params=params, headers=headers, timeout=20)
            
            if response.status_code != 200:
                logger.error(f"LinkUp HTTP error: {response.status_code} - {response.text}")
                return []
            
            data = response.json()
            results = []
            
            for item in data.get("results", []):
                results.append(SearchResult(
                    title=item.get("name", "") or item.get("title", ""),
                    link=item.get("url", ""),
                    snippet=item.get("description", "") or item.get("content", "")[:500],
                ))
            
            logger.info(f"LinkUp returned {len(results)} results")
            return results
            
        except Exception as e:
            logger.error(f"LinkUp search error: {type(e).__name__}: {e}")
            return []
