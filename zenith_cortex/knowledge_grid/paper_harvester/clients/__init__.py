"""
Paper Harvester API Clients
===========================

Clients for various paper sources.
"""

from .arxiv_client import ArxivClient
from .huggingface_client import HuggingFaceClient
from .semantic_scholar_client import SemanticScholarClient
from .papers_with_code_client import PapersWithCodeClient
from .openreview_client import OpenReviewClient
from .rss_client import RSSClient
from .base_client import BaseClient

__all__ = [
    "BaseClient",
    "ArxivClient",
    "HuggingFaceClient",
    "SemanticScholarClient",
    "PapersWithCodeClient",
    "OpenReviewClient",
    "RSSClient",
]
