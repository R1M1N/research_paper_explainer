"""
📄 PDF Text Extractor
=====================

High-performance PDF text extraction using PyMuPDF (fitz).

Features:
- Fast text extraction (PyMuPDF is 40-97% faster than alternatives)
- Section detection (Introduction, Methods, Results, etc.)
- Figure/table detection
- Equation extraction
- OCR fallback for scanned PDFs
- Page-level chunking for RAG

Performance benchmarks show PyMuPDF averages 0.1s per PDF.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

logger = logging.getLogger(__name__)

# Try to import fitz (PyMuPDF)
try:
    import fitz
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False
    logger.warning("PyMuPDF not installed. PDF extraction will be limited.")

# Try to import tesseract for OCR fallback
try:
    import pytesseract
    from PIL import Image
    HAS_OCR = True
except ImportError:
    HAS_OCR = False


# Common section headers in academic papers
SECTION_PATTERNS = [
    (r"^\s*(?:1\.?\s*)?(?:INTRODUCTION|Introduction)\s*$", "introduction"),
    (r"^\s*(?:2\.?\s*)?(?:RELATED\s*WORK|Related\s*Work|Background)\s*$", "related_work"),
    (r"^\s*(?:3\.?\s*)?(?:METHOD(?:S|OLOGY)?|Method(?:s|ology)?|Approach)\s*$", "methodology"),
    (r"^\s*(?:4\.?\s*)?(?:EXPERIMENT(?:S)?|Experiment(?:s)?)\s*$", "experiments"),
    (r"^\s*(?:5\.?\s*)?(?:RESULT(?:S)?|Result(?:s)?)\s*$", "results"),
    (r"^\s*(?:6\.?\s*)?(?:DISCUSSION|Discussion)\s*$", "discussion"),
    (r"^\s*(?:7\.?\s*)?(?:CONCLUSION(?:S)?|Conclusion(?:s)?|Summary)\s*$", "conclusion"),
    (r"^\s*(?:ABSTRACT|Abstract)\s*$", "abstract"),
    (r"^\s*(?:REFERENCES|References|Bibliography)\s*$", "references"),
    (r"^\s*(?:APPENDIX|Appendix|Supplementary)\s*", "appendix"),
    (r"^\s*(?:ACKNOWLEDGEMENT(?:S)?|Acknowledgement(?:s)?)\s*$", "acknowledgements"),
]


@dataclass
class ExtractionResult:
    """Result of PDF text extraction."""
    
    full_text: str = ""
    sections: Dict[str, str] = field(default_factory=dict)
    pages: List[str] = field(default_factory=list)
    figures: List[Dict[str, Any]] = field(default_factory=list)
    tables: List[Dict[str, Any]] = field(default_factory=list)
    equations: List[str] = field(default_factory=list)
    page_count: int = 0
    word_count: int = 0
    char_count: int = 0
    extraction_method: str = "pymupdf"
    errors: List[str] = field(default_factory=list)
    
    def get_section(self, name: str) -> str:
        """Get a section by name, case-insensitive."""
        name_lower = name.lower()
        for key, value in self.sections.items():
            if key.lower() == name_lower:
                return value
        return ""


@dataclass
class ChunkResult:
    """A chunk of text for RAG/embedding."""
    
    text: str
    page_num: int
    section: Optional[str] = None
    chunk_index: int = 0
    char_start: int = 0
    char_end: int = 0
    
    @property
    def token_estimate(self) -> int:
        """Rough token count estimate (chars / 4)."""
        return len(self.text) // 4


class PDFExtractor:
    """
    High-performance PDF text extractor.
    
    Uses PyMuPDF (fitz) for fast extraction with fallback to OCR
    for scanned documents.
    
    Usage:
        extractor = PDFExtractor()
        
        # Extract full text
        result = extractor.extract("/path/to/paper.pdf")
        print(result.full_text)
        print(result.sections.get("introduction"))
        
        # Extract with chunking for RAG
        chunks = extractor.extract_chunks("/path/to/paper.pdf", chunk_size=512)
    """
    
    def __init__(
        self,
        use_ocr_fallback: bool = True,
        max_pages: int = 100,
        extract_images: bool = False,
        detect_tables: bool = True,
    ):
        """
        Initialize the extractor.
        
        Args:
            use_ocr_fallback: Use OCR for scanned PDFs
            max_pages: Maximum pages to process
            extract_images: Whether to extract images
            detect_tables: Whether to detect table regions
        """
        self.use_ocr_fallback = use_ocr_fallback and HAS_OCR
        self.max_pages = max_pages
        self.extract_images = extract_images
        self.detect_tables = detect_tables
        
        if not HAS_PYMUPDF:
            logger.error("PyMuPDF is required for PDF extraction")
    
    def extract(self, pdf_path: str | Path) -> ExtractionResult:
        """
        Extract text and structure from a PDF.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            ExtractionResult with text, sections, and metadata
        """
        pdf_path = Path(pdf_path)
        
        if not pdf_path.exists():
            return ExtractionResult(errors=[f"File not found: {pdf_path}"])
        
        if not HAS_PYMUPDF:
            return ExtractionResult(errors=["PyMuPDF not installed"])
        
        try:
            return self._extract_with_pymupdf(pdf_path)
        except Exception as e:
            logger.error(f"PDF extraction failed: {e}")
            return ExtractionResult(errors=[str(e)])
    
    def extract_chunks(
        self,
        pdf_path: str | Path,
        chunk_size: int = 512,
        overlap: int = 50,
    ) -> List[ChunkResult]:
        """
        Extract text as chunks for RAG/embedding.
        
        Args:
            pdf_path: Path to PDF file
            chunk_size: Target chunk size in characters
            overlap: Overlap between chunks
            
        Returns:
            List of ChunkResult objects
        """
        result = self.extract(pdf_path)
        
        if not result.full_text:
            return []
        
        chunks = []
        current_section = None
        chunk_index = 0
        
        # Chunk by pages first, then by size
        for page_num, page_text in enumerate(result.pages):
            if not page_text.strip():
                continue
            
            # Detect section changes
            for pattern, section_name in SECTION_PATTERNS:
                if re.search(pattern, page_text[:500], re.MULTILINE):
                    current_section = section_name
                    break
            
            # Split page into chunks
            text = page_text
            char_pos = 0
            
            while char_pos < len(text):
                # Find chunk end
                end_pos = min(char_pos + chunk_size, len(text))
                
                # Try to end at sentence boundary
                if end_pos < len(text):
                    # Look for sentence end
                    search_range = text[char_pos:end_pos]
                    last_period = search_range.rfind(". ")
                    if last_period > chunk_size // 2:
                        end_pos = char_pos + last_period + 2
                
                chunk_text = text[char_pos:end_pos].strip()
                
                if chunk_text:
                    chunks.append(ChunkResult(
                        text=chunk_text,
                        page_num=page_num + 1,
                        section=current_section,
                        chunk_index=chunk_index,
                        char_start=char_pos,
                        char_end=end_pos,
                    ))
                    chunk_index += 1
                
                # Move forward with overlap
                char_pos = end_pos - overlap if end_pos < len(text) else len(text)
        
        return chunks
    
    def _extract_with_pymupdf(self, pdf_path: Path) -> ExtractionResult:
        """Extract using PyMuPDF."""
        
        doc = fitz.open(pdf_path)
        
        result = ExtractionResult(
            page_count=min(doc.page_count, self.max_pages),
            extraction_method="pymupdf",
        )
        
        all_text_parts = []
        
        for page_num in range(min(doc.page_count, self.max_pages)):
            page = doc[page_num]
            
            # Extract text
            text = page.get_text("text")
            
            # Check if text extraction failed (scanned PDF)
            if len(text.strip()) < 50 and self.use_ocr_fallback:
                text = self._ocr_page(page)
            
            result.pages.append(text)
            all_text_parts.append(text)
            
            # Extract figures (images)
            if self.extract_images:
                for img_index, img in enumerate(page.get_images()):
                    try:
                        xref = img[0]
                        base_image = doc.extract_image(xref)
                        result.figures.append({
                            "page": page_num + 1,
                            "index": img_index,
                            "width": base_image.get("width"),
                            "height": base_image.get("height"),
                            "format": base_image.get("ext"),
                        })
                    except Exception:
                        pass
            
            # Detect tables (simple heuristic)
            if self.detect_tables:
                tables = self._detect_tables(page)
                for table in tables:
                    table["page"] = page_num + 1
                    result.tables.append(table)
        
        doc.close()
        
        # Combine all text
        result.full_text = "\n\n".join(all_text_parts)
        result.word_count = len(result.full_text.split())
        result.char_count = len(result.full_text)
        
        # Detect sections
        result.sections = self._detect_sections(result.full_text)
        
        # Extract equations (LaTeX patterns)
        result.equations = self._extract_equations(result.full_text)
        
        return result
    
    def _ocr_page(self, page) -> str:
        """OCR a page using Tesseract."""
        if not HAS_OCR:
            return ""
        
        try:
            # Render page to image
            pix = page.get_pixmap(dpi=300)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            
            # OCR
            text = pytesseract.image_to_string(img)
            return text
            
        except Exception as e:
            logger.warning(f"OCR failed: {e}")
            return ""
    
    def _detect_sections(self, text: str) -> Dict[str, str]:
        """Detect and extract paper sections."""
        sections = {}
        lines = text.split("\n")
        
        current_section = None
        current_content = []
        
        for line in lines:
            # Check if this line is a section header
            section_found = None
            for pattern, section_name in SECTION_PATTERNS:
                if re.match(pattern, line.strip(), re.IGNORECASE):
                    section_found = section_name
                    break
            
            if section_found:
                # Save previous section
                if current_section and current_content:
                    sections[current_section] = "\n".join(current_content).strip()
                
                current_section = section_found
                current_content = []
            elif current_section:
                current_content.append(line)
        
        # Save last section
        if current_section and current_content:
            sections[current_section] = "\n".join(current_content).strip()
        
        return sections
    
    def _detect_tables(self, page) -> List[Dict[str, Any]]:
        """Simple table detection based on layout analysis."""
        tables = []
        
        # Get text blocks with positions
        blocks = page.get_text("dict")["blocks"]
        
        # Look for grid-like structures
        # This is a simplified heuristic
        for block in blocks:
            if block.get("type") == 0:  # Text block
                lines = block.get("lines", [])
                if len(lines) > 2:
                    # Check for regular column structure
                    x_positions = set()
                    for line in lines:
                        for span in line.get("spans", []):
                            x_positions.add(round(span.get("bbox", [0])[0], -1))
                    
                    # If many consistent x positions, likely a table
                    if len(x_positions) > 3:
                        bbox = block.get("bbox", [0, 0, 0, 0])
                        tables.append({
                            "bbox": bbox,
                            "rows": len(lines),
                            "cols_estimate": len(x_positions),
                        })
        
        return tables
    
    def _extract_equations(self, text: str) -> List[str]:
        """Extract LaTeX equations from text."""
        equations = []
        
        # Display math: $$ ... $$ or \[ ... \]
        display_patterns = [
            r"\$\$(.+?)\$\$",
            r"\\\[(.+?)\\\]",
            r"\\begin\{equation\}(.+?)\\end\{equation\}",
            r"\\begin\{align\}(.+?)\\end\{align\}",
        ]
        
        for pattern in display_patterns:
            matches = re.findall(pattern, text, re.DOTALL)
            equations.extend([m.strip() for m in matches])
        
        # Inline math: $ ... $
        inline_matches = re.findall(r"(?<!\$)\$(?!\$)(.+?)(?<!\$)\$(?!\$)", text)
        equations.extend([m.strip() for m in inline_matches if len(m) > 3])
        
        return equations
    
    def get_abstract(self, pdf_path: str | Path) -> str:
        """
        Quick extraction of just the abstract.
        
        Args:
            pdf_path: Path to PDF
            
        Returns:
            Abstract text
        """
        result = self.extract(pdf_path)
        
        # Try detected sections first
        if "abstract" in result.sections:
            return result.sections["abstract"]
        
        # Fall back to first page heuristic
        if result.pages:
            first_page = result.pages[0]
            
            # Look for "Abstract" keyword
            abstract_match = re.search(
                r"(?:ABSTRACT|Abstract)\s*\n(.+?)(?:\n\n|(?:1\.?\s*)?(?:INTRODUCTION|Introduction))",
                first_page,
                re.DOTALL
            )
            
            if abstract_match:
                return abstract_match.group(1).strip()
        
        return ""
    
    def get_references(self, pdf_path: str | Path) -> List[str]:
        """
        Extract reference list from a PDF.
        
        Args:
            pdf_path: Path to PDF
            
        Returns:
            List of reference strings
        """
        result = self.extract(pdf_path)
        
        references_text = result.sections.get("references", "")
        if not references_text:
            return []
        
        # Split by reference numbers [1], [2], etc.
        refs = re.split(r"\[(\d+)\]", references_text)
        
        # Clean up
        references = []
        for i in range(1, len(refs), 2):  # Skip the first split and get pairs
            if i + 1 < len(refs):
                ref_text = refs[i + 1].strip()
                if ref_text:
                    references.append(f"[{refs[i]}] {ref_text}")
        
        return references
