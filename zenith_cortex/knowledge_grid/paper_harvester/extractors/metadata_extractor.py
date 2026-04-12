"""
🏷️ Metadata Extractor
======================

Extract and enrich paper metadata from various sources.

Features:
- Multi-source metadata fusion
- DOI resolution
- Citation count fetching
- Author disambiguation
- Category normalization
- Code repository detection
"""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Any
from urllib.parse import urlparse

import aiohttp

from ..types import Paper, PaperMetadata, Author, SourceType
from ..utils import extract_arxiv_id, extract_doi, parse_date

logger = logging.getLogger(__name__)


@dataclass
class EnrichmentResult:
    """Result of metadata enrichment."""
    
    success: bool = True
    fields_updated: List[str] = None
    errors: List[str] = None
    
    def __post_init__(self):
        self.fields_updated = self.fields_updated or []
        self.errors = self.errors or []


class MetadataExtractor:
    """
    Extract and enrich paper metadata from multiple sources.
    
    This class provides utilities to:
    - Extract metadata from PDF content
    - Fetch additional metadata from APIs
    - Normalize and deduplicate author names
    - Detect code repositories
    
    Usage:
        extractor = MetadataExtractor()
        
        # Enrich paper metadata
        await extractor.enrich_paper(paper)
        
        # Extract from PDF text
        metadata = extractor.extract_from_text(pdf_text)
    """
    
    # Patterns for extracting metadata from text
    ARXIV_PATTERN = r"arXiv:(\d{4}\.\d{4,5}(?:v\d+)?)"
    DOI_PATTERN = r"10\.\d{4,}/[^\s]+"
    EMAIL_PATTERN = r"[\w\.-]+@[\w\.-]+\.\w+"
    GITHUB_PATTERN = r"github\.com/[\w\-]+/[\w\-]+"
    AFFILIATION_PATTERNS = [
        r"(?:University|Institute|Lab(?:oratory)?|Department|School|College|Center|Centre)\s+(?:of|for)?\s*\w+",
        r"(?:Google|Microsoft|Meta|OpenAI|DeepMind|NVIDIA|Amazon|Apple|IBM|Intel)\s*(?:Research|AI|Labs?)?",
    ]
    
    def __init__(
        self,
        session: Optional[aiohttp.ClientSession] = None,
        semantic_scholar_key: Optional[str] = None,
    ):
        """
        Initialize the metadata extractor.
        
        Args:
            session: Optional aiohttp session
            semantic_scholar_key: Optional API key for Semantic Scholar
        """
        self._session = session
        self._owns_session = session is None
        self.semantic_scholar_key = semantic_scholar_key
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
            self._owns_session = True
        return self._session
    
    async def close(self):
        """Close the session."""
        if self._owns_session and self._session and not self._session.closed:
            await self._session.close()
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *args):
        await self.close()
    
    async def enrich_paper(
        self,
        paper: Paper,
        fetch_citations: bool = True,
        fetch_code: bool = True,
    ) -> EnrichmentResult:
        """
        Enrich paper metadata from external sources.
        
        Args:
            paper: Paper to enrich
            fetch_citations: Whether to fetch citation counts
            fetch_code: Whether to look for code repositories
            
        Returns:
            EnrichmentResult with update details
        """
        result = EnrichmentResult()
        
        # Try to get arXiv ID if missing
        if not paper.metadata.arxiv_id:
            if paper.metadata.source_url:
                arxiv_id = extract_arxiv_id(paper.metadata.source_url)
                if arxiv_id:
                    paper.metadata.arxiv_id = arxiv_id
                    result.fields_updated.append("arxiv_id")
        
        # Try to get DOI if missing
        if not paper.metadata.doi:
            doi = self._extract_doi_from_paper(paper)
            if doi:
                paper.metadata.doi = doi
                result.fields_updated.append("doi")
        
        # Fetch citation counts from Semantic Scholar
        if fetch_citations and (paper.metadata.arxiv_id or paper.metadata.doi):
            try:
                await self._fetch_citation_data(paper)
                result.fields_updated.extend([
                    "citation_count",
                    "influential_citation_count",
                ])
            except Exception as e:
                result.errors.append(f"Failed to fetch citations: {e}")
        
        # Detect code repositories
        if fetch_code and not paper.metadata.code_urls:
            code_urls = await self._find_code_repos(paper)
            if code_urls:
                paper.metadata.code_urls = code_urls
                paper.metadata.has_code = True
                result.fields_updated.append("code_urls")
        
        # Normalize author names
        self._normalize_authors(paper)
        
        return result
    
    def extract_from_text(
        self,
        text: str,
        existing_metadata: Optional[PaperMetadata] = None,
    ) -> PaperMetadata:
        """
        Extract metadata from PDF/paper text.
        
        Args:
            text: Full text of paper
            existing_metadata: Optional existing metadata to update
            
        Returns:
            Extracted metadata
        """
        metadata = existing_metadata or PaperMetadata()
        
        # Extract arXiv ID
        arxiv_match = re.search(self.ARXIV_PATTERN, text)
        if arxiv_match and not metadata.arxiv_id:
            metadata.arxiv_id = arxiv_match.group(1)
        
        # Extract DOI
        doi_match = re.search(self.DOI_PATTERN, text)
        if doi_match and not metadata.doi:
            metadata.doi = doi_match.group(0)
        
        # Extract GitHub URLs
        github_matches = re.findall(self.GITHUB_PATTERN, text, re.IGNORECASE)
        if github_matches and not metadata.code_urls:
            metadata.code_urls = [f"https://{url}" for url in github_matches]
            metadata.has_code = True
        
        # Extract keywords (look for keyword section)
        keywords_match = re.search(
            r"(?:Keywords?|Index Terms)[:\s]*([^\n]+(?:\n[^\n]+)?)",
            text,
            re.IGNORECASE
        )
        if keywords_match and not metadata.keywords:
            keywords_text = keywords_match.group(1)
            # Split by comma, semicolon, or bullet points
            keywords = re.split(r"[,;•·]\s*", keywords_text)
            metadata.keywords = [kw.strip() for kw in keywords if kw.strip()]
        
        return metadata
    
    def extract_authors_from_text(
        self,
        text: str,
        max_authors: int = 20,
    ) -> List[Author]:
        """
        Extract author information from paper text.
        
        Args:
            text: Paper text (usually first page)
            max_authors: Maximum authors to extract
            
        Returns:
            List of Author objects
        """
        authors = []
        
        # Look for author block (usually after title, before abstract)
        # This is a simplified heuristic
        
        # Try to find email addresses to identify authors
        emails = re.findall(self.EMAIL_PATTERN, text)
        
        # Extract names near emails
        for email in emails[:max_authors]:
            # Get context around email
            email_pos = text.find(email)
            if email_pos > 0:
                context = text[max(0, email_pos - 200):email_pos]
                
                # Look for name patterns
                # "Name Name" followed by affiliation or email
                name_match = re.search(
                    r"([A-Z][a-z]+\s+(?:[A-Z]\.?\s+)?[A-Z][a-z]+)",
                    context
                )
                
                if name_match:
                    name = name_match.group(1).strip()
                    
                    # Try to get affiliation
                    affiliation = None
                    for pattern in self.AFFILIATION_PATTERNS:
                        aff_match = re.search(pattern, context)
                        if aff_match:
                            affiliation = aff_match.group(0)
                            break
                    
                    author = Author(
                        name=name,
                        affiliation=affiliation,
                    )
                    
                    # Avoid duplicates
                    if not any(a.name == name for a in authors):
                        authors.append(author)
        
        return authors
    
    async def resolve_doi(self, doi: str) -> Dict[str, Any]:
        """
        Resolve DOI to get metadata from CrossRef.
        
        Args:
            doi: DOI to resolve
            
        Returns:
            Dictionary with metadata from CrossRef
        """
        session = await self._get_session()
        
        url = f"https://api.crossref.org/works/{doi}"
        
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get("message", {})
                return {}
        except Exception as e:
            logger.warning(f"DOI resolution failed: {e}")
            return {}
    
    async def _fetch_citation_data(self, paper: Paper):
        """Fetch citation data from Semantic Scholar."""
        
        session = await self._get_session()
        
        # Build paper ID for S2
        paper_id = None
        if paper.metadata.arxiv_id:
            paper_id = f"arXiv:{paper.metadata.arxiv_id}"
        elif paper.metadata.doi:
            paper_id = paper.metadata.doi
        elif paper.metadata.semantic_scholar_id:
            paper_id = paper.metadata.semantic_scholar_id
        
        if not paper_id:
            return
        
        url = f"https://api.semanticscholar.org/graph/v1/paper/{paper_id}"
        params = {"fields": "citationCount,influentialCitationCount,referenceCount"}
        
        headers = {}
        if self.semantic_scholar_key:
            headers["x-api-key"] = self.semantic_scholar_key
        
        try:
            async with session.get(url, params=params, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    paper.metadata.citation_count = data.get("citationCount", 0)
                    paper.metadata.influential_citation_count = data.get("influentialCitationCount", 0)
                    paper.metadata.reference_count = data.get("referenceCount", 0)
                    
                    if data.get("paperId"):
                        paper.metadata.semantic_scholar_id = data["paperId"]
                        
        except Exception as e:
            logger.warning(f"Failed to fetch citation data: {e}")
    
    async def _find_code_repos(self, paper: Paper) -> List[str]:
        """Find code repositories for a paper."""
        
        code_urls = []
        
        # Check Papers With Code
        if paper.metadata.arxiv_id:
            pwc_url = await self._check_papers_with_code(paper.metadata.arxiv_id)
            if pwc_url:
                code_urls.extend(pwc_url)
        
        # Search GitHub
        query = paper.title.replace(":", "")[:100]
        github_results = await self._search_github(query)
        code_urls.extend(github_results[:3])  # Limit to top 3
        
        return list(set(code_urls))  # Deduplicate
    
    async def _check_papers_with_code(self, arxiv_id: str) -> List[str]:
        """Check Papers With Code for implementations."""
        
        session = await self._get_session()
        
        url = f"https://paperswithcode.com/api/v1/papers/?arxiv_id={arxiv_id}"
        
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    results = data.get("results", [])
                    if results and results[0].get("github"):
                        return [results[0]["github"]]
                return []
        except Exception:
            return []
    
    async def _search_github(self, query: str) -> List[str]:
        """Search GitHub for repositories matching a paper title."""
        
        session = await self._get_session()
        
        # Clean query
        query = re.sub(r"[^\w\s]", "", query)
        
        url = "https://api.github.com/search/repositories"
        params = {
            "q": query,
            "sort": "stars",
            "per_page": 5,
        }
        
        try:
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    repos = []
                    for item in data.get("items", []):
                        repos.append(item["html_url"])
                    return repos
                return []
        except Exception:
            return []
    
    def _extract_doi_from_paper(self, paper: Paper) -> Optional[str]:
        """Try to extract DOI from paper content."""
        
        # Check abstract
        if paper.abstract:
            doi = extract_doi(paper.abstract)
            if doi:
                return doi
        
        # Check source URL
        if paper.metadata.source_url:
            doi = extract_doi(paper.metadata.source_url)
            if doi:
                return doi
        
        return None
    
    def _normalize_authors(self, paper: Paper):
        """Normalize author names for consistency."""
        
        for author in paper.authors:
            # Strip extra whitespace
            author.name = " ".join(author.name.split())
            
            # Handle "Last, First" format
            if "," in author.name:
                parts = author.name.split(",", 1)
                if len(parts) == 2:
                    author.name = f"{parts[1].strip()} {parts[0].strip()}"
    
    @staticmethod
    def normalize_category(category: str) -> str:
        """
        Normalize a category string.
        
        Handles various formats:
        - "cs.AI" -> "cs.AI"
        - "Computer Vision" -> "cs.CV"
        - "machine learning" -> "cs.LG"
        """
        category = category.strip()
        
        # Already in arXiv format
        if re.match(r"[a-z]{2,}\.[A-Z]{2}", category):
            return category
        
        # Map common names to arXiv categories
        mappings = {
            "artificial intelligence": "cs.AI",
            "machine learning": "cs.LG",
            "computer vision": "cs.CV",
            "natural language processing": "cs.CL",
            "nlp": "cs.CL",
            "robotics": "cs.RO",
            "computer science": "cs",
            "deep learning": "cs.LG",
            "neural networks": "cs.NE",
            "reinforcement learning": "cs.LG",
        }
        
        lower = category.lower()
        for name, arxiv_cat in mappings.items():
            if name in lower:
                return arxiv_cat
        
        return category
