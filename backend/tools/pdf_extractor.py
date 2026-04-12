"""
📄 High-Fidelity PDF Extractor
=============================

Advanced PDF text extraction using PyMuPDF (fitz) with OCR fallback.
Ported from ZenithOS for RPE Sentient Upgrade.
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

# Try to import tesseract for OCR fallback
try:
    import pytesseract
    from PIL import Image
    HAS_OCR = True
except ImportError:
    HAS_OCR = False

@dataclass
class ExtractionResult:
    full_text: str = ""
    sections: Dict[str, str] = field(default_factory=dict)
    pages: List[str] = field(default_factory=list)
    page_count: int = 0
    extraction_method: str = "pymupdf"
    errors: List[str] = field(default_factory=list)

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
]

class PDFExtractor:
    def __init__(self, use_ocr_fallback: bool = True):
        self.use_ocr_fallback = use_ocr_fallback and HAS_OCR

    def extract(self, pdf_path: str | Path | bytes) -> ExtractionResult:
        if not HAS_PYMUPDF:
            return ExtractionResult(errors=["PyMuPDF not installed"])

        try:
            if isinstance(pdf_path, bytes):
                doc = fitz.open(stream=pdf_path, filetype="pdf")
            else:
                doc = fitz.open(pdf_path)
            
            result = ExtractionResult(page_count=doc.page_count)
            all_text_parts = []

            for page_num in range(doc.page_count):
                page = doc[page_num]
                text = page.get_text("text")

                if len(text.strip()) < 50 and self.use_ocr_fallback:
                    text = self._ocr_page(page)

                result.pages.append(text)
                all_text_parts.append(text)

            doc.close()
            result.full_text = "\n\n".join(all_text_parts)
            result.sections = self._detect_sections(result.full_text)
            return result

        except Exception as e:
            logger.error(f"PDF extraction failed: {e}")
            return ExtractionResult(errors=[str(e)])

    def _ocr_page(self, page) -> str:
        if not HAS_OCR: return ""
        try:
            pix = page.get_pixmap(dpi=300)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            return pytesseract.image_to_string(img)
        except Exception:
            return ""

    def _detect_sections(self, text: str) -> Dict[str, str]:
        sections = {}
        lines = text.split("\n")
        current_section = None
        current_content = []

        for line in lines:
            section_found = None
            for pattern, section_name in SECTION_PATTERNS:
                if re.match(pattern, line.strip(), re.IGNORECASE):
                    section_found = section_name
                    break
            
            if section_found:
                if current_section:
                    sections[current_section] = "\n".join(current_content).strip()
                current_section = section_found
                current_content = []
            elif current_section:
                current_content.append(line)

        if current_section:
            sections[current_section] = "\n".join(current_content).strip()
        return sections

_extractor = None
def get_pdf_extractor() -> PDFExtractor:
    global _extractor
    if _extractor is None:
        _extractor = PDFExtractor()
    return _extractor
