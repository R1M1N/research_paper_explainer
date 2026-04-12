"""
Advanced Search Agent - Phase 20

Natural language search with:
- NL query parsing
- Faceted filters
- Saved searches
- Search alerts
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Set
from datetime import datetime
from enum import Enum
import re
import json
from pathlib import Path


class SearchFacet(Enum):
    """Available search facets."""
    TOPIC = "topic"
    METHOD = "method"
    YEAR = "year"
    VENUE = "venue"
    AUTHOR = "author"
    DATASET = "dataset"


@dataclass
class ParsedQuery:
    """Parsed natural language query."""
    original_query: str
    keywords: List[str]
    facets: Dict[str, List[str]]
    year_range: Optional[tuple]
    author_filter: Optional[str]
    exclude_terms: List[str]
    
    def to_dict(self) -> Dict:
        return {
            "original_query": self.original_query,
            "keywords": self.keywords,
            "facets": self.facets,
            "year_range": self.year_range,
            "author_filter": self.author_filter,
            "exclude_terms": self.exclude_terms
        }


@dataclass
class FacetedSearchResult:
    """Search result with facet counts."""
    results: List[Dict]
    facet_counts: Dict[str, Dict[str, int]]
    total_results: int
    query_time_ms: int
    
    def to_dict(self) -> Dict:
        return {
            "results": self.results,
            "facet_counts": self.facet_counts,
            "total_results": self.total_results,
            "query_time_ms": self.query_time_ms
        }


@dataclass
class SavedSearch:
    """A saved search with optional alerts."""
    id: str
    user_id: str
    name: str
    query: str
    parsed_query: ParsedQuery
    created_at: datetime
    last_run: Optional[datetime]
    alert_enabled: bool
    alert_frequency: str  # daily, weekly
    results_count: int
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.name,
            "query": self.query,
            "parsed_query": self.parsed_query.to_dict(),
            "created_at": self.created_at.isoformat(),
            "last_run": self.last_run.isoformat() if self.last_run else None,
            "alert_enabled": self.alert_enabled,
            "alert_frequency": self.alert_frequency,
            "results_count": self.results_count
        }


class AdvancedSearchAgent:
    """
    Advanced search with NL parsing and facets.
    
    Features:
    1. Parse natural language queries
    2. Extract facets (topic, method, year, venue)
    3. Faceted search with counts
    4. Save searches with alerts
    """
    
    def __init__(self, storage_path: str = "data/saved_searches"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.saved_searches: Dict[str, SavedSearch] = {}
        
        # Query patterns
        self.method_keywords = [
            "transformer", "cnn", "rnn", "lstm", "attention", "bert", 
            "gpt", "resnet", "gan", "vae", "diffusion", "rl"
        ]
        self.topic_keywords = {
            "nlp": ["language", "text", "nlp", "translation", "sentiment"],
            "cv": ["image", "visual", "vision", "object", "detection"],
            "speech": ["speech", "audio", "voice", "asr"],
            "ml": ["learning", "classification", "regression", "clustering"]
        }
        self.venues = [
            "neurips", "icml", "iclr", "cvpr", "acl", "emnlp", 
            "aaai", "ijcai", "eccv", "iccv", "naacl"
        ]
    
    def parse_query(self, query: str) -> ParsedQuery:
        """
        Parse a natural language query.
        
        Examples:
        - "papers about attention in vision"
        - "transformer methods for NLP from 2020-2023"
        - "papers by Vaswani on attention"
        """
        query_lower = query.lower()
        
        # Extract year range
        year_range = self._extract_year_range(query)
        
        # Extract author
        author = self._extract_author(query)
        
        # Extract exclude terms (NOT, -)
        exclude = self._extract_excludes(query)
        
        # Extract facets
        facets = {
            "topic": self._extract_topics(query_lower),
            "method": self._extract_methods(query_lower),
            "venue": self._extract_venues(query_lower)
        }
        
        # Extract remaining keywords
        keywords = self._extract_keywords(query, exclude)
        
        return ParsedQuery(
            original_query=query,
            keywords=keywords,
            facets=facets,
            year_range=year_range,
            author_filter=author,
            exclude_terms=exclude
        )
    
    def _extract_year_range(self, query: str) -> Optional[tuple]:
        """Extract year range from query."""
        # "from 2020-2023", "2020 to 2023", "since 2020"
        range_match = re.search(r'(\d{4})\s*[-to]+\s*(\d{4})', query)
        if range_match:
            return (int(range_match.group(1)), int(range_match.group(2)))
        
        since_match = re.search(r'since\s+(\d{4})', query.lower())
        if since_match:
            return (int(since_match.group(1)), 2024)
        
        return None
    
    def _extract_author(self, query: str) -> Optional[str]:
        """Extract author filter from query."""
        # "by Vaswani", "author:Vaswani"
        by_match = re.search(r'by\s+([A-Z][a-z]+)', query)
        if by_match:
            return by_match.group(1)
        
        author_match = re.search(r'author:(\w+)', query)
        if author_match:
            return author_match.group(1)
        
        return None
    
    def _extract_excludes(self, query: str) -> List[str]:
        """Extract excluded terms from query."""
        excludes = []
        
        # "NOT term"
        not_matches = re.findall(r'NOT\s+(\w+)', query, re.IGNORECASE)
        excludes.extend(not_matches)
        
        # "-term"
        minus_matches = re.findall(r'-(\w+)', query)
        excludes.extend(minus_matches)
        
        return excludes
    
    def _extract_topics(self, query: str) -> List[str]:
        """Extract topic facets."""
        topics = []
        for topic, keywords in self.topic_keywords.items():
            if any(kw in query for kw in keywords):
                topics.append(topic)
        return topics
    
    def _extract_methods(self, query: str) -> List[str]:
        """Extract method facets."""
        return [m for m in self.method_keywords if m in query]
    
    def _extract_venues(self, query: str) -> List[str]:
        """Extract venue facets."""
        return [v for v in self.venues if v in query]
    
    def _extract_keywords(self, query: str, excludes: List[str]) -> List[str]:
        """Extract remaining search keywords."""
        # Remove special patterns
        clean = re.sub(r'(by\s+\w+|author:\w+|since\s+\d+|\d{4}[-to]+\d{4}|NOT\s+\w+|-\w+)', '', query)
        
        # Split and filter
        words = clean.lower().split()
        stopwords = {'about', 'for', 'in', 'on', 'the', 'a', 'an', 'and', 'or', 'papers', 'using', 'with'}
        
        keywords = [w for w in words if w not in stopwords and len(w) > 2 and w not in excludes]
        return list(set(keywords))
    
    def search_with_facets(
        self,
        papers: List[Dict],
        parsed_query: ParsedQuery
    ) -> FacetedSearchResult:
        """
        Search papers with faceted filtering.
        
        Args:
            papers: List of papers to search
            parsed_query: Parsed query with filters
            
        Returns:
            FacetedSearchResult with results and facet counts
        """
        import time
        start_time = time.time()
        
        results = []
        facet_counts = {
            "year": {},
            "topic": {},
            "method": {},
            "venue": {}
        }
        
        for paper in papers:
            # Check if paper matches
            if self._matches_query(paper, parsed_query):
                results.append(paper)
                
                # Update facet counts
                year = str(paper.get("year", "unknown"))
                facet_counts["year"][year] = facet_counts["year"].get(year, 0) + 1
                
                # Extract topics from paper
                paper_text = f"{paper.get('title', '')} {paper.get('abstract', '')}".lower()
                for topic, keywords in self.topic_keywords.items():
                    if any(kw in paper_text for kw in keywords):
                        facet_counts["topic"][topic] = facet_counts["topic"].get(topic, 0) + 1
                
                # Extract methods
                for method in self.method_keywords:
                    if method in paper_text:
                        facet_counts["method"][method] = facet_counts["method"].get(method, 0) + 1
        
        query_time = int((time.time() - start_time) * 1000)
        
        return FacetedSearchResult(
            results=results,
            facet_counts=facet_counts,
            total_results=len(results),
            query_time_ms=query_time
        )
    
    def _matches_query(self, paper: Dict, query: ParsedQuery) -> bool:
        """Check if paper matches query."""
        paper_text = f"{paper.get('title', '')} {paper.get('abstract', '')}".lower()
        
        # Check keywords
        if query.keywords:
            if not any(kw in paper_text for kw in query.keywords):
                return False
        
        # Check excludes
        for exclude in query.exclude_terms:
            if exclude.lower() in paper_text:
                return False
        
        # Check year range
        if query.year_range:
            year = paper.get("year", 0)
            if year < query.year_range[0] or year > query.year_range[1]:
                return False
        
        # Check author
        if query.author_filter:
            authors = paper.get("authors", [])
            if not any(query.author_filter.lower() in a.lower() for a in authors):
                return False
        
        return True
    
    def save_search(
        self,
        user_id: str,
        name: str,
        query: str,
        alert_enabled: bool = False,
        alert_frequency: str = "weekly"
    ) -> SavedSearch:
        """Save a search for later use."""
        search_id = f"search_{user_id}_{datetime.now().timestamp()}"
        
        saved = SavedSearch(
            id=search_id,
            user_id=user_id,
            name=name,
            query=query,
            parsed_query=self.parse_query(query),
            created_at=datetime.now(),
            last_run=None,
            alert_enabled=alert_enabled,
            alert_frequency=alert_frequency,
            results_count=0
        )
        
        self.saved_searches[search_id] = saved
        self._persist_saved_search(saved)
        
        return saved
    
    def _persist_saved_search(self, search: SavedSearch):
        """Save search to storage."""
        path = self.storage_path / f"{search.id}.json"
        with open(path, 'w') as f:
            json.dump(search.to_dict(), f, indent=2)
    
    def get_saved_searches(self, user_id: str) -> List[SavedSearch]:
        """Get all saved searches for a user."""
        return [s for s in self.saved_searches.values() if s.user_id == user_id]
    
    def delete_saved_search(self, search_id: str) -> bool:
        """Delete a saved search."""
        if search_id in self.saved_searches:
            del self.saved_searches[search_id]
            path = self.storage_path / f"{search_id}.json"
            if path.exists():
                path.unlink()
            return True
        return False
