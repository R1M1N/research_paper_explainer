"""
SearXNG Search Tool - Metasearch Aggregator

Connects to a local SearXNG Docker instance to provide Google-quality
metasearch results from 70+ search engines, with zero API costs.

Requires: SearXNG Docker container running on localhost:8080
  docker compose -f docker-compose.searxng.yml up -d
"""

import logging
import requests
import urllib.parse
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class SearchResult:
    title: str
    link: str
    snippet: str
    source: str = "searxng"
    engines: Optional[List[str]] = None


class SearXNGTool:
    """
    Tool for searching the web using a local SearXNG instance.
    
    Features:
    - Health check before search
    - Configurable timeout and retries
    - Category-based search (general, science, news, it, etc.)
    - Detailed error logging (connection refused vs timeout vs HTTP)
    """
    
    def __init__(self, base_url: str = "http://localhost:8888", timeout: int = 15):
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self._available: Optional[bool] = None  # Cached availability
    
    def is_available(self) -> bool:
        """Check if SearXNG instance is reachable."""
        try:
            resp = requests.get(f"{self.base_url}/healthz", timeout=3)
            self._available = resp.status_code == 200
        except requests.ConnectionError:
            # Some SearXNG versions don't have /healthz, try root
            try:
                resp = requests.get(self.base_url, timeout=3)
                self._available = resp.status_code == 200
            except Exception:
                self._available = False
        except Exception:
            self._available = False
        return self._available
        
    def search(
        self,
        query: str,
        max_results: int = 15,
        categories: str = "general"
    ) -> List[SearchResult]:
        """
        Search SearXNG for the query.
        
        Args:
            query: Search query string
            max_results: Maximum results to return (default 15)
            categories: SearXNG categories - general, science, news, it, files, etc.
            
        Returns:
            List of SearchResult objects (empty list on failure)
        """
        logger.info(f"Searching SearXNG ({categories}) for: {query}")
        results = []
        
        try:
            params = {
                "q": query,
                "format": "json",
                "categories": categories,
            }
            url = f"{self.base_url}/search?{urllib.parse.urlencode(params)}"
            
            response = requests.get(url, timeout=self.timeout)
            
            if response.status_code != 200:
                logger.error(f"SearXNG HTTP error: {response.status_code} - {response.text[:200]}")
                return []
                
            data = response.json()
            
            for result in data.get('results', []):
                if len(results) >= max_results:
                    break
                    
                title = result.get('title', '')
                link = result.get('url', '')
                snippet = result.get('content', '') or result.get('snippet', '')
                engines = result.get('engines', [])
                
                if title and link:
                    results.append(SearchResult(
                        title=title,
                        link=link,
                        snippet=snippet,
                        engines=engines
                    ))
                        
            logger.info(f"SearXNG: {len(results)} results from engines: {data.get('number_of_results', 'N/A')}")
            return results
            
        except requests.ConnectionError:
            logger.error("SearXNG connection refused — is the Docker container running? "
                        "Start with: docker compose -f docker-compose.searxng.yml up -d")
            self._available = False
            return []
        except requests.Timeout:
            logger.error(f"SearXNG timed out after {self.timeout}s for query: {query}")
            return []
        except requests.exceptions.JSONDecodeError:
            logger.error("SearXNG returned non-JSON response — check if format=json is supported")
            return []
        except Exception as e:
            logger.error(f"SearXNG unexpected error: {type(e).__name__}: {e}")
            return []


if __name__ == "__main__":
    # Test
    logging.basicConfig(level=logging.INFO)
    tool = SearXNGTool()
    
    print(f"SearXNG available: {tool.is_available()}")
    
    if tool.is_available():
        res = tool.search("latest news on AI agents")
        for r in res:
            print(f"- [{', '.join(r.engines or [])}] {r.title}: {r.link}")
    else:
        print("SearXNG is not running. Start with:")
        print("  docker compose -f docker-compose.searxng.yml up -d")
