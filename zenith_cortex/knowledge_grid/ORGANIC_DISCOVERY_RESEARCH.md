# 🔍 ORGANIC DISCOVERY - Deep Research Document
## ZenithOS Knowledge Grid - The Semantic Scouter

**Version:** 1.0
**Date:** 2026-02-06
**Status:** Research Complete, Ready for Implementation

---

## 📋 Executive Summary

**Organic Discovery** is the final component of the Knowledge Grid that transforms our crawler from a "script executor" into an **Autonomous Web Agent**. While our existing components (Stealth Engine, VisualNavigator, AuthRecovery) know *how* to navigate, Organic Discovery knows *where* to go and *what* to find.

### Core Mission
Given a **natural language intent** (e.g., "Find the latest research on carbon capture technology"), autonomously:
1. Parse the intent into structured navigation goals
2. Discover and prioritize relevant URLs
3. Navigate websites intelligently using semantic understanding
4. Extract relevant content with confidence scoring
5. Build a knowledge graph of discovered entities

---

## 🎯 State of the Art (2024-2025)

### 1. LLM-Powered Web Agents

| Framework | Architecture | Success Rate | Key Innovation |
|-----------|--------------|--------------|----------------|
| **AutoWebGLM** | ChatGLM3-6B + RL | 65% (AutoWebBench) | HTML simplification, curriculum training |
| **WebRL** | Self-evolving curriculum | 43% (WebArena) | 9x improvement from base model |
| **Agent-E** | Planner + Navigator LLMs | 73% (WebVoyager) | DOM distillation, change detection |
| **OSCAR** | Vision + DOM semantics | Superior visuals | Set-of-Mark prompting |
| **GPT-4 Agent** | Vanilla GPT-4 | 14% (WebArena) | Baseline comparison |

**Key Insight:** Two-tier architectures (Planner + Navigator) outperform single-model approaches.

### 2. Focused Crawling Techniques

| Approach | Description | Best For |
|----------|-------------|----------|
| **Content-Based** | TF-IDF/embedding similarity to topic | Known topic, keyword-rich |
| **Link-Based** | Anchor text + outlink analysis | Discovering related pages |
| **Semantic Focused (SFWC)** | Ontology-driven relevance | Domain-specific crawls |
| **Reinforcement Learning** | MDP optimization of frontier | Long-term discovery |
| **Hybrid** | Combine content + link + structure | Best overall performance |

### 3. URL Frontier & Prioritization

**Dual-Queue Architecture (Stanford IR Book):**
```
┌────────────────────────────────────────────────────────────┐
│                    URL FRONTIER                             │
├─────────────────────────────────────────────────────────────┤
│  FRONT QUEUES (Prioritization)                              │
│  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐                       │
│  │ P=1  │ │ P=2  │ │ P=3  │ │ P=N  │  ← Topic Relevance    │
│  └──┬───┘ └──┬───┘ └──┬───┘ └──┬───┘                       │
│     └────────┴────────┴────────┘                            │
│                   ↓                                          │
│  BACK QUEUES (Politeness)                                   │
│  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐                       │
│  │host1 │ │host2 │ │host3 │ │hostN │  ← Per-domain queues  │
│  └──┬───┘ └──┬───┘ └──┬───┘ └──┬───┘                       │
│     │        │        │        │                             │
│  ┌──┴────────┴────────┴────────┴──┐                         │
│  │     MIN-HEAP (by fetch time)    │ ← Politeness enforcer  │
│  └────────────────────────────────┘                         │
└─────────────────────────────────────────────────────────────┘
```

### 4. Relevance Scoring

**Hybrid Approach (Best Practice):**
1. **Lexical:** TF-IDF / BM25 for keyword matching
2. **Semantic:** Sentence embeddings (SBERT, E5) for meaning
3. **Structural:** Link depth, anchor text quality
4. **Visual:** VLM-based "This looks like a documentation page"

**Scoring Formula:**
```
relevance = α * lexical_score + β * semantic_score + γ * structural_score + δ * visual_score
```
where α + β + γ + δ = 1 (tunable weights)

---

## 🏗️ Proposed Architecture

