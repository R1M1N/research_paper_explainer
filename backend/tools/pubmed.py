"""
PubMed/PMC API Tool - Access 8M+ Biomedical Research Articles

Uses NCBI E-utilities for searching PubMed and PubMed Central.
Documentation: https://www.ncbi.nlm.nih.gov/books/NBK25500/

Features:
- PubMed abstract search
- PMC full-text search
- MeSH term queries
- Citation retrieval
"""

import logging
import asyncio
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
import aiohttp
import os
import re

logger = logging.getLogger(__name__)

# NCBI E-utilities base URLs
PUBMED_SEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
PUBMED_FETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
PUBMED_SUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"


@dataclass
class PubMedPaper:
    """Paper information from PubMed/PMC"""
    pmid: str
    pmcid: Optional[str]
    title: str
    authors: List[str]
    abstract: str
    year: Optional[int]
    doi: Optional[str]
    journal: str
    keywords: List[str] = field(default_factory=list)
    mesh_terms: List[str] = field(default_factory=list)
    pmc_url: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "pmid": self.pmid,
            "pmcid": self.pmcid,
            "title": self.title,
            "authors": self.authors,
            "abstract": self.abstract,
            "year": self.year,
            "doi": self.doi,
            "journal": self.journal,
            "keywords": self.keywords,
            "mesh_terms": self.mesh_terms,
            "pmc_url": self.pmc_url,
            "source": "pubmed"
        }
    
    @property
    def download_url(self) -> Optional[str]:
        """Get PDF download URL if available via PMC"""
        if self.pmcid:
            return f"https://www.ncbi.nlm.nih.gov/pmc/articles/{self.pmcid}/pdf/"
        return None


