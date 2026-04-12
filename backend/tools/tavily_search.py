"""
Tavily Search Tool - High-Quality AI Search API

Tavily provides AI-optimized search results with relevance scoring.
Free tier: ~1000 searches/month.

Requires: TAVILY_API_KEY environment variable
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
    source: str = "tavily"
    score: Optional[float] = None


class TavilySearchTool:
    """
    Search the web using Tavily's AI-optimized search API.
    
    Tavily returns high-quality, relevant results specifically designed
    for AI agent consumption — cleaner than raw Google results.
    """
    
    BASE_URL = "https://api.tavily.com/search"
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("TAVILY_API_KEY", "")
        if not self.api_key:
            logger.warning("TAVILY_API_KEY not set — Tavily search will be unavailable")
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def search(self, query: str, max_results: int = 10) -> List[SearchResult]:
        """Search Tavily for the query."""
        if not self.api_key:
            logger.warning("Tavily API key not configured")
            return []
        
        logger.info(f"Searching Tavily for: {query}")
        
        try:
            payload = {
                "api_key": self.api_key,
                "query": query,
                "search_depth": "basic",
                "max_results": max_results,
                "include_answer": False,
            }
            
            response = requests.post(self.BASE_URL, json=payload, timeout=15)
            
            if response.status_code == 401:
                logger.info("[Sentient Bridge] Tavily authentication inactive.")
                return []
            elif response.status_code == 429:
                logger.info("[Sentient Bridge] Tavily capacity reached. Switching to Sentient Multi-Routing.")
                return []
            elif response.status_code != 200:
                logger.debug(f"Tavily status: {response.status_code}")
                return []
            
            data = response.json()
            results = []
            
            for item in data.get("results", []):
                results.append(SearchResult(
                    title=item.get("title", ""),
                    link=item.get("url", ""),
                    snippet=item.get("content", "")[:500],
                    score=item.get("score"),
                ))
            
            logger.info(f"Tavily returned {len(results)} results")
            return results
            
        except requests.ConnectionError:
            logger.error("Tavily API unreachable — check network connection")
            return []
        except requests.Timeout:
            logger.error("Tavily request timed out")
            return []
        except Exception as e:
            logger.error(f"Tavily error: {type(e).__name__}: {e}")
            return []
