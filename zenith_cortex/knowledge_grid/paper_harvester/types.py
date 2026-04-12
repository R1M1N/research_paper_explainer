"""
🧬 Paper Harvester Type Definitions
===================================

Comprehensive type definitions for the Paper Harvester module.
Uses Pydantic for validation and dataclasses for lightweight structures.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from pathlib import Path
from typing import Optional, List, Dict, Any, Set
from pydantic import BaseModel, Field, HttpUrl, validator


# =============================================================================
# Enums
# =============================================================================

class SourceType(str, Enum):
    """Sources from which papers can be harvested."""
    ARXIV = "arxiv"
    HUGGINGFACE = "huggingface"
    SEMANTIC_SCHOLAR = "semantic_scholar"
    PAPERS_WITH_CODE = "papers_with_code"
    OPENREVIEW = "openreview"
    RSS_FEED = "rss_feed"
    GITHUB = "github"
    GOOGLE_SCHOLAR = "google_scholar"
    ACL_ANTHOLOGY = "acl_anthology"
    PUBMED = "pubmed"
    CORE = "core"
    
    
class PaperStatus(str, Enum):
    """Status of paper in the harvesting pipeline."""
    DISCOVERED = "discovered"          # Found via search/RSS
    METADATA_FETCHED = "metadata_fetched"  # Rich metadata retrieved
    PDF_DOWNLOADED = "pdf_downloaded"  # PDF saved locally
    TEXT_EXTRACTED = "text_extracted"  # Full text extracted
    CITATIONS_MAPPED = "citations_mapped"  # Citation graph built
    INDEXED = "indexed"                # Added to vector DB
    SUMMARIZED = "summarized"          # AI summary generated
    EXPIRED = "expired"                # Old/outdated paper
    FAILED = "failed"                  # Processing failed


class CategoryFilter(str, Enum):
    """ArXiv-style category filters for focused harvesting."""
    # Computer Science
    CS_AI = "cs.AI"          # Artificial Intelligence
    CS_CL = "cs.CL"          # Computation and Language (NLP)
    CS_CV = "cs.CV"          # Computer Vision
    CS_LG = "cs.LG"          # Machine Learning
    CS_RO = "cs.RO"          # Robotics
    CS_CR = "cs.CR"          # Cryptography and Security
    CS_SE = "cs.SE"          # Software Engineering
    CS_NE = "cs.NE"          # Neural and Evolutionary Computing
    CS_IR = "cs.IR"          # Information Retrieval
    CS_HC = "cs.HC"          # Human-Computer Interaction
    CS_MA = "cs.MA"          # Multiagent Systems
    
    # Statistics & Math
    STAT_ML = "stat.ML"      # Machine Learning (Stats)
    MATH_OC = "math.OC"      # Optimization and Control
    
    # Physics
    QUANT_PH = "quant-ph"    # Quantum Physics
    
    # Electrical Engineering
    EESS_SP = "eess.SP"      # Signal Processing
    EESS_IV = "eess.IV"      # Image and Video Processing
    
    # Custom (for other sources)
    ROBOTICS = "robotics"
    DRONES = "drones"
    SPATIAL_COMPUTING = "spatial_computing"
    CYBERSECURITY = "cybersecurity"
    FINANCE = "finance"
    LLM_AGENTS = "llm_agents"


class ConferenceType(str, Enum):
    """Major ML/AI conferences tracked by the harvester."""
    NEURIPS = "NeurIPS"
    ICML = "ICML"
    ICLR = "ICLR"
    CVPR = "CVPR"
    ECCV = "ECCV"
    ICCV = "ICCV"
    ACL = "ACL"
    EMNLP = "EMNLP"
    ICRA = "ICRA"
    IROS = "IROS"
    AAAI = "AAAI"
    IJCAI = "IJCAI"
    USENIX = "USENIX"
    S_AND_P = "S&P"
    CCS = "CCS"


# =============================================================================
# Data Models (Pydantic for validation)
# =============================================================================

class Author(BaseModel):
    """Author information with optional ORCID and affiliation."""
    name: str
    orcid: Optional[str] = None
    affiliation: Optional[str] = None
    h_index: Optional[int] = None
    paper_count: Optional[int] = None
    semantic_scholar_id: Optional[str] = None
    
    @property
    def normalized_name(self) -> str:
        """Normalize author name for deduplication."""
        return self.name.lower().strip()


class Citation(BaseModel):
    """Citation reference between papers."""
    citing_paper_id: str          # Paper that cites
    cited_paper_id: str           # Paper being cited
    context: Optional[str] = None # Citation context snippet
    intent: Optional[str] = None  # background, methodology, result
    is_influential: bool = False
    
    
class PaperMetadata(BaseModel):
    """Rich metadata for a research paper."""
    # Core identifiers
    arxiv_id: Optional[str] = None
    doi: Optional[str] = None
    semantic_scholar_id: Optional[str] = None
    openreview_id: Optional[str] = None
    pwc_id: Optional[str] = None  # Papers With Code ID
    
    # Publication info
    published_date: Optional[datetime] = None
    updated_date: Optional[datetime] = None
    version: int = 1
    conference: Optional[str] = None
    journal: Optional[str] = None
    venue: Optional[str] = None
    
    # Classification
    categories: List[str] = Field(default_factory=list)
    primary_category: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    
    # Metrics
    citation_count: int = 0
    influential_citation_count: int = 0
    reference_count: int = 0
    download_count: int = 0
    
    # Code and Data
    has_code: bool = False
    code_urls: List[str] = Field(default_factory=list)
    dataset_urls: List[str] = Field(default_factory=list)
    model_urls: List[str] = Field(default_factory=list)
    
    # PDF info
    pdf_url: Optional[str] = None
    pdf_size_bytes: Optional[int] = None
    page_count: Optional[int] = None
    
    # Source tracking
    source: SourceType = SourceType.ARXIV
    source_url: Optional[str] = None


class Paper(BaseModel):
    """
    Complete paper representation with content and metadata.
    This is the primary data model used throughout the harvester.
    """
    # Core identification
    id: str                           # Unique internal ID (semantic hash)
    title: str
    abstract: str
    authors: List[Author] = Field(default_factory=list)
    
    # Metadata
    metadata: PaperMetadata = Field(default_factory=PaperMetadata)
    
    # Content (populated after extraction)
    full_text: Optional[str] = None
    sections: Dict[str, str] = Field(default_factory=dict)  # section_name -> content
    figures: List[Dict[str, Any]] = Field(default_factory=list)
    tables: List[Dict[str, Any]] = Field(default_factory=list)
    equations: List[str] = Field(default_factory=list)
    
    # References and citations
    references: List[str] = Field(default_factory=list)  # Paper IDs this cites
    cited_by: List[str] = Field(default_factory=list)    # Paper IDs that cite this
    
    # Processing state
    status: PaperStatus = PaperStatus.DISCOVERED
    harvested_at: datetime = Field(default_factory=datetime.utcnow)
    last_updated: datetime = Field(default_factory=datetime.utcnow)
    
    # Local storage paths
    pdf_path: Optional[Path] = None
    
    # Embeddings (for RAG)
    embedding: Optional[List[float]] = None
    chunk_embeddings: List[Dict[str, Any]] = Field(default_factory=list)
    
    # AI-generated content
    summary: Optional[str] = None
    eli5_summary: Optional[str] = None  # Explain Like I'm 5
    key_contributions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    future_work: List[str] = Field(default_factory=list)
    
    class Config:
        arbitrary_types_allowed = True
    
    @classmethod
    def generate_id(cls, title: str, authors: List[str]) -> str:
        """Generate a unique semantic hash for deduplication."""
        # Normalize inputs
        title_norm = title.lower().strip()
        authors_norm = "|".join(sorted([a.lower().strip() for a in authors[:3]]))
        content = f"{title_norm}::{authors_norm}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]
    
    @property
    def citation_string(self) -> str:
        """Generate a citation string for the paper."""
        author_str = ", ".join([a.name for a in self.authors[:3]])
        if len(self.authors) > 3:
            author_str += " et al."
        year = self.metadata.published_date.year if self.metadata.published_date else "n.d."
        return f"{author_str}. ({year}). {self.title}"
    
    @property
    def is_recent(self) -> bool:
        """Check if paper is from the last 7 days."""
        if not self.metadata.published_date:
            return False
        days_old = (datetime.utcnow() - self.metadata.published_date).days
        return days_old <= 7
    
    @property
    def relevance_score(self) -> float:
        """Calculate a relevance score based on various factors."""
        score = 0.0
        
        # Recency bonus (papers from last 7 days get +0.3)
        if self.is_recent:
            score += 0.3
        
        # Citation impact (log scale)
        if self.metadata.citation_count > 0:
            import math
            score += min(0.3, math.log10(self.metadata.citation_count + 1) * 0.1)
        
        # Has code bonus
        if self.metadata.has_code:
            score += 0.2
        
        # Influential citations bonus
        if self.metadata.influential_citation_count > 0:
            score += 0.2
            
        return min(1.0, score)


# =============================================================================
# Result and Batch Types
# =============================================================================

@dataclass
class HarvestResult:
    """Result of a harvesting operation."""
    papers: List[Paper] = field(default_factory=list)
    total_found: int = 0
    total_downloaded: int = 0
    failed_downloads: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    sources_queried: Set[SourceType] = field(default_factory=set)
    duration_seconds: float = 0.0
    query: str = ""
    
    @property
    def success_rate(self) -> float:
        """Calculate download success rate."""
        if self.total_found == 0:
            return 0.0
        return self.total_downloaded / self.total_found
    
    def __repr__(self) -> str:
        return (
            f"HarvestResult(found={self.total_found}, "
            f"downloaded={self.total_downloaded}, "
            f"success_rate={self.success_rate:.1%})"
        )


@dataclass
class DownloadTask:
    """A paper download task for async processing."""
    paper_id: str
    url: str
    output_path: Path
    source: SourceType
    retries: int = 0
    max_retries: int = 3
    priority: int = 0  # Higher = more important


@dataclass
class SearchQuery:
    """A structured search query for paper discovery."""
    text: str
    categories: List[CategoryFilter] = field(default_factory=list)
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    min_citations: int = 0
    has_code: Optional[bool] = None
    authors: List[str] = field(default_factory=list)
    conferences: List[ConferenceType] = field(default_factory=list)
    max_results: int = 100
    sort_by: str = "relevance"  # relevance, date, citations


@dataclass  
class RSSFeedConfig:
    """Configuration for an RSS feed source."""
    name: str
    url: str
    category: Optional[CategoryFilter] = None
    update_interval_hours: int = 24
    last_fetched: Optional[datetime] = None
    enabled: bool = True


# =============================================================================
# Exceptions
# =============================================================================

class HarvesterError(Exception):
    """Base exception for paper harvester."""
    pass


class RateLimitError(HarvesterError):
    """Raised when rate limit is exceeded."""
    def __init__(self, source: SourceType, retry_after: int = 60):
        self.source = source
        self.retry_after = retry_after
        super().__init__(f"Rate limit exceeded for {source.value}. Retry after {retry_after}s")


class DownloadError(HarvesterError):
    """Raised when paper download fails."""
    def __init__(self, url: str, reason: str):
        self.url = url
        self.reason = reason
        super().__init__(f"Download failed for {url}: {reason}")


class ExtractionError(HarvesterError):
    """Raised when content extraction fails."""
    pass


class SourceUnavailableError(HarvesterError):
    """Raised when a source API is unavailable."""
    def __init__(self, source: SourceType):
        self.source = source
        super().__init__(f"Source {source.value} is currently unavailable")
