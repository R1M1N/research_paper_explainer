"""
Jina Search Tool - Neural Search & Reader API

Jina provides both neural web search and a Reader API that converts
any URL to clean, LLM-friendly text.

Two modes:
- search(query) → AI-powered web search results
- read(url) → Clean text extraction from any URL

Requires: JINA_API_KEY environment variable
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
    source: str = "jina"


class JinaSearchTool:
    """
    Search and read the web using Jina's AI APIs.
    
    Features:
    - Neural search: AI-powered web search
    - Reader API: converts any URL to clean Markdown/text
    """
    
    SEARCH_URL = "https://s.jina.ai/"
    READER_URL = "https://r.jina.ai/"
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("JINA_API_KEY", "")
        if not self.api_key:
            logger.warning("JINA_API_KEY not set — Jina tools will be unavailable")
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def search(self, query: str, max_results: int = 10) -> List[SearchResult]:
        """Search the web using Jina's neural search."""
        if not self.api_key:
            logger.warning("Jina API key not configured")
            return []
        
        logger.info(f"Searching Jina for: {query}")
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Accept": "application/json",
                "X-Retain-Images": "none",
            }
            
            response = requests.get(
                f"{self.SEARCH_URL}{query}",
                headers=headers,
                timeout=20,
            )
            
            if response.status_code != 200:
                logger.error(f"Jina search HTTP error: {response.status_code}")
                return []
            
            data = response.json()
            results = []
            
            for item in data.get("data", []):
                if len(results) >= max_results:
                    break
                results.append(SearchResult(
                    title=item.get("title", ""),
                    link=item.get("url", ""),
                    snippet=item.get("description", "") or item.get("content", "")[:500],
                ))
            
            logger.info(f"Jina returned {len(results)} results")
            return results
            
        except Exception as e:
            logger.error(f"Jina search error: {type(e).__name__}: {e}")
            return []
    
    def read_url(self, url: str) -> Optional[str]:
        """
        Convert a URL to clean text/markdown using Jina Reader.
        
        This is an alternative to Firecrawl/ReaderLM for extracting
        clean content from a web page.
        
        Returns:
            Clean text/markdown content, or None on failure
        """
        if not self.api_key:
            return None
        
        logger.info(f"Jina Reader: extracting {url}")
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Accept": "text/plain",
                "X-Retain-Images": "none",
            }
            
            response = requests.get(
                f"{self.READER_URL}{url}",
                headers=headers,
                timeout=30,
            )
            
            if response.status_code == 200:
                return response.text
            else:
                logger.error(f"Jina Reader error: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Jina Reader error: {type(e).__name__}: {e}")
            return None
