"""
⚙️ Paper Harvester Configuration
=================================

Configuration management for the Paper Harvester with rate limiting,
source-specific settings, and storage configuration.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import timedelta

from .types import SourceType, CategoryFilter, RSSFeedConfig


# =============================================================================
# Rate Limiting Configuration
# =============================================================================

@dataclass
class RateLimitConfig:
    """
    Rate limiting configuration for polite API usage.
    
    Each source has different rate limits:
    - arXiv: 3 seconds between requests (their recommendation)
    - Semantic Scholar: 100 requests/5 minutes (API key), 1 req/sec (no key)
    - HuggingFace: No official limit, but be polite (1 req/sec)
    - Papers With Code: No official limit (2 req/sec)
    - OpenReview: ~1 req/sec recommended
    """
    # Minimum delay between requests to the same source (seconds)
    min_delay_seconds: float = 1.0
    
    # Maximum concurrent requests per source
    max_concurrent: int = 3
    
    # Exponential backoff settings for retries
    backoff_base: float = 2.0
    backoff_max_seconds: float = 120.0
    
    # Maximum retries before giving up
    max_retries: int = 5
    
    # Jitter range for randomizing delays (0.0 to 1.0)
    jitter_factor: float = 0.3
    
    # Daily request budget (0 = unlimited)
    daily_budget: int = 0
    
    # Respect Retry-After headers
    respect_retry_after: bool = True
    

@dataclass
class SourceConfig:
    """Configuration for a specific paper source."""
    source: SourceType
    enabled: bool = True
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    rate_limit: RateLimitConfig = field(default_factory=RateLimitConfig)
    
    # Source-specific settings
    timeout_seconds: int = 30
    max_results_per_query: int = 100
    batch_size: int = 50
    
    # Headers to include in requests
    custom_headers: Dict[str, str] = field(default_factory=dict)
    
    def __post_init__(self):
        """Load API keys from environment if not provided."""
        if self.api_key is None:
            env_key = f"{self.source.value.upper()}_API_KEY"
            self.api_key = os.getenv(env_key)


# =============================================================================
# Source-Specific Default Configurations
# =============================================================================

def get_arxiv_config() -> SourceConfig:
    """Get default arXiv configuration."""
    return SourceConfig(
        source=SourceType.ARXIV,
        enabled=True,
        base_url="http://export.arxiv.org/api/query",
        rate_limit=RateLimitConfig(
            min_delay_seconds=3.0,  # arXiv recommends 3s between requests
            max_concurrent=1,       # Single request at a time
            max_retries=3,
        ),
        timeout_seconds=60,
        max_results_per_query=2000,  # arXiv hard limit is 30k
        batch_size=100,
    )


def get_huggingface_config() -> SourceConfig:
    """Get default HuggingFace configuration."""
    return SourceConfig(
        source=SourceType.HUGGINGFACE,
        enabled=True,
        base_url="https://huggingface.co",
        rate_limit=RateLimitConfig(
            min_delay_seconds=1.0,
            max_concurrent=3,
            max_retries=3,
        ),
        timeout_seconds=30,
        max_results_per_query=100,
        batch_size=50,
    )


def get_semantic_scholar_config() -> SourceConfig:
    """Get default Semantic Scholar configuration."""
    return SourceConfig(
        source=SourceType.SEMANTIC_SCHOLAR,
        enabled=True,
        base_url="https://api.semanticscholar.org/graph/v1",
        rate_limit=RateLimitConfig(
            min_delay_seconds=1.0,     # 100 req/5min with API key
            max_concurrent=5,
            max_retries=3,
            daily_budget=5000,         # Be polite
        ),
        timeout_seconds=30,
        max_results_per_query=1000,
        batch_size=100,
    )


def get_papers_with_code_config() -> SourceConfig:
    """Get default Papers With Code configuration."""
    return SourceConfig(
        source=SourceType.PAPERS_WITH_CODE,
        enabled=True,
        base_url="https://paperswithcode.com/api/v1",
        rate_limit=RateLimitConfig(
            min_delay_seconds=0.5,
            max_concurrent=3,
            max_retries=3,
        ),
        timeout_seconds=30,
        max_results_per_query=500,
        batch_size=50,
    )


def get_openreview_config() -> SourceConfig:
    """Get default OpenReview configuration."""
    return SourceConfig(
        source=SourceType.OPENREVIEW,
        enabled=True,
        base_url="https://api2.openreview.net",
        rate_limit=RateLimitConfig(
            min_delay_seconds=1.0,
            max_concurrent=2,
            max_retries=3,
        ),
        timeout_seconds=60,
        max_results_per_query=1000,
        batch_size=200,
    )


# =============================================================================
# RSS Feed Configurations (from READTHIS.txt)
# =============================================================================

DEFAULT_RSS_FEEDS: List[RSSFeedConfig] = [
    # ArXiv by category
    RSSFeedConfig(
        name="arXiv - Computer Vision",
        url="https://arxiv.org/rss/cs.CV",
        category=CategoryFilter.CS_CV,
    ),
    RSSFeedConfig(
        name="arXiv - Machine Learning",
        url="https://arxiv.org/rss/cs.LG",
        category=CategoryFilter.CS_LG,
    ),
    RSSFeedConfig(
        name="arXiv - Artificial Intelligence",
        url="https://arxiv.org/rss/cs.AI",
        category=CategoryFilter.CS_AI,
    ),
    RSSFeedConfig(
        name="arXiv - Computation and Language (NLP)",
        url="https://arxiv.org/rss/cs.CL",
        category=CategoryFilter.CS_CL,
    ),
    RSSFeedConfig(
        name="arXiv - Robotics",
        url="https://arxiv.org/rss/cs.RO",
        category=CategoryFilter.CS_RO,
    ),
    RSSFeedConfig(
        name="arXiv - Cryptography and Security",
        url="https://arxiv.org/rss/cs.CR",
        category=CategoryFilter.CS_CR,
    ),
    RSSFeedConfig(
        name="arXiv - Software Engineering",
        url="https://arxiv.org/rss/cs.SE",
        category=CategoryFilter.CS_SE,
    ),
    RSSFeedConfig(
        name="arXiv - Multiagent Systems",
        url="https://arxiv.org/rss/cs.MA",
        category=CategoryFilter.CS_MA,
    ),
    
    # HuggingFace Daily Papers
    RSSFeedConfig(
        name="HuggingFace Daily Papers",
        url="https://huggingface.co/papers/rss",
        category=None,  # All categories
        update_interval_hours=12,
    ),
    
    # Corporate Research Blogs
    RSSFeedConfig(
        name="NVIDIA AI Blog",
        url="https://developer.nvidia.com/blog/tag/ai/rss",
        category=None,
    ),
    RSSFeedConfig(
        name="Meta AI Blog",
        url="https://ai.meta.com/blog/rss/",
        category=None,
    ),
    RSSFeedConfig(
        name="Google AI Blog",
        url="https://blog.google/technology/ai/rss/",
        category=None,
    ),
    RSSFeedConfig(
        name="Anthropic Blog",
        url="https://www.anthropic.com/news/rss",
        category=None,
    ),
]


# =============================================================================
# Storage Configuration
# =============================================================================

@dataclass
class StorageConfig:
    """Configuration for paper storage and indexing."""
    
    # Base directory for all harvested papers
    base_dir: Path = field(default_factory=lambda: Path.home() / ".zenith" / "papers")
    
    # Subdirectory structure
    pdf_dir: Path = field(init=False)
    metadata_dir: Path = field(init=False)
    index_dir: Path = field(init=False)
    cache_dir: Path = field(init=False)
    
    # Maximum storage (bytes, 0 = unlimited)
    max_storage_bytes: int = 50 * 1024 * 1024 * 1024  # 50GB default
    
    # Cleanup old papers after N days (0 = never)
    retention_days: int = 365
    
    # Vector DB settings
    vector_db_type: str = "chromadb"  # chromadb, lancedb, or faiss
    embedding_model: str = "nomic-ai/nomic-embed-text-v1.5"
    embedding_dim: int = 768
    
    def __post_init__(self):
        """Initialize subdirectory paths."""
        self.pdf_dir = self.base_dir / "pdfs"
        self.metadata_dir = self.base_dir / "metadata"
        self.index_dir = self.base_dir / "index"
        self.cache_dir = self.base_dir / "cache"
        
    def ensure_directories(self):
        """Create all required directories."""
        for dir_path in [self.base_dir, self.pdf_dir, self.metadata_dir, 
                         self.index_dir, self.cache_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)


# =============================================================================
# Main Harvester Configuration
# =============================================================================

@dataclass
class HarvesterConfig:
    """
    Complete configuration for the Paper Harvester.
    
    This is the main configuration object passed to the PaperHarvester.
    """
    
    # Source configurations
    sources: Dict[SourceType, SourceConfig] = field(default_factory=dict)
    
    # RSS feeds to monitor
    rss_feeds: List[RSSFeedConfig] = field(default_factory=list)
    
    # Storage configuration
    storage: StorageConfig = field(default_factory=StorageConfig)
    
    # Global settings
    user_agent: str = "ZenithOS-PaperHarvester/1.0 (Research Bot; +https://zenith.os)"
    
    # Logging
    log_level: str = "INFO"
    log_file: Optional[Path] = None
    
    # Categories of interest (focus areas from READTHIS.txt)
    focus_categories: List[CategoryFilter] = field(default_factory=lambda: [
        CategoryFilter.CS_AI,
        CategoryFilter.CS_LG,
        CategoryFilter.CS_CV,
        CategoryFilter.CS_RO,
        CategoryFilter.CS_CR,
        CategoryFilter.LLM_AGENTS,
        CategoryFilter.ROBOTICS,
        CategoryFilter.DRONES,
        CategoryFilter.SPATIAL_COMPUTING,
    ])
    
    # Keywords to always track
    focus_keywords: List[str] = field(default_factory=lambda: [
        "agentic",
        "agent",
        "autonomous",
        "robotics",
        "drone",
        "spatial computing",
        "XR", "AR", "VR",
        "browser automation",
        "web agent",
        "LLM agent",
        "multimodal",
        "vision language model",
        "VLM",
        "RAG",
        "retrieval augmented",
        "3D reconstruction",
        "gaussian splatting",
        "cybersecurity",
        "pentesting",
        "trading",
        "time series",
        "quantitative",
    ])
    
    # Scheduling
    daily_harvest_hour: int = 7  # 7 AM
    weekly_full_harvest_day: int = 0  # Monday (0) in weekday()
    
    # Performance tuning
    max_concurrent_downloads: int = 5
    download_chunk_size: int = 8192  # 8KB chunks
    
    # PDF extraction settings
    use_ocr_fallback: bool = True
    max_pdf_pages: int = 100
    
    # Citation graph settings  
    build_citation_graph: bool = True
    max_citation_depth: int = 2  # How many levels of citations to follow
    
    def __post_init__(self):
        """Initialize default source configurations."""
        if not self.sources:
            self.sources = {
                SourceType.ARXIV: get_arxiv_config(),
                SourceType.HUGGINGFACE: get_huggingface_config(),
                SourceType.SEMANTIC_SCHOLAR: get_semantic_scholar_config(),
                SourceType.PAPERS_WITH_CODE: get_papers_with_code_config(),
                SourceType.OPENREVIEW: get_openreview_config(),
            }
        
        if not self.rss_feeds:
            self.rss_feeds = DEFAULT_RSS_FEEDS.copy()
            
    def get_source_config(self, source: SourceType) -> SourceConfig:
        """Get configuration for a specific source."""
        if source not in self.sources:
            raise ValueError(f"No configuration for source: {source}")
        return self.sources[source]
    
    def enable_source(self, source: SourceType, enabled: bool = True):
        """Enable or disable a source."""
        if source in self.sources:
            self.sources[source].enabled = enabled
            
    def set_api_key(self, source: SourceType, api_key: str):
        """Set API key for a source."""
        if source in self.sources:
            self.sources[source].api_key = api_key


# =============================================================================
# Factory Function
# =============================================================================

def get_default_config() -> HarvesterConfig:
    """
    Get a production-ready default configuration.
    
    This configuration is optimized for:
    - Polite API usage with proper rate limiting
    - Focus areas matching ZenithOS interests (from READTHIS.txt)
    - Reasonable storage limits
    - All major sources enabled
    """
    config = HarvesterConfig()
    config.storage.ensure_directories()
    return config


def get_minimal_config() -> HarvesterConfig:
    """Get a minimal configuration for testing."""
    config = HarvesterConfig()
    
    # Only enable arXiv for testing
    for source in config.sources:
        config.sources[source].enabled = (source == SourceType.ARXIV)
    
    # Minimal RSS feeds
    config.rss_feeds = [
        RSSFeedConfig(
            name="arXiv - AI",
            url="https://arxiv.org/rss/cs.AI",
            category=CategoryFilter.CS_AI,
        )
    ]
    
    return config


def get_aggressive_config() -> HarvesterConfig:
    """
    Get an aggressive configuration for comprehensive harvesting.
    
    WARNING: This configuration uses higher rate limits.
    Only use with proper API keys and permission.
    """
    config = HarvesterConfig()
    
    # Increase concurrency
    config.max_concurrent_downloads = 10
    
    # Reduce delays (use with API keys only)
    for source_config in config.sources.values():
        source_config.rate_limit.min_delay_seconds = 0.5
        source_config.rate_limit.max_concurrent = 5
    
    return config
