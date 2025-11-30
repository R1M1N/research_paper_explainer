"""
Document processing modules for PDF handling and text extraction
"""

import os
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import asyncio
import re
import json
from dataclasses import asdict

import PyMuPDF as fitz
import pdfplumber
from PIL import Image
import cv2
import numpy as np

from .models import PaperMetadata, PageData

logger = logging.getLogger(__name__)

class PDFProcessor:
    """Process PDF documents and extract structured information"""
    
    def __init__(self):
        self.max_file_size = 50 * 1024 * 1024  # 50MB
        self.supported_formats = ['.pdf']
        
    async def process_pdf(self, file_path: Path) -> Dict[str, Any]:
        """
        Process a PDF file and extract structured information
        
        Args:
            file_path: Path to the PDF file
            
        Returns:
            Dictionary containing extracted information
        """
        try:
            # Validate file
            if not file_path.exists():
                raise FileNotFoundError(f"File not found: {file_path}")
            
            if file_path.stat().st_size > self.max_file_size:
                raise ValueError(f"File too large: {file_path.stat().st_size} bytes")
            
            # Extract metadata using multiple methods
            metadata = await self._extract_metadata(file_path)
            pages_data = await self._extract_pages_data(file_path)
            structured_text = self._extract_structured_text(pages_data)
            
            return {
                "title": metadata.title,
                "authors": metadata.authors,
                "abstract": metadata.abstract,
                "text": structured_text["full_text"],
                "pages": pages_data,
                "metadata": asdict(metadata),
                "structured_sections": structured_text["sections"]
            }
            
        except Exception as e:
            logger.error(f"Error processing PDF {file_path}: {str(e)}")
            raise
    
    async def _extract_metadata(self, file_path: Path) -> PaperMetadata:
        """Extract metadata from PDF using multiple methods"""
        
        # Method 1: PyMuPDF metadata
        try:
            doc = fitz.open(file_path)
            pdf_metadata = doc.metadata
            
            # Extract from metadata if available
            title = pdf_metadata.get('title', '')
            authors = pdf_metadata.get('author', '').split(',') if pdf_metadata.get('author') else []
            
            doc.close()
            
        except Exception as e:
            logger.warning(f"Error extracting metadata with PyMuPDF: {e}")
            title = ""
            authors = []
        
        # Method 2: pdfplumber for better text analysis
        try:
            with pdfplumber.open(file_path) as pdf:
                first_page_text = ""
                if pdf.pages:
                    first_page_text = pdf.pages[0].extract_text() or ""
                
                # Try to extract title from first page
                if not title and first_page_text:
                    title = self._extract_title_from_text(first_page_text)
                
                # Try to extract authors from first page
                if not authors and first_page_text:
                    authors = self._extract_authors_from_text(first_page_text)
                
                # Try to find abstract
                abstract = ""
                for page in pdf.pages[:3]:  # Check first few pages for abstract
                    page_text = page.extract_text() or ""
                    abstract = self._extract_abstract_from_text(page_text)
                    if abstract:
                        break
        
        except Exception as e:
            logger.warning(f"Error extracting metadata with pdfplumber: {e}")
            abstract = ""
        
        # Extract additional metadata
        keywords = self._extract_keywords(file_path)
        journal, doi = self._extract_publication_info(file_path)
        
        return PaperMetadata(
            title=title or "Unknown Title",
            authors=authors,
            abstract=abstract,
            keywords=keywords,
            journal=journal,
            doi=doi
        )
    
    async def _extract_pages_data(self, file_path: Path) -> List[PageData]:
        """Extract text and structured data from each page"""
        
        pages_data = []
        
        try:
            with pdfplumber.open(file_path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    # Extract text
                    page_text = page.extract_text() or ""
                    
                    # Extract tables
                    tables = []
                    try:
                        page_tables = page.extract_tables()
                        if page_tables:
                            for table in page_tables:
                                tables.append({
                                    "rows": len(table),
                                    "columns": len(table[0]) if table else 0,
                                    "data": table
                                })
                    except Exception as e:
                        logger.warning(f"Error extracting tables from page {page_num}: {e}")
                    
                    # Count equations (simple heuristic)
                    equation_count = self._count_equations(page_text)
                    
                    # Create PageData object
                    page_data = PageData(
                        page_number=page_num,
                        text=page_text,
                        images=[],  # Images will be extracted separately
                        tables=tables,
                        equations=[f"Equation {i+1}" for i in range(equation_count)]
                    )
                    
                    pages_data.append(page_data)
        
        except Exception as e:
            logger.error(f"Error extracting pages data: {e}")
            raise
        
        return pages_data
    
    def _extract_title_from_text(self, text: str) -> str:
        """Extract title from paper text"""
        lines = text.split('\n')[:10]  # Check first 10 lines
        
        # Look for title patterns
        for line in lines:
            line = line.strip()
            if len(line) > 10 and not line.lower().startswith('abstract') and not line.lower().startswith('introduction'):
                # Remove excessive whitespace
                line = re.sub(r'\s+', ' ', line)
                return line
        
        return ""
    
    def _extract_authors_from_text(self, text: str) -> List[str]:
        """Extract author names from paper text"""
        lines = text.split('\n')[:15]  # Check first 15 lines
        
        authors = []
        for line in lines:
            line = line.strip()
            if not line or line.lower().startswith('abstract'):
                continue
            
            # Pattern for author names (simple heuristic)
            if re.match(r'^[A-Z][a-z]+ [A-Z][a-z]+', line):  # First Last pattern
                authors.append(line)
            elif ',' in line and len(line.split(',')) > 1:
                # Multiple authors separated by comma
                parts = [part.strip() for part in line.split(',') if part.strip()]
                authors.extend(parts)
        
        return authors[:5]  # Limit to 5 authors
    
    def _extract_abstract_from_text(self, text: str) -> str:
        """Extract abstract from paper text"""
        # Look for abstract section
        abstract_patterns = [
            r'abstract[:\s]*(.*?)(?=\n\s*\n|\n\s*[1-9]|\n\s*introduction|\n\s*keywords)',
            r'abstract[:\s]*(.*?)(?=\n\s*\n\s*[1-9])',
            r'abstract[:\s]*(.*?)(?=\n\s*\n)',
        ]
        
        for pattern in abstract_patterns:
            match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
            if match:
                abstract = match.group(1).strip()
                if len(abstract) > 50:  # Minimum abstract length
                    return abstract
        
        return ""
    
    def _extract_keywords(self, file_path: Path) -> List[str]:
        """Extract keywords from PDF"""
        try:
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages[:3]:  # Check first few pages
                    text = page.extract_text() or ""
                    keywords_match = re.search(r'keywords?[:\s]*(.*?)(?=\n\s*\n)', text, re.IGNORECASE)
                    if keywords_match:
                        keywords_text = keywords_match.group(1)
                        # Split by comma or semicolon
                        keywords = re.split(r'[;,]', keywords_text)
                        return [kw.strip() for kw in keywords if kw.strip()][:10]  # Limit to 10
        except Exception as e:
            logger.warning(f"Error extracting keywords: {e}")
        
        return []
    
    def _extract_publication_info(self, file_path: Path) -> Tuple[str, str]:
        """Extract journal and DOI information"""
        journal = ""
        doi = ""
        
        try:
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages[:5]:  # Check first few pages
                    text = page.extract_text() or ""
                    
                    # Extract DOI
                    doi_pattern = r'(?:doi[:\s]*)?(10\.\d+/[^\s\]]+)'
                    doi_match = re.search(doi_pattern, text, re.IGNORECASE)
                    if doi_match:
                        doi = doi_match.group(1)
                    
                    # Extract journal (simple heuristic)
                    journal_patterns = [
                        r'(?:journal|conference|proceedings)[:\s]*([A-Z][^.\n]*(?:Journal|Conference|Proceedings|Transactions)[^.\n]*)',
                        r'([A-Z][A-Z\s]+(?:Journal|Conference|Proceedings|Transactions))'
                    ]
                    
                    for pattern in journal_patterns:
                        journal_match = re.search(pattern, text)
                        if journal_match:
                            journal = journal_match.group(1).strip()
                            break
                    
                    if doi or journal:
                        break
        except Exception as e:
            logger.warning(f"Error extracting publication info: {e}")
        
        return journal, doi
    
    def _count_equations(self, text: str) -> int:
        """Count potential equations in text using simple heuristics"""
        # Count mathematical symbols and patterns
        equation_patterns = [
            r'\$\$.*?\$\$',  # LaTeX display math
            r'\$.*?\$',      # LaTeX inline math
            r'Equation\s+\d+',  # Explicit equation references
            r'formula\s+\d+',   # Formula references
        ]
        
        count = 0
        for pattern in equation_patterns:
            count += len(re.findall(pattern, text, re.IGNORECASE))
        
        return count
    
    def _extract_structured_text(self, pages_data: List[PageData]) -> Dict[str, Any]:
        """Extract structured text sections from pages"""
        
        # Combine all text
        full_text = "\n\n".join([page.text for page in pages_data])
        
        # Identify common academic sections
        sections = self._identify_sections(full_text)
        
        return {
            "full_text": full_text,
            "sections": sections
        }
    
    def _identify_sections(self, text: str) -> Dict[str, str]:
        """Identify common academic paper sections"""
        
        section_patterns = {
            "abstract": r'abstract[:\s]*(.*?)(?=\n\s*\n|\n\s*introduction|\n\s*[1-9])',
            "introduction": r'introduction[:\s]*(.*?)(?=\n\s*\n|\n\s*methodology|\n\s*methods|\n\s*related work|\n\s*[1-9])',
            "methodology": r'(?:methodology|methods?)[:\s]*(.*?)(?=\n\s*\n|\n\s*results|\n\s*experiments|\n\s*evaluation|\n\s*[1-9])',
            "results": r'results?[:\s]*(.*?)(?=\n\s*\n|\n\s*discussion|\n\s*conclusion|\n\s*[1-9])',
            "discussion": r'discussion[:\s]*(.*?)(?=\n\s*\n|\n\s*conclusion|\n\s*limitations|\n\s*[1-9])',
            "conclusion": r'conclusion[s]?[:\s]*(.*?)(?=\n\s*\n|\n\s*references|\n\s*acknowledgments|\n\s*[1-9])',
            "references": r'references[:\s]*(.*?)(?=\n\s*\n|$)',
        }
        
        sections = {}
        for section_name, pattern in section_patterns.items():
            match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
            if match:
                sections[section_name] = match.group(1).strip()
        
        return sections

class ImageExtractor:
    """Extract images and diagrams from PDFs"""
    
    def __init__(self, output_dir: str = "data/images"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
    async def extract_images(self, file_path: Path) -> List[str]:
        """
        Extract images from PDF file
        
        Args:
            file_path: Path to the PDF file
            
        Returns:
            List of extracted image file paths
        """
        extracted_images = []
        
        try:
            doc = fitz.open(file_path)
            image_count = 0
            
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                
                # Get page images
                image_list = page.get_images(full=True)
                
                for img_index, img in enumerate(image_list):
                    try:
                        # Get image data
                        xref = img[0]
                        pix = fitz.Pixmap(doc, xref)
                        
                        # Skip very small images (likely icons)
                        if pix.width < 100 or pix.height < 100:
                            pix = None
                            continue
                        
                        # Generate filename
                        image_filename = f"page_{page_num+1}_img_{img_index+1}.png"
                        image_path = self.output_dir / image_filename
                        
                        # Save image
                        if pix.n - pix.alpha < 4:  # GRAY or RGB
                            pix.save(str(image_path))
                        else:  # CMYK: convert to RGB first
                            pix1 = fitz.Pixmap(fitz.csRGB, pix)
                            pix1.save(str(image_path))
                            pix1 = None
                        
                        extracted_images.append(str(image_path))
                        image_count += 1
                        
                        pix = None
                        
                    except Exception as e:
                        logger.warning(f"Error extracting image {img_index} from page {page_num}: {e}")
                        continue
            
            doc.close()
            logger.info(f"Extracted {image_count} images from {file_path}")
            
        except Exception as e:
            logger.error(f"Error extracting images from {file_path}: {e}")
            raise
        
        return extracted_images