### High-Level Design

```
┌──────────────────────────────────────────────────────────────────────────┐
│                        ORGANIC DISCOVERY                                  │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐        │
│  │  INTENT PARSER  │   │ FRONTIER MANAGER │   │ RELEVANCE SCORER│        │
│  │                 │   │                   │   │                 │        │
│  │ NL → Goals      │   │ Priority Queues   │   │ Hybrid Scoring  │        │
│  │ Entity Extract  │   │ Politeness Rules  │   │ Content + Link  │        │
│  │ Query Expansion │   │ Domain Scheduling │   │ + Visual Hints  │        │
│  └────────┬────────┘   └────────┬──────────┘   └────────┬────────┘        │
│           │                     │                        │                 │
│           └─────────────────────┼────────────────────────┘                 │
│                                 │                                          │
│                                 ▼                                          │
│                    ┌─────────────────────────┐                            │
│                    │     DISCOVERY ENGINE     │                            │
│                    │                          │                            │
│                    │ • URL exploration loop   │                            │
│                    │ • Content extraction     │                            │
│                    │ • Link harvesting        │                            │
│                    │ • Progress tracking      │                            │
│                    └────────────┬─────────────┘                            │
│                                 │                                          │
│           ┌─────────────────────┼─────────────────────┐                   │
│           ▼                     ▼                     ▼                   │
│  ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐        │
│  │ CONTENT RANKER  │   │ KNOWLEDGE GRAPH │   │  SEARCH ENGINE  │        │
│  │                 │   │                  │   │   INTERFACE     │        │
│  │ Final scoring   │   │ Entity→Relation  │   │                 │        │
│  │ Deduplication   │   │ Topic clusters   │   │ Google, Bing,   │        │
│  │ Summarization   │   │ Semantic links   │   │ DuckDuckGo      │        │
│  └─────────────────┘   └──────────────────┘   └─────────────────┘        │
│                                                                           │
└──────────────────────────────────────────────────────────────────────────┘
```

### Component Details

#### 1. Intent Parser

**Purpose:** Transform natural language into structured navigation goals.

**Input:** "Find recent research papers on quantum computing error correction"

**Output:**
```python
DiscoveryIntent(
    query="quantum computing error correction",
    entities=["quantum computing", "error correction", "qubits", "decoherence"],
    intent_type=IntentType.RESEARCH,
    time_constraint=TimeConstraint.RECENT,  # "recent"
    source_types=[SourceType.ACADEMIC, SourceType.PREPRINT],
    depth=DiscoveryDepth.COMPREHENSIVE,
    seed_urls=[
        "https://arxiv.org",
        "https://scholar.google.com",
        "https://www.nature.com",
    ]
)
```

**Implementation Strategy:**
- LLM-based parsing with structured output (JSON mode)
- Named Entity Recognition for domain-specific terms
- Query expansion using synonyms and related terms
- Seed URL generation based on intent type

#### 2. Frontier Manager

**Purpose:** Manage the crawl queue with intelligent prioritization.

**Components:**
- **PriorityFrontier:** Heap-based queue ordered by relevance score
- **PolitenesEnforcer:** Per-domain rate limiting
- **DuplicateFilter:** Bloom filter for URL deduplication
- **DepthTracker:** Track discovery depth from seeds

**Configuration:**
```python
FrontierConfig(
    max_urls=10000,
    priority_levels=5,
    min_crawl_delay_ms=1000,
    max_concurrent_per_domain=2,
    robots_txt_respect=True,
    max_depth=5,
)
```

#### 3. Relevance Scorer

**Purpose:** Score pages and URLs for topic relevance.

**Scoring Components:**

| Component | Weight | Description |
|-----------|--------|-------------|
| **Lexical Score** | 0.25 | TF-IDF overlap with query terms |
| **Semantic Score** | 0.40 | Cosine similarity of embeddings |
| **Structural Score** | 0.20 | Link depth, anchor text match |
| **Visual Score** | 0.15 | VLM-based page classification |

**URL Prediction (Pre-fetch):**
- Anchor text analysis
- URL path pattern matching (e.g., `/research/`, `/papers/`)
- Domain authority (known academic vs unknown)

