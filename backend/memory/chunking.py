"""
Zenith Semantic Chunker

Chunks documents intelligently based on structure (Markdown) and semantic breaks.
Optimized for research papers, documentation, and technical content.

Features:
1. Markdown Header Awareness (#, ##, ###)
2. Semantic Paragraph Grouping (Optional)
3. Recursive Splitting (Standard LangChain-style)
"""

import re
from typing import List, Dict, Tuple

class SemanticChunker:
    """
    Intelligently splits text using Markdown structure and semantic rules.
    """

    def __init__(self, chunk_size=512, overlap=64, min_chunk_size=32):
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.min_chunk_size = min_chunk_size
        
        # Regex for Markdown headers (at start of line)
        self.header_pattern = re.compile(r"^#+\s+(.*)", re.MULTILINE)

    def chunk_markdown(self, markdown: str) -> List[Dict]:
        """
        Split markdown into semantic chunks based on headers.
        
        Args:
            markdown: The markdown string.
            
        Returns:
            List[Dict] with {"content": str, "header": str, "level": int}
        """
        chunks = []
        
        # 1. Normalize line endings
        markdown = markdown.replace("\r\n", "\n")
        
        # 2. Split by headers
        sections = self._split_by_headers(markdown)
        
        # 3. Refine (chunk large sections recursively)
        for section in sections:
            content = section["content"].strip()
            header = section["header"]
            
            if len(content) <= self.chunk_size:
                if len(content) > self.min_chunk_size:
                    chunks.append(section)
            else:
                # Need to sub-chunk this large section
                sub_chunks = self._recursive_split(content)
                for sub in sub_chunks:
                    chunks.append({
                        "content": sub,
                        "header": header,
                        "level": section.get("level", 0)
                    })
                    
        return chunks

    def _split_by_headers(self, text: str) -> List[Dict]:
        """Splits markdown text by headers."""
        lines = text.split('\n')
        sections = []
        current_header = "Introduction"  # Default if no header
        current_level = 0
        buffer = []
        
        for line in lines:
            match = self.header_pattern.match(line)
            if match:
                # Save previous section if not empty
                if buffer:
                    sections.append({
                        "header": current_header,
                        "level": current_level,
                        "content": "\n".join(buffer)
                    })
                    buffer = []
                
                # Start new section
                header_text = match.group(0).strip("# ").strip()
                level = match.group(0).count("#")
                current_header = header_text
                current_level = level
                # Include the header line in the content context? Ideally yes.
                buffer.append(line)
            else:
                buffer.append(line)
                
        # Last section
        if buffer:
            sections.append({
                "header": current_header,
                "level": current_level,
                "content": "\n".join(buffer)
            })
            
        return sections

    def _recursive_split(self, text: str) -> List[str]:
        """
        Recursively splits text by separators:
        1. Paragraphs (\n\n)
        2. Lists/items (\n)
        3. Sentences (. )
        4. Words ( )
        5. Characters
        """
        if len(text) <= self.chunk_size:
            return [text]
            
        separators = ["\n\n", "\n", ". ", " ", ""]
        final_chunks = []
        
        # Try splitting by first separator that yields chunks smaller than threshold?
        # A simpler approach: Iteratively split the *largest* chunk until all fit.
        # But let's follow a standard recursive strategy.
        
        def split_text(t: str, separators: List[str]) -> List[str]:
            if len(t) <= self.chunk_size:
                return [t]
            
            if not separators:
                # Last resort: Hard cut
                return [t[i:i+self.chunk_size] for i in range(0, len(t), self.chunk_size - self.overlap)]
            
            sep = separators[0]
            parts = t.split(sep)
            chunks = []
            current_chunk = []
            current_len = 0
            
            for part in parts:
                part_len = len(part) + len(sep) # Estimate
                if current_len + part_len > self.chunk_size and current_chunk:
                    # Flush current buffer
                    chunks.append(sep.join(current_chunk))
                    current_chunk = []
                    current_len = 0
                
                current_chunk.append(part)
                current_len += part_len
            
            # Flush remainder
            if current_chunk:
                chunks.append(sep.join(current_chunk))
            
            # Recurse on chunks that are still too big
            result = []
            for c in chunks:
                if len(c) > self.chunk_size:
                    result.extend(split_text(c, separators[1:]))
                else:
                    result.append(c)
            return result

        return split_text(text, separators)
