"""
Zenith Citation Extractor (Sentient Component)

Parses 'References' sections from extracted Markdown to build the citation graph.
Robustly handles multiple formats:
- [1] Author, Title, Year
- Author (Year). Title...
- 1. Author. Title.

And most importantly, uses Heuristics + LLM Fallback (if configured) 
to normalize incomplete references into searchable queries.
"""

import re
import logging
from typing import List, Dict, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class Citation:
    raw_text: str
    title: Optional[str] = None
    authors: Optional[List[str]] = None
    year: Optional[int] = None
    url: Optional[str] = None
    relevance_score: float = 0.0

class CitationExtractor:
    def __init__(self):
        # Regex Patterns
        self.ref_header_pattern = re.compile(
            r'^(#+\s*)?(References|Bibliography|Works Cited|Literature Cited)', 
            re.IGNORECASE | re.MULTILINE
        )
        
        # [1] Author...
        self.bracket_pattern = re.compile(r'\[(\d+)\]\s*(.+)')
        
        # 1. Author...
        self.number_dot_pattern = re.compile(r'^(\d+)\.\s+(.+)')
        
        # Author (Year)...
        self.author_year_pattern = re.compile(r'^([A-Z][a-z]+(?:, [A-Z]\.)?.*?)\((\d{4})\)\.?\s*(.+)')

    def extract(self, markdown_text: str) -> List[Citation]:
        """
        Extracts citations from the 'References' section of a paper.
        
        1. Find the section.
        2. Split into entries.
        3. Parse each entry into metadata.
        """
        refs_text = self._find_references_section(markdown_text)
        if not refs_text:
            logger.warning("No 'References' section found.")
            return []
            
        citations = []
        entries = self._split_entries(refs_text)
        
        for entry in entries:
            parsed = self._parse_entry(entry)
            if parsed:
                citations.append(parsed)
                
        logger.info(f"Extracted {len(citations)} citations from paper.")
        return citations

    def _find_references_section(self, text: str) -> Optional[str]:
        """Locates the text block containing references."""
        match = self.ref_header_pattern.search(text)
        if match:
            start_idx = match.end()
            # Heuristic: Take everything until the end, or until next highly likely big header?
            # Usually References are last. Sometimes 'Appendix' follows.
            # Look for next header '# '
            rest = text[start_idx:]
            
            # Simple cut at next big header (if any)
            next_header = re.search(r'\n#\s+', rest)
            if next_header:
                return rest[:next_header.start()]
            return rest
        return None

    def _split_entries(self, text: str) -> List[str]:
        """Splits the reference block into individual citation strings."""
        if not text: return []
        
        lines = text.strip().split('\n')
        entries = []
        current_entry = []
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            # Heuristic: New entry usually starts with [N] or N. or Author
            is_start = (
                self.bracket_pattern.match(line) or 
                self.number_dot_pattern.match(line) or
                (len(line) > 10 and line[0].isupper() and not line.startswith('http')) # Weak heuristic
            )
            
            if is_start and current_entry:
                entries.append(" ".join(current_entry))
                current_entry = [line]
            else:
                current_entry.append(line)
                
        if current_entry:
            entries.append(" ".join(current_entry))
            
        return entries

    def _parse_entry(self, raw_text: str) -> Optional[Citation]:
        """
        Parses a raw citation string into structured metadata.
        This is where 'Sentience' (LLM) would heavily effective,
        but we start with robust Regex.
        
        Tries to extract Title and Year.
        """
        title = None
        year = None
        authors = []
        url = None
        
        # 1. Cleaning
        clean_text = raw_text
        bracket_match = self.bracket_pattern.match(raw_text)
        if bracket_match:
            clean_text = bracket_match.group(2)
        else:
            dot_match = self.number_dot_pattern.match(raw_text)
            if dot_match:
                clean_text = dot_match.group(2)
                
        # 2. Extract Year (Simple 4-digit search)
        year_matches = re.findall(r'\(?([12]\d{3})\)?', clean_text)
        if year_matches:
            # Assume strict latest year logic or last one? usually near start
            year = int(year_matches[0]) 

        # 3. Extract URL/DOI
        url_match = re.search(r'(https?://[^\s]+|doi\.org/[^\s]+)', clean_text)
        if url_match:
            url = url_match.group(1)
            
        # 4. Extract Title (The Hard Part)
        # Heuristic: Title is usually between Authors and Journal/Conference
        # "Au1, Au2. (Year). Title of Paper. Journal..."
        # We split by '.'?
        parts = clean_text.split('.')
        if len(parts) >= 3:
            # Assume part 0 is authors, part 1 (or 2 if year is separate) is title?
            # Simplistic fallback: The longest segment is likely the title
            sorted_parts = sorted(parts, key=len, reverse=True)
            candidate_title = sorted_parts[0].strip()
            if len(candidate_title) > 10:
                title = candidate_title
        else:
             title = clean_text[:100] # Fallback
             
        if not title:
            return None
            
        return Citation(
            raw_text=clean_text,
            title=title,
            year=year,
            url=url
        )

    def extract_links(self, markdown_text: str) -> List[Citation]:
        """
        Extracts semantic links from Markdown text (for Web Graph exploration).
        Follows [Link Text](URL) patterns.
        """
        if not markdown_text: return []
        
        # Regex for [Text](URL)
        link_pattern = re.compile(r'\[([^\]]+)\]\((https?://[^\)]+)\)')
        
        matches = link_pattern.findall(markdown_text)
        citations = []
        
        # Heuristics to filter navigation/junk links
        junk_keywords = ["login", "sign up", "privacy", "term", "contact", "about", "home", "menu", "search", "cookie"]
        
        for text, url in matches:
            text_lower = text.lower()
            if len(text) < 3 or any(k in text_lower for k in junk_keywords):
                continue
            
            # Create citation object from link
            citations.append(Citation(
                raw_text=f"[{text}]({url})",
                title=text,
                url=url,
                relevance_score=1.0 # Base relevance, graph will adjust
            ))
            
        logger.info(f"Extracted {len(citations)} semantic links from content.")
        return citations
