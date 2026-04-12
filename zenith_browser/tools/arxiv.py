"""
Zenith Browser Agent — ArXiv API Tool
=======================================
Search ArXiv for papers via API. Used by the Scout agent
for academic paper discovery without browsing.
"""

import re
import xml.etree.ElementTree as ET
import requests
import time
from typing import Optional, List, Dict, Any
from urllib.parse import quote


ARXIV_API_BASE = "http://export.arxiv.org/api/query"


def search_papers(
    query: str,
    max_results: int = 10,
    sort_by: str = "submittedDate",
    sort_order: str = "descending",
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    Search ArXiv papers via API.
    
    Args:
        query: Search query (supports ArXiv search syntax)
        max_results: Maximum number of results
        sort_by: Sort field (relevance, lastUpdatedDate, submittedDate)
        sort_order: ascending or descending
        
    Returns:
        List of paper info dicts
    """
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": sort_by,
        "sortOrder": sort_order,
    }

    last_error = None
    for attempt in range(2):
        try:
            response = requests.get(ARXIV_API_BASE, params=params, timeout=60)
            response.raise_for_status()
            
            # Parse XML
            root = ET.fromstring(response.text)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            
            papers = []
            for entry in root.findall("atom:entry", ns):
                title = entry.find("atom:title", ns)
                summary = entry.find("atom:summary", ns)
                published = entry.find("atom:published", ns)
                
                # Get PDF link
                pdf_url = ""
                for link in entry.findall("atom:link", ns):
                    if link.get("title") == "pdf":
                        pdf_url = link.get("href", "")
                
                # Get ID
                id_elem = entry.find("atom:id", ns)
                arxiv_id = id_elem.text if id_elem is not None else ""
                
                # Get authors
                authors = []
                for author in entry.findall("atom:author", ns):
                    name = author.find("atom:name", ns)
                    if name is not None:
                        authors.append(name.text)
                
                # Get categories
                categories = []
                for cat in entry.findall("atom:category", ns):
                    categories.append(cat.get("term", ""))
                
                papers.append({
                    "id": arxiv_id,
                    "title": title.text.strip() if title is not None else "",
                    "url": arxiv_id if arxiv_id else "",
                    "pdf_url": pdf_url,
                    "summary": summary.text.strip()[:300] if summary is not None else "",
                    "description": summary.text.strip()[:300] if summary is not None else "",
                    "authors": authors,
                    "published": published.text if published is not None else "",
                    "categories": categories,
                })
            
            return papers

        except requests.exceptions.ReadTimeout:
            print(f"⚠️ ArXiv API timed out (60s), retrying... ({attempt+1}/2)")
            last_error = "Timeout"
            time.sleep(2)
        except Exception as e:
            print(f"⚠️ ArXiv API error: {e}")
            last_error = str(e)
            break
            
    print(f"⚠️ ArXiv search failed after retries: {last_error}")
    return []


def get_paper_by_id(arxiv_id: str) -> Optional[Dict[str, Any]]:
    """Get a specific paper by ArXiv ID."""
    # Clean the ID
    arxiv_id = arxiv_id.replace("http://arxiv.org/abs/", "").replace("https://arxiv.org/abs/", "")
    
    params = {
        "id_list": arxiv_id,
    }
    
    try:
        response = requests.get(ARXIV_API_BASE, params=params, timeout=60)
        response.raise_for_status()
        
        # Re-parse
        root = ET.fromstring(response.text)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        entries = root.findall("atom:entry", ns)
        
        if entries:
            entry = entries[0]
            title = entry.find("atom:title", ns)
            summary = entry.find("atom:summary", ns)
            return {
                "id": arxiv_id,
                "title": title.text.strip() if title is not None else "",
                "summary": summary.text.strip() if summary is not None else "",
            }
    except Exception as e:
        print(f"⚠️ ArXiv paper fetch error: {e}")
    
    return None