**Content Scoring (Post-fetch):**
- Full text embedding similarity
- Keyword density and placement (title, headers)
- Freshness indicators (publish date)
- Citation/reference quality

#### 4. Discovery Engine

**Purpose:** Orchestrate the exploration loop.

**Algorithm:**
```
WHILE frontier not empty AND within budget:
    1. url = frontier.pop_highest_priority()
    2. IF url already visited: continue
    
    3. content = crawl(url) using StealthEngine + VisualNavigator
    4. IF requires auth: 
         AuthRecovery.authenticate()
         content = crawl(url) again
    
    5. score = relevance_scorer.score(content, intent)
    6. IF score > threshold:
         extracted = extract_content(content)
         knowledge_graph.add(extracted)
         results.add(url, score, extracted)
    
    7. links = extract_links(content)
    8. FOR link in links:
         predicted_score = predict_relevance(link, content)
         IF predicted_score > minimum:
             frontier.add(link, priority=predicted_score)
    
    9. emit progress_update
```

**Stopping Conditions:**
- Budget exhausted (time, pages, cost)
- Sufficient relevant content found
- Frontier empty
- User cancellation

#### 5. Content Ranker

**Purpose:** Final ranking and deduplication of discovered content.

**Steps:**
1. **Deduplication:** Near-duplicate detection via MinHash/SimHash
2. **Clustering:** Group similar content (same topic variations)
3. **Re-ranking:** Apply final relevance model with all features
4. **Summarization:** Generate snippet/summary for each result
5. **Diversity:** Ensure result diversity (different sources/perspectives)

#### 6. Knowledge Graph Builder

**Purpose:** Structure discovered knowledge as entities and relationships.

**Schema:**
```
ENTITY(id, type, name, description, source_url, confidence)
RELATION(entity1_id, relation_type, entity2_id, source_url, confidence)
TOPIC(id, name, description, entity_ids[])
```

**Extraction:**
- NER for entities (people, organizations, concepts)
- Relation extraction (LLM-based)
- Topic clustering (embedding-based)

#### 7. Search Engine Interface

**Purpose:** Leverage existing search engines for initial URL discovery.

**Supported Engines:**
- Google (via SerpAPI or scraping)
- Bing (via API)
- DuckDuckGo (HTML scraping)
- Google Scholar
- ArXiv
- News aggregators

---

## 🔧 Implementation Plan

### Phase 1: Core Infrastructure (Est. ~800 lines)

| File | Component | Lines |
|------|-----------|-------|
| `types.py` | Discovery types | ~200 |
| `intent.py` | Intent parsing | ~250 |
| `frontier.py` | URL frontier with priority | ~350 |

### Phase 2: Scoring & Ranking (Est. ~600 lines)

| File | Component | Lines |
|------|-----------|-------|
| `scorer.py` | Hybrid relevance scoring | ~400 |
| `ranker.py` | Content ranking & dedup | ~200 |

### Phase 3: Discovery Engine (Est. ~700 lines)

| File | Component | Lines |
|------|-----------|-------|
| `engine.py` | Main discovery loop | ~500 |
| `search.py` | Search engine interfaces | ~200 |

### Phase 4: Knowledge Building (Est. ~400 lines)

| File | Component | Lines |
|------|-----------|-------|
| `knowledge.py` | Knowledge graph construction | ~400 |

### Phase 5: Orchestrator (Est. ~300 lines)

| File | Component | Lines |
|------|-----------|-------|
| `orchestrator.py` | High-level discovery API | ~300 |

**Total Estimated:** ~2,800 lines across 9 files

---

## 📦 Dependencies

### Required
- `playwright` - Already in use for crawling
- `numpy` - Numerical operations
- `httpx` - HTTP requests for APIs

### Recommended
- `sentence-transformers` - Semantic embeddings (SBERT, E5)
- `scikit-learn` - TF-IDF, cosine similarity
- `datasketch` - MinHash/LSH for deduplication

### Optional
- `spacy` - Named Entity Recognition
- `networkx` - Knowledge graph operations

---

## 🔗 Integration Points

