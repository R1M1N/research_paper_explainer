"""
Serper Search Tool - Google SERP API

Provides access to Google search results via the Serper API.
Free tier: 2,500 searches (one-time credit).

Requires: SERPER_API_KEY environment variable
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
    source: str = "serper"
    position: Optional[int] = None


class SerperSearchTool:
    """
    Search Google via the Serper API.
    
    Returns real Google SERP results including organic results,
    knowledge graph, and related searches.
    """
    
    BASE_URL = "https://google.serper.dev/search"
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("SERPER_API_KEY", "")
        if not self.api_key:
            logger.warning("SERPER_API_KEY not set — Serper search will be unavailable")
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def search(self, query: str, max_results: int = 10) -> List[SearchResult]:
        """Search Google via Serper API."""
        if not self.api_key:
            logger.warning("Serper API key not configured")
            return []
        
        logger.info(f"Searching Serper (Google) for: {query}")
        
        try:
            headers = {
                "X-API-KEY": self.api_key,
                "Content-Type": "application/json",
            }
            
            payload = {
                "q": query,
                "num": max_results,
            }
            
            response = requests.post(self.BASE_URL, json=payload, headers=headers, timeout=15)
            
            if response.status_code == 401:
                logger.info("[Sentient Bridge] Serper authentication inactive.")
                return []
            elif response.status_code == 429:
                logger.info("[Sentient Bridge] Serper capacity reached. Transitioning to local/alt discovery.")
                return []
            elif response.status_code != 200:
                logger.debug(f"Serper status: {response.status_code}")
                return []
            
            data = response.json()
            results = []
            
            for item in data.get("organic", []):
                if len(results) >= max_results:
                    break
                results.append(SearchResult(
                    title=item.get("title", ""),
                    link=item.get("link", ""),
                    snippet=item.get("snippet", ""),
                    position=item.get("position"),
                ))
            
            logger.info(f"Serper returned {len(results)} results")
            return results
            
        except requests.ConnectionError:
            logger.error("Serper API unreachable")
            return []
        except requests.Timeout:
            logger.error("Serper request timed out")
            return []
        except Exception as e:
            logger.error(f"Serper error: {type(e).__name__}: {e}")
            return []