class PubMedTool:
    """
    Tool for searching PubMed and PubMed Central.
    
    No API key required, but rate limited to 3 requests/second without key.
    With API key (NCBI_API_KEY env var): 10 requests/second.
    
    Usage:
        tool = PubMedTool()
        results = await tool.search("CRISPR gene editing", limit=10)
    """
    
    def __init__(self, api_key: Optional[str] = None, email: Optional[str] = None):
        """
        Initialize PubMed tool.
        
        Args:
            api_key: NCBI API key (optional but recommended)
            email: Contact email (required by NCBI for heavy usage)
        """
        self.api_key = api_key or os.getenv("NCBI_API_KEY")
        self.email = email or os.getenv("NCBI_EMAIL", "researcher@example.com")
        
        self.base_params = {
            "tool": "research_paper_explainer",
            "email": self.email,
        }
        if self.api_key:
            self.base_params["api_key"] = self.api_key
    
    async def search(
        self,
        query: str,
        limit: int = 10,
        database: str = "pubmed",
        sort: str = "relevance",
        min_date: Optional[str] = None,
        max_date: Optional[str] = None
    ) -> List[PubMedPaper]:
        """
        Search PubMed for papers.
        
        Args:
            query: Search query (supports MeSH terms)
            limit: Maximum results
            database: 'pubmed' or 'pmc'
            sort: 'relevance' or 'pub_date'
            min_date: Minimum publication date (YYYY/MM/DD)
            max_date: Maximum publication date (YYYY/MM/DD)
            
        Returns:
            List of PubMedPaper objects
        """
        # Step 1: Search to get PMIDs
        pmids = await self._esearch(query, limit, database, sort, min_date, max_date)
        
        if not pmids:
            return []
        
        # Step 2: Fetch paper details
        papers = await self._efetch(pmids, database)
        
        return papers
    
    async def _esearch(
        self,
        query: str,
        limit: int,
        database: str,
        sort: str,
        min_date: Optional[str],
        max_date: Optional[str]
    ) -> List[str]:
        """Execute ESearch to get PMIDs"""
        params = {
            **self.base_params,
            "db": database,
            "term": query,
            "retmax": limit,
            "retmode": "json",
            "sort": sort,
        }
        
        if min_date:
            params["mindate"] = min_date
        if max_date:
            params["maxdate"] = max_date
            params["datetype"] = "pdat"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(PUBMED_SEARCH_URL, params=params) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        result = data.get("esearchresult", {})
                        return result.get("idlist", [])
                    else:
                        logger.error(f"PubMed search error: {resp.status}")
                        return []
        except Exception as e:
            logger.error(f"PubMed esearch error: {e}")
            return []
    
    async def _efetch(self, pmids: List[str], database: str = "pubmed") -> List[PubMedPaper]:
        """Fetch paper details for PMIDs"""
        params = {
            **self.base_params,
            "db": database,
            "id": ",".join(pmids),
            "rettype": "xml",
            "retmode": "xml",
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(PUBMED_FETCH_URL, params=params) as resp:
                    if resp.status == 200:
                        xml_text = await resp.text()
                        return self._parse_pubmed_xml(xml_text)
                    else:
                        logger.error(f"PubMed fetch error: {resp.status}")
                        return []
        except Exception as e:
            logger.error(f"PubMed efetch error: {e}")
            return []
    
    def _parse_pubmed_xml(self, xml_text: str) -> List[PubMedPaper]:
        """Parse PubMed XML response"""
        papers = []
        
        try:
            root = ET.fromstring(xml_text)
            
            for article in root.findall(".//PubmedArticle"):
                try:
                    medline = article.find(".//MedlineCitation")
                    if medline is None:
                        continue
                    
                    # PMID
                    pmid_elem = medline.find("PMID")
                    pmid = pmid_elem.text if pmid_elem is not None else ""
                    
                    # Article info
                    article_elem = medline.find("Article")
                    if article_elem is None:
                        continue
                    
                    # Title
                    title_elem = article_elem.find("ArticleTitle")
                    title = title_elem.text if title_elem is not None else "Unknown Title"
                    
                    # Abstract
                    abstract_parts = []
                    for abs_text in article_elem.findall(".//AbstractText"):
                        if abs_text.text:
                            abstract_parts.append(abs_text.text)
                    abstract = " ".join(abstract_parts)
                    
                    # Authors
                    authors = []
                    for author in article_elem.findall(".//Author"):
                        lastname = author.find("LastName")
                        forename = author.find("ForeName")
                        if lastname is not None:
                            name = lastname.text
                            if forename is not None:
                                name = f"{forename.text} {name}"
                            authors.append(name)
                    
                    # Journal
                    journal_elem = article_elem.find(".//Journal/Title")
                    journal = journal_elem.text if journal_elem is not None else ""
                    
                    # Year
                    year = None
                    pub_date = article_elem.find(".//PubDate/Year")
                    if pub_date is not None and pub_date.text:
                        year = int(pub_date.text)
                    
                    # DOI and PMCID
                    doi = None
                    pmcid = None
                    for article_id in article.findall(".//ArticleId"):
                        id_type = article_id.get("IdType", "")
                        if id_type == "doi" and article_id.text:
                            doi = article_id.text
                        elif id_type == "pmc" and article_id.text:
                            pmcid = article_id.text
                    
                    # MeSH terms
                    mesh_terms = []
                    for mesh in medline.findall(".//MeshHeading/DescriptorName"):
                        if mesh.text:
                            mesh_terms.append(mesh.text)
                    
                    # Keywords
                    keywords = []
                    for kw in medline.findall(".//Keyword"):
                        if kw.text:
                            keywords.append(kw.text)
                    
                    paper = PubMedPaper(
                        pmid=pmid,
                        pmcid=pmcid,
                        title=title,
                        authors=authors,
                        abstract=abstract,
                        year=year,
                        doi=doi,
                        journal=journal,
                        keywords=keywords,
                        mesh_terms=mesh_terms,
                        pmc_url=f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmcid}/" if pmcid else None
                    )
                    papers.append(paper)
                    
                except Exception as e:
                    logger.warning(f"Error parsing PubMed article: {e}")
                    continue
                    
        except ET.ParseError as e:
            logger.error(f"XML parse error: {e}")
        
        return papers
    
    async def get_paper_by_pmid(self, pmid: str) -> Optional[PubMedPaper]:
        """Get paper details by PMID"""
        papers = await self._efetch([pmid])
        return papers[0] if papers else None
    
    async def search_mesh(self, mesh_term: str, limit: int = 10) -> List[PubMedPaper]:
        """
        Search using MeSH (Medical Subject Headings) term.
        
        Args:
            mesh_term: MeSH subject heading
            limit: Maximum results
            
        Returns:
            List of papers with this MeSH heading
        """
        query = f'"{mesh_term}"[MeSH Terms]'
        return await self.search(query, limit)


# Synchronous wrapper
def search_pubmed_sync(query: str, limit: int = 10) -> List[Dict]:
    """Synchronous wrapper for PubMed search"""
    tool = PubMedTool()
    loop = asyncio.new_event_loop()
    try:
        results = loop.run_until_complete(tool.search(query, limit))
        return [p.to_dict() for p in results]
    finally:
        loop.close()
