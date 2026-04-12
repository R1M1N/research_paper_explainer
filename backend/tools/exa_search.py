"""
Exa Search Tool - Neural Search for LLMs

Exa (formerly Metaphor) is designed for LLMs, returning high-quality
content that is clean and relevant.

Requires: EXA_API_KEY environment variable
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
    source: str = "exa"
    score: Optional[float] = None
    published_date: Optional[str] = None


class ExaSearchTool:
    """
    Search using Exa (Metaphor) Neural Search API.
    """
    
    BASE_URL = "https://api.exa.ai/search"
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("EXA_API_KEY", "")
        if not self.api_key:
            logger.warning("EXA_API_KEY not set")
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def search(self, query: str, max_results: int = 10) -> List[SearchResult]:
        """Search Exa."""
        if not self.api_key:
            return []
        
        logger.info(f"Searching Exa for: {query}")
        
        try:
            headers = {
                "x-api-key": self.api_key,
                "Content-Type": "application/json",
            }
            
            payload = {
                "query": query,
                "numResults": max_results,
                "useAutoprompt": True,  # Let Exa optimize the query for LLMs
                "contents": {
                    "text": True,  # Get text content (snippet-like)
                    "highlights": True
                }
            }
            
            response = requests.post(self.BASE_URL, json=payload, headers=headers, timeout=15)
            
            if response.status_code != 200:
                logger.error(f"Exa HTTP error: {response.status_code} - {response.text}")
                return []
            
            data = response.json()
            results = []
            
            for item in data.get("results", []):
                # Exa returns full text sometimes, we want a snippet
                snippet = ""
                if item.get("highlights"):
                     snippet = " ... ".join(item.get("highlights"))
                elif item.get("text"):
                    snippet = item.get("text")[:500]
                
                results.append(SearchResult(
                    title=item.get("title", "") or "No Title",
                    link=item.get("url", ""),
                    snippet=snippet,
                    score=item.get("score"),
                    published_date=item.get("publishedDate")
                ))
            
            logger.info(f"Exa returned {len(results)} results")
            return results
            
        except Exception as e:
            logger.error(f"Exa search error: {type(e).__name__}: {e}")
            return []
