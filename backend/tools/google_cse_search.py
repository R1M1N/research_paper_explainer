"""
Google CSE Search Tool - Programmable Search Engine

Provides access to Google Custom Search Engine (CSE) API.
Useful for targeted searching or as a fallback for Serper/Tavily.
Free tier: 100 queries/day.

Requires:
- GOOGLE_CSE_API_KEY
- GOOGLE_CSE_ID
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
    source: str = "google_cse"


class GoogleCSESearchTool:
    """
    Search Google via Custom Search JSON API.
    """
    
    BASE_URL = "https://www.googleapis.com/customsearch/v1"
    
    def __init__(self, api_key: str = None, cse_id: str = None):
        self.api_key = api_key or os.getenv("GOOGLE_CSE_API_KEY", "")
        self.cse_id = cse_id or os.getenv("GOOGLE_CSE_ID", "")
        
        if not self.api_key or not self.cse_id:
            logger.warning("GOOGLE_CSE_API_KEY or GOOGLE_CSE_ID not set")
    
    def is_available(self) -> bool:
        return bool(self.api_key and self.cse_id)
    
    def search(self, query: str, max_results: int = 10) -> List[SearchResult]:
        """Search Google CSE."""
        if not self.is_available():
            logger.warning("Google CSE not configured")
            return []
        
        logger.info(f"Searching Google CSE for: {query}")
        
        try:
            # Google CSE max is 10 per request
            num = min(max_results, 10)
            
            params = {
                "key": self.api_key,
                "cx": self.cse_id,
                "q": query,
                "num": num,
            }
            
            response = requests.get(self.BASE_URL, params=params, timeout=15)
            
            if response.status_code == 403:
                logger.info("[Sentient Bridge] Google CSE capacity reached. Pivoting to alternate engines.")
                return []
            elif response.status_code != 200:
                logger.debug(f"Google CSE status: {response.status_code}")
                return []
            
            data = response.json()
            results = []
            
            for item in data.get("items", []):
                results.append(SearchResult(
                    title=item.get("title", ""),
                    link=item.get("link", ""),
                    snippet=item.get("snippet", ""),
                ))
            
            logger.info(f"Google CSE returned {len(results)} results")
            return results
            
        except Exception as e:
            logger.error(f"Google CSE error: {type(e).__name__}: {e}")
            return []
