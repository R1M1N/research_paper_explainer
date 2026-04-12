"""
Citation Analyzer Agent - Reference and Citation Analysis

Comprehensive citation understanding for research papers:
- Reference extraction and parsing
- In-text citation context detection
- Citation importance ranking
- Related paper discovery via Semantic Scholar
"""

import logging
import re
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

from .base import BaseAgent, AgentResponse
from ..models import Paper
from ..model_manager import TaskType

logger = logging.getLogger(__name__)


class CitationType(Enum):
    """How the citation is used in the paper"""
    FOUNDATIONAL = "foundational"  # Core work that this paper builds on
    COMPARISON = "comparison"      # Used for comparing results
    METHODOLOGY = "methodology"    # Method/technique borrowed
    BACKGROUND = "background"      # General context
    EXTENSION = "extension"        # Work being extended
    CRITIQUE = "critique"          # Work being criticized/improved upon
    UNKNOWN = "unknown"


@dataclass
class Reference:
    """A parsed reference from the bibliography"""
    index: int  # [1], [2], etc.
    raw_text: str
    title: Optional[str] = None
    authors: List[str] = field(default_factory=list)
    year: Optional[int] = None
    venue: Optional[str] = None  # Journal/Conference
    doi: Optional[str] = None
    arxiv_id: Optional[str] = None
    url: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "raw_text": self.raw_text,
            "title": self.title,
            "authors": self.authors,
            "year": self.year,
            "venue": self.venue,
            "doi": self.doi,
            "arxiv_id": self.arxiv_id,
            "url": self.url
        }


@dataclass
class CitationContext:
    """A specific instance where a reference is cited"""
    reference_index: int
    context_text: str  # Surrounding text
    page_number: Optional[int] = None
    citation_type: CitationType = CitationType.UNKNOWN
    sentiment: str = "neutral"  # positive, negative, neutral
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "reference_index": self.reference_index,
            "context_text": self.context_text,
            "page_number": self.page_number,
            "citation_type": self.citation_type.value,
            "sentiment": self.sentiment
        }


@dataclass
class CitationSummary:
    """Complete citation analysis for a paper"""
    paper_id: str
    total_references: int
    references: List[Reference]
    citation_contexts: List[CitationContext]
    most_cited: List[int]  # Indices of most frequently cited refs
    key_citations: List[int]  # Indices of foundational/important refs
    year_distribution: Dict[int, int]  # Year -> count
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "total_references": self.total_references,
            "references": [r.to_dict() for r in self.references],
            "citation_contexts": [c.to_dict() for c in self.citation_contexts],
            "most_cited": self.most_cited,
            "key_citations": self.key_citations,
            "year_distribution": self.year_distribution
        }


# Regex patterns for citation parsing
PATTERNS = {
    # Reference section headers
    "ref_section": re.compile(
        r'^(?:references|bibliography|works cited|cited works|literature)\s*$',
        re.IGNORECASE | re.MULTILINE
    ),
    
    # Numbered reference: [1] or 1.
    "numbered_ref": re.compile(r'^\s*\[?(\d+)\]?\.?\s+(.+)$', re.MULTILINE),
    
    # In-text citations: [1], [1,2], [1-3]
    "inline_single": re.compile(r'\[(\d+)\]'),
    "inline_multi": re.compile(r'\[(\d+(?:\s*,\s*\d+)*)\]'),
    "inline_range": re.compile(r'\[(\d+)\s*[-–]\s*(\d+)\]'),
    
    # Author-year: (Smith, 2023), (Smith et al., 2023)  
    "author_year": re.compile(r'\(([A-Z][a-z]+(?:\s+et\s+al\.)?),?\s*(\d{4})\)'),
    
    # Extract year from reference
    "year": re.compile(r'\b(19|20)\d{2}\b'),
    
    # Extract DOI
    "doi": re.compile(r'10\.\d{4,}/[^\s]+'),
    
    # Extract arXiv ID
    "arxiv": re.compile(r'arxiv[:\s]*(\d{4}\.\d{4,})', re.IGNORECASE),
    
    # Extract URL
    "url": re.compile(r'https?://[^\s\]]+'),
    
    # Title patterns (quoted or in specific formats)
    "quoted_title": re.compile(r'["""]([^"""]+)["""]'),
}


