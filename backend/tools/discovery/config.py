from pydantic import BaseModel, Field
from typing import Dict, Any, List
from .types import SourceType, CategoryFilter, RSSFeedConfig

class RateLimitConfig(BaseModel):
    min_delay_seconds: float = 3.0
    max_concurrent: int = 1
    backoff_base: float = 2.0
    backoff_max_seconds: float = 60.0
    jitter_factor: float = 0.1
    daily_budget: int = 0

class SourceConfig(BaseModel):
    enabled: bool = True
    base_url: str = ""
    timeout_seconds: int = 30
    rate_limit: RateLimitConfig = Field(default_factory=RateLimitConfig)
    custom_headers: Dict[str, str] = Field(default_factory=dict)
    max_results_per_query: int = 50

def get_arxiv_config() -> SourceConfig:
    return SourceConfig(
        base_url="http://export.arxiv.org/api/query",
        rate_limit=RateLimitConfig(min_delay_seconds=3.0)
    )

def get_semantic_scholar_config() -> SourceConfig:
    return SourceConfig(
        base_url="https://api.semanticscholar.org/graph/v1",
        rate_limit=RateLimitConfig(min_delay_seconds=1.0)
    )

def get_papers_with_code_config() -> SourceConfig:
    return SourceConfig(
        base_url="https://paperswithcode.com/api/v1",
        rate_limit=RateLimitConfig(min_delay_seconds=1.0)
    )

DEFAULT_RSS_FEEDS = [
    RSSFeedConfig(name="arXiv - Computer Vision", url="https://arxiv.org/rss/cs.CV", category=CategoryFilter.CS_CV),
    RSSFeedConfig(name="arXiv - Machine Learning", url="https://arxiv.org/rss/cs.LG", category=CategoryFilter.CS_LG),
    RSSFeedConfig(name="arXiv - Artificial Intelligence", url="https://arxiv.org/rss/cs.AI", category=CategoryFilter.CS_AI),
    RSSFeedConfig(name="HuggingFace Daily Papers", url="https://huggingface.co/papers/rss", update_interval_hours=12),
]
