"""
Research Paper Explainer - Tools Module

Provides modular tools for agents:
- Retrieval tools: Vector search, keyword search
- Paper fetcher: arXiv, URL downloads
- Semantic Scholar: Related paper discovery
- CORE API: 300M+ open access papers
- PubMed: Biomedical research articles
- Google Scholar: Academic paper discovery
- arXiv API: Direct arXiv access
- Papers With Code: Papers + implementations
- GitHub: Code repositories
- Hugging Face: Models, datasets, papers
- Unified Search: Aggregates all sources
"""

from .retrieval import RetrievalTool
from .paper_fetcher import PaperFetcher
from .semantic_scholar import SemanticScholarTool, PaperInfo
from .core_api import CoreAPITool, CorePaper
from .pubmed import PubMedTool, PubMedPaper
from .google_scholar import GoogleScholarTool, ScholarPaper
from .arxiv_api import ArxivAPITool, ArxivPaper
from .papers_with_code import PapersWithCodeTool, PWCPaper
from .github_api import GitHubAPITool, GitHubRepo
from .huggingface_api import HuggingFaceAPITool, HFModel, HFDataset, HFPaper
from .unified_search import UnifiedSearchAggregator, UnifiedSearchResult

# LLM-powered extraction tools (lazy imports to avoid torch overhead)
# Usage: from backend.tools.readerlm_tool import ReaderLMTool, get_reader_tool
# Usage: from backend.tools.schematron_tool import SchematronTool, get_schematron_tool
# Usage: from backend.tools.html_cleaner import clean_html, regex_clean, lxml_clean

__all__ = [
    # Core tools
    "RetrievalTool",
    "PaperFetcher",
    # Academic search
    "SemanticScholarTool",
    "PaperInfo",
    "CoreAPITool",
    "CorePaper",
    "PubMedTool",
    "PubMedPaper",
    "GoogleScholarTool",
    "ScholarPaper",
    "ArxivAPITool",
    "ArxivPaper",
    # Code & implementations
    "PapersWithCodeTool",
    "PWCPaper",
    "GitHubAPITool",
    "GitHubRepo",
    # Models & datasets
    "HuggingFaceAPITool",
    "HFModel",
    "HFDataset",
    "HFPaper",
    # Unified search
    "UnifiedSearchAggregator",
    "UnifiedSearchResult",
    # LLM extraction (import from submodule directly)
    # "ReaderLMTool",      → from backend.tools.readerlm_tool import ReaderLMTool
    # "SchematronTool",    → from backend.tools.schematron_tool import SchematronTool
    # "clean_html",        → from backend.tools.html_cleaner import clean_html
]