class CitationAnalyzerAgent(BaseAgent):
    """
    Agent for analyzing citations and references in research papers.
    
    Features:
    - Reference section extraction and parsing
    - In-text citation context detection
    - Citation type classification
    - Important citation identification
    - Year distribution analysis
    """
    
    def __init__(self):
        super().__init__(name="CitationAnalyzerAgent")
    
    def process(self, paper: Paper) -> AgentResponse:
        """
        Perform complete citation analysis on a paper.
        
        Args:
            paper: Paper object with extracted text
            
        Returns:
            AgentResponse with citation summary
        """
        logger.info(f"Analyzing citations for: {paper.title}")
        
        text = paper.text if hasattr(paper, 'text') and paper.text else ""
        if not text:
            return AgentResponse(
                content="No text content available for citation analysis.",
                metadata={"paper_id": paper.id},
                sources=[],
                confidence=0.0
            )
        
        try:
            # 1. Extract reference section
            ref_section = self._find_reference_section(text)
            
            # 2. Parse individual references
            references = self._parse_references(ref_section)
            
            # 3. Find citation contexts in paper body
            contexts = self._find_citation_contexts(text, references)
            
            # 4. Analyze citation importance
            most_cited, key_citations = self._analyze_importance(references, contexts)
            
            # 5. Compute year distribution
            year_dist = self._compute_year_distribution(references)
            
            # Build summary
            summary = CitationSummary(
                paper_id=paper.id,
                total_references=len(references),
                references=references,
                citation_contexts=contexts,
                most_cited=most_cited,
                key_citations=key_citations,
                year_distribution=year_dist
            )
            
            # Generate human-readable content
            content = self._generate_summary_text(summary)
            
            return AgentResponse(
                content=content,
                metadata=summary.to_dict(),
                sources=[f"Reference [{r.index}]" for r in references[:10]],
                confidence=0.8 if references else 0.3
            )
            
        except Exception as e:
            logger.error(f"Citation analysis failed: {e}")
            return AgentResponse(
                content=f"Citation analysis encountered an error: {str(e)}",
                metadata={"paper_id": paper.id, "error": str(e)},
                sources=[],
                confidence=0.0
            )
    
    def _find_reference_section(self, text: str) -> str:
        """Find and extract the references section"""
        # Look for section header
        match = PATTERNS["ref_section"].search(text)
        if match:
            start_idx = match.end()
            # Look for next section or end
            next_section = re.search(
                r'^(?:appendix|acknowledgment|about|author)',
                text[start_idx:],
                re.IGNORECASE | re.MULTILINE
            )
            if next_section:
                return text[start_idx:start_idx + next_section.start()]
            return text[start_idx:]
        
        # Fallback: look for references at the end
        # Assume last 20% of paper is references
        last_portion = text[int(len(text) * 0.8):]
        return last_portion
    
    def _parse_references(self, ref_section: str) -> List[Reference]:
        """Parse individual references from reference section"""
        references = []
        
        # Method 1: Try LLM-based parsing (most accurate)
        if len(ref_section) > 50:
            try:
                references = self._parse_references_llm(ref_section)
                if references:
                    logger.info(f"LLM extracted {len(references)} references")
                    return references
            except Exception as e:
                logger.warning(f"LLM reference parsing failed: {e}")
        
        # Method 2: Fallback to Regex (faster but brittle)
        logger.info("Falling back to regex citation parsing")
        
        # Try numbered reference format first
        matches = PATTERNS["numbered_ref"].findall(ref_section)
        
        if matches:
            for idx_str, raw_text in matches:
                ref = self._parse_single_reference(int(idx_str), raw_text.strip())
                references.append(ref)
        else:
            # Fallback: split by newlines or patterns
            lines = ref_section.strip().split('\n')
            current_ref = []
            current_idx = 1
            
            for line in lines:
                line = line.strip()
                if not line:
                    if current_ref:
                        raw_text = ' '.join(current_ref)
                        ref = self._parse_single_reference(current_idx, raw_text)
                        references.append(ref)
                        current_ref = []
                        current_idx += 1
                else:
                    current_ref.append(line)
            
            # Don't forget last reference
            if current_ref:
                raw_text = ' '.join(current_ref)
                ref = self._parse_single_reference(current_idx, raw_text)
                references.append(ref)
        
        logger.info(f"Extracted {len(references)} references via regex")
        return references

    def _parse_references_llm(self, ref_section: str) -> List[Reference]:
        """Parse references using LLM for better accuracy"""
        import json
        
        # Truncate to reasonable length (approx 30 refs) to fit context
        # 10k characters is roughly 2500 tokens
        context = ref_section[:10000]
        
        prompt = f"""
Extract the bibliographic references from the text below into a JSON array.
For each reference, capture:
- "index": The number [1], or 1 if unnumbered
- "raw_text": The full reference string
- "title": Title of the paper/work
- "authors": List of author names
- "year": Year of publication (integer)
- "venue": Conference or journal name (optional)

Return ONLY valid JSON. No markdown formatting, no thinking blocks.
If the list is long, extract at least the first 20 references.

Text:
{context}
"""
        
        try:
            # Clean thinking blocks automatically handled by BaseAgent now
            response = self.generate_text(
                prompt, 
                temperature=0.2, 
                task_type=TaskType.TEXT_GENERATION
            )
            
            # Find JSON block
            import re
            json_match = re.search(r'\[.*\]', response, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                data = json.loads(json_str)
                
                refs = []
                for item in data:
                    # Validate year
                    year = item.get('year')
                    if year:
                        try:
                            year = int(str(year)[:4]) # Fix if "2023."
                            if year < 1800 or year > 2030:
                                year = None
                        except:
                            year = None
                    
                    refs.append(Reference(
                        index=int(item.get('index', 0)),
                        raw_text=item.get('raw_text', ''),
                        title=item.get('title'),
                        authors=item.get('authors', []) if isinstance(item.get('authors'), list) else [str(item.get('authors', ''))],
                        year=year,
                        venue=item.get('venue')
                    ))
                return refs
        except Exception as e:
            logger.error(f"LLM parsing error: {e}")
            raise e
            
        return []
    
    def _parse_single_reference(self, index: int, raw_text: str) -> Reference:
        """Parse metadata from a single reference string"""
        ref = Reference(index=index, raw_text=raw_text)
        
        # Extract year
        year_match = PATTERNS["year"].search(raw_text)
        if year_match:
            ref.year = int(year_match.group())
        
        # Extract DOI
        doi_match = PATTERNS["doi"].search(raw_text)
        if doi_match:
            ref.doi = doi_match.group()
        
        # Extract arXiv ID
        arxiv_match = PATTERNS["arxiv"].search(raw_text)
        if arxiv_match:
            ref.arxiv_id = arxiv_match.group(1)
        
        # Extract URL
        url_match = PATTERNS["url"].search(raw_text)
        if url_match:
            ref.url = url_match.group()
        
        # Extract title (quoted text)
        title_match = PATTERNS["quoted_title"].search(raw_text)
        if title_match:
            ref.title = title_match.group(1)
        else:
            # Try to extract title as first long phrase
            # Split by common separators
            parts = re.split(r'[,.]', raw_text)
            for part in parts[1:4]:  # Skip first (usually authors)
                part = part.strip()
                if len(part) > 20 and not part.isdigit() and not re.match(r'^\d{4}$', part):
                    ref.title = part
                    break
        
        # Extract authors (before first comma/period or quoted title)
        author_text = raw_text.split(',')[0] if ',' in raw_text else raw_text.split('.')[0]
        # Clean and limit
        if len(author_text) < 100:
            ref.authors = [author_text.strip()]
        
        return ref
    
    def _find_citation_contexts(
        self,
        text: str,
        references: List[Reference]
    ) -> List[CitationContext]:
        """Find where each reference is cited in the paper"""
        contexts = []
        
        # Find all inline citations
        for match in PATTERNS["inline_single"].finditer(text):
            ref_idx = int(match.group(1))
            
            # Get surrounding context (100 chars before and after)
            start = max(0, match.start() - 150)
            end = min(len(text), match.end() + 150)
            context_text = text[start:end].strip()
            
            # Classify citation type
            citation_type = self._classify_citation(context_text)
            
            contexts.append(CitationContext(
                reference_index=ref_idx,
                context_text=context_text,
                citation_type=citation_type
            ))
        
        # Also find multi-citations like [1,2,3]
        for match in PATTERNS["inline_multi"].finditer(text):
            indices = [int(i.strip()) for i in match.group(1).split(',')]
            
            start = max(0, match.start() - 150)
            end = min(len(text), match.end() + 150)
            context_text = text[start:end].strip()
            
            for ref_idx in indices:
                contexts.append(CitationContext(
                    reference_index=ref_idx,
                    context_text=context_text,
                    citation_type=CitationType.BACKGROUND  # Usually grouped refs
                ))
        
        logger.info(f"Found {len(contexts)} citation contexts")
        return contexts
    
    def _classify_citation(self, context: str) -> CitationType:
        """Classify the type of citation based on context"""
        context_lower = context.lower()
        
        # Check for methodology keywords
        if any(kw in context_lower for kw in ['method', 'approach', 'algorithm', 'technique', 'we use', 'we adopt']):
            return CitationType.METHODOLOGY
        
        # Check for comparison keywords
        if any(kw in context_lower for kw in ['compared to', 'outperform', 'better than', 'unlike', 'in contrast']):
            return CitationType.COMPARISON
        
        # Check for foundational keywords
        if any(kw in context_lower for kw in ['build on', 'based on', 'extend', 'inspired by', 'pioneered']):
            return CitationType.FOUNDATIONAL
        
        # Check for extension
        if any(kw in context_lower for kw in ['we extend', 'improve upon', 'building on']):
            return CitationType.EXTENSION
        
        # Check for critique
        if any(kw in context_lower for kw in ['limitation', 'problem with', 'fails to', 'however']):
            return CitationType.CRITIQUE
        
        return CitationType.BACKGROUND
    
    def _analyze_importance(
        self,
        references: List[Reference],
        contexts: List[CitationContext]
    ) -> Tuple[List[int], List[int]]:
        """Identify most cited and key foundational references"""
        # Count citation frequency
        citation_counts = {}
        for ctx in contexts:
            idx = ctx.reference_index
            citation_counts[idx] = citation_counts.get(idx, 0) + 1
        
        # Sort by frequency
        sorted_refs = sorted(citation_counts.items(), key=lambda x: x[1], reverse=True)
        most_cited = [idx for idx, _ in sorted_refs[:5]]
        
        # Identify key/foundational citations
        key_citations = []
        for ctx in contexts:
            if ctx.citation_type in [CitationType.FOUNDATIONAL, CitationType.METHODOLOGY]:
                if ctx.reference_index not in key_citations:
                    key_citations.append(ctx.reference_index)
        
        return most_cited, key_citations[:5]
    
    def _compute_year_distribution(self, references: List[Reference]) -> Dict[int, int]:
        """Compute distribution of reference years"""
        dist = {}
        for ref in references:
            if ref.year:
                dist[ref.year] = dist.get(ref.year, 0) + 1
        return dict(sorted(dist.items()))
    
    def _generate_summary_text(self, summary: CitationSummary) -> str:
        """Generate human-readable citation summary"""
        lines = [
            f"# Citation Analysis",
            f"",
            f"**Total References:** {summary.total_references}",
            f"",
        ]
        
        # Year distribution
        if summary.year_distribution:
            years = list(summary.year_distribution.keys())
            if years:
                lines.append(f"**Year Range:** {min(years)} - {max(years)}")
                recent = sum(v for k, v in summary.year_distribution.items() if k >= 2020)
                lines.append(f"**Recent (2020+):** {recent} references")
                lines.append("")
        
        # Most cited
        if summary.most_cited:
            lines.append("## Most Cited References")
            for idx in summary.most_cited[:5]:
                ref = next((r for r in summary.references if r.index == idx), None)
                if ref:
                    title = ref.title or ref.raw_text[:60]
                    lines.append(f"- [{idx}] {title}...")
            lines.append("")
        
        # Key foundational works
        if summary.key_citations:
            lines.append("## Key Foundational Works")
            for idx in summary.key_citations:
                ref = next((r for r in summary.references if r.index == idx), None)
                if ref:
                    title = ref.title or ref.raw_text[:60]
                    year = f" ({ref.year})" if ref.year else ""
                    lines.append(f"- [{idx}] {title}{year}")
            lines.append("")
        
        return "\n".join(lines)
    
    def get_reference(self, paper: Paper, index: int) -> Optional[Reference]:
        """Get a specific reference by index"""
        text = paper.text if hasattr(paper, 'text') else ""
        ref_section = self._find_reference_section(text)
        references = self._parse_references(ref_section)
        
        for ref in references:
            if ref.index == index:
                return ref
        return None
    
    def get_citation_contexts_for_ref(
        self,
        paper: Paper,
        ref_index: int
    ) -> List[CitationContext]:
        """Get all contexts where a specific reference is cited"""
        text = paper.text if hasattr(paper, 'text') else ""
        ref_section = self._find_reference_section(text)
        references = self._parse_references(ref_section)
        contexts = self._find_citation_contexts(text, references)
        
        return [ctx for ctx in contexts if ctx.reference_index == ref_index]
