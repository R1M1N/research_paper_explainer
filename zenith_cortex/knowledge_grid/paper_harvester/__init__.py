"""
🌾 ZenithOS Paper Harvester - Knowledge Grid Component
======================================================

The Paper Harvester is the autonomous research paper acquisition engine for ZenithOS.
It scours multiple academic sources (arXiv, HuggingFace, Semantic Scholar, Papers With Code,
OpenReview, RSS feeds) to keep the Knowledge Grid updated with the latest SOTA research.

Architecture:
├── clients/           # API clients for each source (arXiv, HF, SemanticScholar, etc.)
│   ├── arxiv_client.py
│   ├── huggingface_client.py  
│   ├── semantic_scholar_client.py
│   ├── papers_with_code_client.py
│   ├── openreview_client.py
│   └── rss_client.py
├── extractors/        # PDF and content extraction
│   ├── pdf_extractor.py
│   └── metadata_extractor.py
├── storage/           # Paper storage and indexing
│   ├── paper_store.py
│   └── citation_graph.py
├── orchestrator.py    # Main harvesting pipeline orchestrator
├── types.py           # Type definitions and data models
├── config.py          # Configuration and rate limiting
└── utils.py           # Retry logic, delays, helpers

Features:
- ✅ Multi-source paper discovery (arXiv, HuggingFace, SemanticScholar, PwC, OpenReview)
- ✅ Smart retry with exponential backoff
- ✅ Rate limiting and polite scraping
- ✅ Async batch downloading with concurrency control
- ✅ PDF text extraction (PyMuPDF for speed)
- ✅ Citation graph construction (NetworkX)
- ✅ Deduplication via semantic hashing
- ✅ RSS feed aggregation for daily updates
- ✅ Metadata enrichment and normalization

Usage:
    from paper_harvester import PaperHarvester
    
    harvester = PaperHarvester()
    
    # Harvest from multiple sources
    papers = await harvester.harvest(
        query="agentic browsing LLM agents",
        sources=["arxiv", "huggingface", "semantic_scholar"],
        max_papers=100,
        download_pdfs=True
    )
    
    # Get daily papers from RSS feeds
    daily_papers = await harvester.get_daily_papers()

Version: 1.0.0
Author: ZenithOS Knowledge Grid Team
Date: 2026-02-06
"""

__version__ = "1.0.0"
__author__ = "ZenithOS"

# Core exports
from .types import (
    Paper,
    PaperMetadata,
    Author,
    Citation,
    HarvestResult,
    SourceType,
    PaperStatus,
    CategoryFilter,
)

from .config import (
    HarvesterConfig,
    RateLimitConfig,
    SourceConfig,
    get_default_config,
)

from .orchestrator import PaperHarvester

__all__ = [
    # Main harvester
    "PaperHarvester",
    # Types
    "Paper",
    "PaperMetadata", 
    "Author",
    "Citation",
    "HarvestResult",
    "SourceType",
    "PaperStatus",
    "CategoryFilter",
    # Config
    "HarvesterConfig",
    "RateLimitConfig",
    "SourceConfig",
    "get_default_config",
]