### With Existing Components

| Component | Integration |
|-----------|-------------|
| **StealthEngine** | Use for all page fetches (anti-detection) |
| **VisualNavigator** | Use for visual page understanding |
| **AuthRecovery** | Use when authentication is required |
| **Existing Crawler** | Extend, not replace |

### API Contract

```python
from crawler_ai.scraper.organic_discovery import (
    OrganicDiscovery,
    DiscoveryIntent,
    DiscoveryResult,
    DiscoveredPage,
)

# Initialize
discovery = OrganicDiscovery(
    embedding_model="sentence-transformers/all-MiniLM-L6-v2",
    max_pages=100,
    relevance_threshold=0.65,
)

# Discover from natural language
result = await discovery.discover(
    intent="Find the latest breakthroughs in solid-state batteries",
    max_pages=50,
    time_limit_seconds=300,
)

# Access results
for page in result.pages:
    print(f"[{page.relevance_score:.2f}] {page.title}")
    print(f"  URL: {page.url}")
    print(f"  Summary: {page.summary}")

# Access knowledge graph
for entity in result.entities:
    print(f"Entity: {entity.name} ({entity.type})")
```

---

## 🧪 Evaluation Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| **Precision@K** | Relevance of top K results | > 0.80 |
| **Recall** | Coverage of relevant content | > 0.60 |
| **NDCG** | Ranking quality | > 0.75 |
| **Discovery Speed** | Pages per minute | > 10 |
| **Exploration Efficiency** | Relevant / Total pages | > 0.40 |

---

## 🎯 Design Decisions

### 1. Two-Tier Architecture
**Decision:** Separate Intent Parser (high-level) from Discovery Engine (low-level).
**Rationale:** Research shows 2-tier architectures (Agent-E) outperform single-model approaches by 16%+.

### 2. Hybrid Relevance Scoring
**Decision:** Combine lexical (TF-IDF), semantic (embeddings), structural (links), and visual (VLM) signals.
**Rationale:** No single method captures all aspects of relevance. Hybrid approaches achieve best precision.

### 3. Dual-Queue Frontier
**Decision:** Use front queues (priority) + back queues (politeness) architecture.
**Rationale:** Industry standard (Google, Bing). Balances exploration with server respect.

### 4. URL Prediction Before Fetch
**Decision:** Predict URL relevance from anchor text before fetching.
**Rationale:** Saves bandwidth and time. Only fetch promising URLs.

### 5. Lazy Embedding
**Decision:** Only compute embeddings for content above lexical threshold.
**Rationale:** Embeddings are expensive. Pre-filter with cheap TF-IDF first.

---

## ⚠️ Challenges & Mitigations

| Challenge | Mitigation |
|-----------|------------|
| Embedding model size | Use lightweight model (MiniLM-L6, 80MB) |
| Rate limiting | Politeness rules, domain queues |
| JavaScript-heavy sites | Already solved by VisualNavigator |
| Authentication walls | Already solved by AuthRecovery |
| Search engine blocking | Rotate user agents, use APIs where possible |
| Topic drift | Re-calculate relevance periodically, prune low scorers |

---

## 📊 Success Criteria

### Minimum Viable
- [ ] Parse natural language intent into structured goals
- [ ] Discover relevant URLs from search engines
- [ ] Score pages for relevance (above 0.7 correlation with human judgment)
- [ ] Return ranked results with summaries

### Production Ready
- [ ] Knowledge graph construction
- [ ] Multi-session discovery (persist and resume)
- [ ] Real-time progress callbacks
- [ ] Configurable stopping conditions
- [ ] Integration with all existing Knowledge Grid components

---

## 🚀 Next Steps

1. **Implement Phase 1:** Core types and intent parsing
2. **Implement Phase 2:** Relevance scoring with hybrid approach
3. **Implement Phase 3:** Discovery engine with frontier management
4. **Implement Phase 4:** Knowledge graph builder
5. **Implement Phase 5:** Unified orchestrator
6. **Test:** End-to-end discovery on sample intents
7. **Integrate:** Connect with Stealth, Visual, Auth components

---

*Research Complete. Ready for Implementation.*
