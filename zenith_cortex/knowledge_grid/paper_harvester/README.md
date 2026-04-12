# 🌾 ZenithOS Paper Harvester

The **Paper Harvester** is ZenithOS's autonomous research paper acquisition engine. It scours multiple academic sources to keep the Knowledge Grid updated with the latest SOTA research.

## ✨ Features

- **Multi-Source Discovery**: arXiv, HuggingFace, Semantic Scholar, Papers With Code, OpenReview, RSS feeds
- **Smart Rate Limiting**: Exponential backoff, jitter, per-source limits
- **Async Batch Processing**: Concurrent downloads with configurable limits
- **PDF Text Extraction**: High-performance extraction using PyMuPDF
- **Citation Graph**: NetworkX-based influence analysis and path finding
- **Deduplication**: Semantic hashing across sources
- **Full-Text Search**: SQLite FTS5 for local paper search

## 🚀 Quick Start

### Installation

```bash
cd zenith_cortex/knowledge_grid/paper_harvester
pip install -r requirements.txt
```

### Basic Usage

```python
from paper_harvester import PaperHarvester

async def main():
    async with PaperHarvester() as harvester:
        # Harvest papers from multiple sources
        result = await harvester.harvest(
            query="agentic browsing LLM agents",
            sources=["arxiv", "huggingface", "semantic_scholar"],
            max_papers=100,
            download_pdfs=True
        )
        
        print(f"Found {result.total_found} papers")
        print(f"Downloaded {result.total_downloaded} PDFs")
        
        # Get daily papers from RSS
        daily_papers = await harvester.get_daily_papers()
        
        # Get and fully process a specific paper
        paper = await harvester.get_and_process(
            arxiv_id="2301.01234",
            download_pdf=True,
            extract_text=True,
            build_citations=True
        )
```

### Command Line Interface

```bash
# Search and harvest
python -m paper_harvester harvest "vision language models" --sources arxiv,huggingface

# Get daily papers
python -m paper_harvester daily --categories cs.AI,cs.CV

# Get specific paper with full processing
python -m paper_harvester get 2301.01234 --download --extract --citations

# Show statistics
python -m paper_harvester stats

# Get trending papers
python -m paper_harvester trending
```

## 📚 Sources

### Supported Sources

| Source | API Type | Features |
|--------|----------|----------|
| **arXiv** | REST API | Full search, category feeds, batch retrieval |
| **HuggingFace** | RSS + Scraping | Daily papers, model linking |
| **Semantic Scholar** | Graph API | Citations, influence metrics, author info |
| **Papers With Code** | REST API | Code linking, SOTA benchmarks |
| **OpenReview** | REST API | Conference papers (NeurIPS, ICLR, ICML) |
| **RSS Feeds** | RSS | Corporate blogs, arXiv categories |

### Pre-configured RSS Feeds

- arXiv categories: cs.AI, cs.LG, cs.CV, cs.CL, cs.RO, cs.CR, cs.SE, cs.MA
- HuggingFace Daily Papers
- NVIDIA AI Blog
- Meta AI Blog
- Google AI Blog
- Anthropic Blog

## 🏗️ Architecture

```
paper_harvester/
├── __init__.py          # Package exports
├── __main__.py          # CLI entry point
├── types.py             # Data models (Paper, Author, etc.)
├── config.py            # Configuration and rate limits
├── utils.py             # Retry logic, helpers
├── orchestrator.py      # Main harvesting coordinator
├── clients/             # API clients
│   ├── arxiv_client.py
│   ├── huggingface_client.py
│   ├── semantic_scholar_client.py
│   ├── papers_with_code_client.py
│   ├── openreview_client.py
│   └── rss_client.py
├── extractors/          # Content extraction
│   ├── pdf_extractor.py
│   └── metadata_extractor.py
└── storage/             # Persistence
    ├── paper_store.py
    └── citation_graph.py
```

## ⚙️ Configuration

### Environment Variables

```bash
# API Keys (optional but recommended)
export SEMANTIC_SCHOLAR_API_KEY="your-key"
export HUGGINGFACE_API_KEY="your-key"
```

