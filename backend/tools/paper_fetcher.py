"""
Paper Fetcher Tool

Download research papers from various sources:
- arXiv (by ID or URL)
- Direct URL download
- Semantic Scholar API (future)
"""

import logging
import os
import re
import tempfile
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
import urllib.request
import urllib.error

logger = logging.getLogger(__name__)

# Try to import arxiv package
try:
    import arxiv
    HAS_ARXIV = True
except ImportError:
    HAS_ARXIV = False
    logger.warning("arxiv package not installed. arXiv fetching will be limited.")


class PaperFetcher:
    """
    Tool for fetching research papers from online sources.
    
    Supports:
    - arXiv papers by ID (e.g., "2506.18096" or "arXiv:2506.18096")
    - Direct PDF URLs
    - arXiv URLs (e.g., "https://arxiv.org/abs/2506.18096")
    """
    
    ARXIV_ID_PATTERN = re.compile(r'(\d{4}\.\d{4,5})(v\d+)?')
    ARXIV_URL_PATTERN = re.compile(r'arxiv\.org/(abs|pdf)/(\d{4}\.\d{4,5})')
    
    def __init__(self, download_dir: str = None):
        self.download_dir = download_dir or tempfile.gettempdir()
        os.makedirs(self.download_dir, exist_ok=True)
        logger.info(f"PaperFetcher initialized. Download dir: {self.download_dir}")
    
    def fetch(self, source: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        """
        Fetch a paper from the given source.
        
        Args:
            source: arXiv ID, arXiv URL, or direct PDF URL
            
        Returns:
            Tuple of (file_path, metadata) or (None, None) on failure
        """
        # Check if it's an arXiv ID or URL
        arxiv_id = self._extract_arxiv_id(source)
        if arxiv_id:
            return self._fetch_from_arxiv(arxiv_id)
        
        # Check if it's a direct URL
        if source.startswith('http://') or source.startswith('https://'):
            return self._fetch_from_url(source)
        
        logger.error(f"Could not parse source: {source}")
        return None, None
    
    def _extract_arxiv_id(self, source: str) -> Optional[str]:
        """Extract arXiv ID from various formats"""
        # Check direct URL
        url_match = self.ARXIV_URL_PATTERN.search(source)
        if url_match:
            return url_match.group(2)
        
        # Check ID pattern (with or without arXiv: prefix)
        source = source.replace('arXiv:', '').replace('arxiv:', '').strip()
        id_match = self.ARXIV_ID_PATTERN.search(source)
        if id_match:
            return id_match.group(1)
        
        return None
    
    def _fetch_from_arxiv(self, arxiv_id: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        """Fetch a paper from arXiv using the arxiv package"""
        logger.info(f"Fetching paper from arXiv: {arxiv_id}")
        
        if HAS_ARXIV:
            return self._fetch_arxiv_with_package(arxiv_id)
        else:
            return self._fetch_arxiv_direct(arxiv_id)
    
    def _fetch_arxiv_with_package(self, arxiv_id: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        """Fetch using the arxiv Python package"""
        try:
            # Search for the paper
            search = arxiv.Search(id_list=[arxiv_id])
            results = list(search.results())
            
            if not results:
                logger.error(f"Paper not found on arXiv: {arxiv_id}")
                return None, None
            
            paper = results[0]
            
            # Download the PDF
            filename = f"{arxiv_id.replace('.', '_')}.pdf"
            filepath = os.path.join(self.download_dir, filename)
            
            paper.download_pdf(dirpath=self.download_dir, filename=filename)
            
            # Extract metadata
            metadata = {
                "arxiv_id": arxiv_id,
                "title": paper.title,
                "authors": [author.name for author in paper.authors],
                "abstract": paper.summary,
                "published": paper.published.isoformat() if paper.published else None,
                "updated": paper.updated.isoformat() if paper.updated else None,
                "categories": paper.categories,
                "primary_category": paper.primary_category,
                "pdf_url": paper.pdf_url,
                "source": "arxiv"
            }
            
            logger.info(f"Successfully fetched: {paper.title}")
            return filepath, metadata
            
        except Exception as e:
            logger.error(f"Error fetching from arXiv: {e}")
            return None, None
    
    def _fetch_arxiv_direct(self, arxiv_id: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        """Fetch arXiv paper directly via URL (without arxiv package)"""
        try:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
            filename = f"{arxiv_id.replace('.', '_')}.pdf"
            filepath = os.path.join(self.download_dir, filename)
            
            # Download PDF
            urllib.request.urlretrieve(pdf_url, filepath)
            
            # Basic metadata (limited without arxiv package)
            metadata = {
                "arxiv_id": arxiv_id,
                "title": f"arXiv:{arxiv_id}",  # Title unknown
                "pdf_url": pdf_url,
                "source": "arxiv"
            }
            
            logger.info(f"Successfully downloaded: {arxiv_id}")
            return filepath, metadata
            
        except Exception as e:
            logger.error(f"Error downloading arXiv PDF: {e}")
            return None, None
    
    def _fetch_from_url(self, url: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        """Download a PDF from a direct URL"""
        logger.info(f"Fetching paper from URL: {url}")
        
        try:
            # Generate filename from URL
            filename = url.split('/')[-1]
            if not filename.endswith('.pdf'):
                filename = f"paper_{hash(url) % 10000}.pdf"
            
            filepath = os.path.join(self.download_dir, filename)
            
            # Download
            urllib.request.urlretrieve(url, filepath)
            
            # Basic metadata
            metadata = {
                "title": filename.replace('.pdf', ''),
                "pdf_url": url,
                "source": "url"
            }
            
            logger.info(f"Successfully downloaded: {filename}")
            return filepath, metadata
            
        except Exception as e:
            logger.error(f"Error downloading from URL: {e}")
            return None, None
    
    def is_valid_source(self, source: str) -> bool:
        """Check if a source string is valid"""
        if self._extract_arxiv_id(source):
            return True
        if source.startswith('http://') or source.startswith('https://'):
            return True
        return False
