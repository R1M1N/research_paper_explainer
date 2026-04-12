from __future__ import annotations
import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional, List, Dict, Any, Set
from pydantic import BaseModel, Field

class SourceType(str, Enum):
    ARXIV = "arxiv"
    HUGGINGFACE = "huggingface"
    SEMANTIC_SCHOLAR = "semantic_scholar"
    PAPERS_WITH_CODE = "papers_with_code"
    OPENREVIEW = "openreview"
    RSS_FEED = "rss_feed"
    GOOGLE_SCHOLAR = "google_scholar"

class PaperStatus(str, Enum):
    DISCOVERED = "discovered"
    METADATA_FETCHED = "metadata_fetched"
    PDF_DOWNLOADED = "pdf_downloaded"
    TEXT_EXTRACTED = "text_extracted"
    FAILED = "failed"

class CategoryFilter(str, Enum):
    CS_AI = "cs.AI"
    CS_CL = "cs.CL"
    CS_CV = "cs.CV"
    CS_LG = "cs.LG"
    CS_RO = "cs.RO"
    CS_CR = "cs.CR"
    CS_SE = "cs.SE"
    CS_MA = "cs.MA"
    LLM_AGENTS = "llm_agents"

class Author(BaseModel):
    name: str
    affiliation: Optional[str] = None

class PaperMetadata(BaseModel):
    arxiv_id: Optional[str] = None
    doi: Optional[str] = None
    semantic_scholar_id: Optional[str] = None
    published_date: Optional[datetime] = None
    categories: List[str] = Field(default_factory=list)
    pdf_url: Optional[str] = None
    source_url: Optional[str] = None
    source: SourceType = SourceType.ARXIV
    
    # PWC / Code Integration
    pwc_id: Optional[str] = None
    has_code: bool = False
    code_urls: List[str] = Field(default_factory=list)

class Paper(BaseModel):
    id: str
    title: str
    abstract: str
    authors: List[Author] = Field(default_factory=list)
    metadata: PaperMetadata = Field(default_factory=PaperMetadata)
    status: PaperStatus = PaperStatus.DISCOVERED
    harvested_at: datetime = Field(default_factory=datetime.utcnow)

class SearchQuery(BaseModel):
    text: str
    categories: List[CategoryFilter] = Field(default_factory=list)
    max_results: int = 10
    sort_by: str = "relevance"

class RSSFeedConfig(BaseModel):
    name: str
    url: str
    category: Optional[CategoryFilter] = None
    enabled: bool = True
    update_interval_hours: int = 24