### Custom Configuration

```python
from paper_harvester import HarvesterConfig, CategoryFilter

config = HarvesterConfig()

# Set focus areas
config.focus_categories = [
    CategoryFilter.CS_AI,
    CategoryFilter.CS_LG,
    CategoryFilter.CS_RO,
]

# Set focus keywords
config.focus_keywords = [
    "agentic",
    "autonomous",
    "robotics",
    "VLM",
]

# Adjust rate limits
config.sources[SourceType.ARXIV].rate_limit.min_delay_seconds = 3.0
config.max_concurrent_downloads = 10

harvester = PaperHarvester(config=config)
```

## 📊 Data Models

### Paper

```python
@dataclass
class Paper:
    id: str                           # Semantic hash
    title: str
    abstract: str
    authors: List[Author]
    metadata: PaperMetadata
    full_text: Optional[str]          # Extracted from PDF
    sections: Dict[str, str]          # Introduction, Methods, etc.
    references: List[str]             # Papers this cites
    cited_by: List[str]               # Papers that cite this
    status: PaperStatus
    embedding: Optional[List[float]]  # For RAG
    summary: Optional[str]            # AI-generated
```

### PaperMetadata

```python
@dataclass
class PaperMetadata:
    arxiv_id: Optional[str]
    doi: Optional[str]
    semantic_scholar_id: Optional[str]
    published_date: Optional[datetime]
    citation_count: int
    influential_citation_count: int
    has_code: bool
    code_urls: List[str]
    categories: List[str]
    pdf_url: Optional[str]
```

## 🔧 Rate Limiting

The harvester implements polite rate limiting:

- **arXiv**: 3 seconds between requests (official recommendation)
- **Semantic Scholar**: 100 req/5min with API key, 1 req/sec without
- **HuggingFace**: 1 req/sec (polite default)
- **Papers With Code**: 2 req/sec
- **OpenReview**: 1 req/sec

Features:
- Exponential backoff on failures
- Jitter to prevent thundering herd
- Daily budget tracking
- Respect for Retry-After headers

## 📈 Citation Graph

Build and analyze citation networks:

```python
# Get most influential papers
influential = harvester.citation_graph.get_most_influential(top_k=10)

# Find citation path between papers
path = harvester.citation_graph.find_path(paper1_id, paper2_id)

# Get co-cited papers
cocited = harvester.citation_graph.get_cocited_papers(paper_id)

# Detect paper clusters
clusters = harvester.citation_graph.get_clusters()

# Export for visualization
graph_json = harvester.citation_graph.export_to_json()
```

## 🔍 PDF Extraction

High-performance text extraction:

```python
from paper_harvester.extractors import PDFExtractor

extractor = PDFExtractor()

# Full extraction with section detection
result = extractor.extract("/path/to/paper.pdf")
print(result.sections["introduction"])
print(result.sections["methodology"])

# Extract chunks for RAG
chunks = extractor.extract_chunks("/path/to/paper.pdf", chunk_size=512)
for chunk in chunks:
    print(f"Page {chunk.page_num}: {chunk.text[:100]}...")
```

## 💾 Storage

SQLite-based storage with full-text search:

```python
# Search local papers
papers = harvester.search_local("attention mechanism")

# Get recent papers
recent = harvester.get_recent_local(days=7)

# Export all papers
harvester.store.export_to_json("papers_export.json")

# Get statistics
stats = harvester.store.get_stats()
print(f"Total papers: {stats['total_papers']}")
print(f"With text: {stats['with_full_text']}")
```

## 🔮 Future Enhancements

- [ ] Vector DB integration (ChromaDB/LanceDB)
- [ ] Embedding generation for semantic search
- [ ] AI summarization pipeline
- [ ] Scheduled harvesting daemon
- [ ] Alert system for new papers
- [ ] Integration with Obsidian/Notion

## 📝 License

Part of ZenithOS - The Sentient Operating System

---

*Built for the Knowledge Grid, feeding intelligence to ZenithOS.*
