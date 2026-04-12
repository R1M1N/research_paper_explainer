"""
Web Search Tool - DuckDuckGo Scraper

Provides web search capabilities without requiring API keys.
"""

import logging
import urllib.parse
import re
from typing import List, Dict, Any, Optional
import requests
from bs4 import BeautifulSoup
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class SearchResult:
    title: str
    link: str
    snippet: str
    source: str = "web"

class WebSearchTool:
    """
    Tool for searching the web using DuckDuckGo HTML scraping.
    """
    
    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        
    def search(self, query: str, max_results: int = 10) -> List[SearchResult]:
        """
        Search DuckDuckGo for the query.
        """
        logger.info(f"Searching web for: {query}")
        results = []
        
        try:
            # Construct URL
            url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
            
            # Request
            response = requests.get(url, headers=self.headers, timeout=10)
            if response.status_code != 200:
                logger.error(f"DuckDuckGo search failed: {response.status_code}")
                return []
                
            # Parse
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Extract results
            # DDG HTML structure often changes, but usually has 'result__body'
            for result in soup.find_all('div', class_='result'):
                if len(results) >= max_results:
                    break
                    
                title_tag = result.find('a', class_='result__a')
                snippet_tag = result.find('a', class_='result__snippet')
                
                if title_tag and snippet_tag:
                    title = title_tag.get_text(strip=True)
                    link = title_tag['href']
                    snippet = snippet_tag.get_text(strip=True)
                    
                    if link:
                        results.append(SearchResult(
                            title=title,
                            link=link,
                            snippet=snippet
                        ))
                        
            logger.info(f"Found {len(results)} web results")
            return results
            
        except Exception as e:
            logger.error(f"Web search error: {e}")
            return []

if __name__ == "__main__":
    # Test
    logging.basicConfig(level=logging.INFO)
    tool = WebSearchTool()
    res = tool.search("latest developments in solid state batteries")
    for r in res:
        print(f"- {r.title}: {r.link}")
