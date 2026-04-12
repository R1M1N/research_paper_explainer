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

logger = logging.getLogger(__name__)

try:
    import fitz  # PyMuPDF old style
except ImportError:
    try:
        import pymupdf as fitz  # PyMuPDF new style
    except ImportError:
        logger.error("PyMuPDF not found. Please install with `pip install pymupdf`")
        fitz = None
import pdfplumber
from PIL import Image
import cv2
import numpy as np

from .models import PaperMetadata, PageData
import ollama
import io
import base64
import subprocess
from .model_manager import get_model_manager, TaskType

class PDFProcessor:
    """Process PDF documents and extract structured information"""
    
    def __init__(self):
        self.max_file_size = 50 * 1024 * 1024  # 50MB
        self.supported_formats = ['.pdf']
        
    async def process_pdf(self, file_path: Path, high_fidelity: bool = False) -> Dict[str, Any]:
        """
        Process a PDF file and extract structured information
        
        Args:
            file_path: Path to the PDF file
            high_fidelity: If True, uses the VLM-based high-fidelity pipeline (slower but perfect).
            
        Returns:
            Dictionary containing extracted information
        """
        try:
            from pathlib import Path
            file_path = Path(file_path)
            
            # Validate file
            if not file_path.exists():
                raise FileNotFoundError(f"File not found: {file_path}")
            
            if file_path.stat().st_size > self.max_file_size:
                raise ValueError(f"File too large: {file_path.stat().st_size} bytes")
            
            # Extract metadata using multiple methods
            metadata_info = await self._extract_metadata(file_path)
            
            if high_fidelity:
                vlm = VLMProcessor()
                output_dir = file_path.parent / "extracted_data"
                pages_data = await vlm.process_pdf_high_fidelity(file_path, output_dir)
            else:
                pages_data = await self._extract_pages_data(file_path)
                
            structured_text = self._extract_structured_text(pages_data)
            
            return {
                "title": metadata_info['title'],
                "authors": metadata_info['authors'],
                "abstract": metadata_info['abstract'],
                "text": structured_text["full_text"],
                "pages": pages_data,
                "metadata": metadata_info['metadata'],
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
        
        # Create metadata object (without title - title is stored separately in Paper)
        metadata = PaperMetadata(
            authors=authors,
            abstract=abstract,
            keywords=keywords,
            journal=journal,
            doi=doi
        )
        
        # Return both metadata and title separately
        return {
            'title': title or "Unknown Title",
            'authors': authors,
            'abstract': abstract,
            'metadata': metadata
        }
    
    async def _extract_pages_data(self, file_path: Path) -> List[PageData]:
        """Extract text with Page-Level Checkpointing"""
        import json
        cache_dir = Path(".rpe_cache") / file_path.stem / "pages"
        cache_dir.mkdir(parents=True, exist_ok=True)
        
        pages_data = []
        tables_by_page = {}
        
        # Step 1: Extract Tables (pdfplumber)
        try:
            with pdfplumber.open(file_path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    # Check Cache
                    page_cache_file = cache_dir / f"page_{page_num}.json"
                    if page_cache_file.exists():
                        continue # We'll load text and tables together later

                    try:
                        page_tables = page.extract_tables()
                        if page_tables:
                            tables = []
                            for table in page_tables:
                                tables.append({
                                    "rows": len(table),
                                    "columns": len(table[0]) if table else 0,
                                    "data": table
                                })
                            tables_by_page[page_num] = tables
                    except Exception as e:
                        logger.warning(f"Table extraction failed on page {page_num}: {e}")
        except Exception as e:
            logger.warning(f"pdfplumber table extraction failed: {e}")

        # Step 2: Extract Text (PyMuPDF) with Resume Logic
        try:
            doc = fitz.open(file_path)
            total_pages = len(doc)
            
            for page_num in range(1, total_pages + 1):
                page_cache_file = cache_dir / f"page_{page_num}.json"
                
                if page_cache_file.exists():
                    with open(page_cache_file, "r") as f:
                        data = json.load(f)
                        pages_data.append(PageData(**data))
                        continue
                
                # Process new page
                page = doc[page_num - 1]
                text = page.get_text()
                equation_count = self._count_equations(text)
                tables = tables_by_page.get(page_num, [])
                
                page_data = PageData(
                    page_number=page_num,
                    text=text,
                    images=[],
                    tables=tables,
                    equations=[f"Equation {i+1}" for i in range(equation_count)]
                )
                
                # Save to Cache
                with open(page_cache_file, "w") as f:
                    json.dump(asdict(page_data), f)
                
                pages_data.append(page_data)
                if page_num % 5 == 0:
                    logger.info(f"Processed and cached {page_num}/{total_pages} pages")
            
            logger.info(f"Successfully processed {len(pages_data)} pages (Checkpoints active)")
            doc.close()
            
        except Exception as e:
            logger.error(f"Text extraction failed: {e}")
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
    """Extract images and diagrams from PDFs including vector graphics"""
    
    def __init__(self, output_dir: str = "data/images"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.min_figure_area = 40000  # Min pixels^2 for a figure (200x200)
        self.render_dpi = 200  # High DPI for quality renders
        
    async def extract_images(self, file_path: Path) -> List[str]:
        """Extract images with Page-Level Checkpointing"""
        extracted_images = []
        cache_dir = Path(".rpe_cache") / file_path.stem / "images"
        cache_dir.mkdir(parents=True, exist_ok=True)
        
        try:
            doc = fitz.open(file_path)
            
            for page_num in range(len(doc)):
                page_cache_file = cache_dir / f"page_{page_num+1}_images.json"
                if page_cache_file.exists():
                    with open(page_cache_file, "r") as f:
                        cached_paths = json.load(f)
                        # Filter for existing files only
                        existing = [p for p in cached_paths if os.path.exists(p)]
                        extracted_images.extend(existing)
                        continue

                page = doc.load_page(page_num)
                page_extracted = []
                
                # --- Method 1: Extract embedded raster images ---
                image_list = page.get_images(full=True)
                for img_index, img in enumerate(image_list):
                    try:
                        xref = img[0]
                        pix = fitz.Pixmap(doc, xref)
                        
                        if pix.width < 150 or pix.height < 150:
                            pix = None
                            continue
                        
                        image_filename = f"page_{page_num+1}_embed_{img_index+1}.png"
                        image_path = self.output_dir / image_filename
                        
                        if pix.n - pix.alpha < 4:
                            pix.save(str(image_path))
                        else:
                            pix1 = fitz.Pixmap(fitz.csRGB, pix)
                            pix1.save(str(image_path))
                            pix1 = None
                        
                        page_extracted.append(str(image_path))
                        pix = None
                    except Exception: continue
                
                # --- Method 2: Render page and detect figure regions ---
                try:
                    figures = await self._extract_figures_from_page(page, page_num)
                    page_extracted.extend(figures)
                except Exception: pass
                
                # Save Page Cache
                with open(page_cache_file, "w") as f:
                    json.dump(page_extracted, f)
                
                extracted_images.extend(page_extracted)
            
            doc.close()
            logger.info(f"Extracted {len(extracted_images)} images/figures (Checkpoints active)")
            
        except Exception as e:
            logger.error(f"Error extracting images: {e}")
            raise
        
        return extracted_images
    
    async def _extract_figures_from_page(self, page, page_num: int) -> List[str]:
        """
        Render page at high DPI and detect figure-like regions.
        This captures vector diagrams, charts, and complex figures.
        """
        extracted = []
        
        # Render page to high-res image
        mat = fitz.Matrix(self.render_dpi / 72, self.render_dpi / 72)
        pix = page.get_pixmap(matrix=mat)
        
        # Convert to numpy array for OpenCV processing
        img_data = pix.tobytes("png")
        nparr = np.frombuffer(img_data, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if img is None:
            return extracted
        
        # Convert to grayscale and detect edges
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Detect figure regions: Look for bordered or distinct areas
        # Apply adaptive thresholding
        thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                       cv2.THRESH_BINARY_INV, 15, 5)
        
        # Find contours
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        figure_idx = 0
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            area = w * h
            
            # Filter: Must be large enough, not too thin, and not full-page
            if area < self.min_figure_area:
                continue
            aspect = max(w, h) / max(1, min(w, h))
            if aspect > 8:  # Too thin (likely text column)
                continue
            if w > img.shape[1] * 0.95 and h > img.shape[0] * 0.95:
                continue  # Full page
            if h < 100 or w < 100:
                continue
            
            # Crop the figure with some padding
            pad = 10
            x1, y1 = max(0, x - pad), max(0, y - pad)
            x2, y2 = min(img.shape[1], x + w + pad), min(img.shape[0], y + h + pad)
            
            figure_crop = img[y1:y2, x1:x2]
                        # Save figure
            figure_idx += 1
            filename = f"page_{page_num+1}_figure_{figure_idx}.png"
            filepath = self.output_dir / filename
            cv2.imwrite(str(filepath), figure_crop)
            extracted.append(str(filepath))
        
        return extracted

class VLMProcessor:
    """
    High-Fidelity VLM Document Parser
    Implements Phase 2 (Parsing) of the FINAL_PIPELINE.md spec.
    """
    
    def __init__(self, model_manager=None):
        self.model_manager = model_manager or get_model_manager()
        self.batch_size = 8  # As per FINAL_PIPELINE.md: Flow-Master Sequential Batching
        
    async def process_pdf_high_fidelity(self, file_path: Path, output_dir: Path) -> List[PageData]:
        """
        Full High-Fidelity Pipeline:
        1. Phase 1: pdftoppm (4K extraction)
        2. Phase 2: MiniCPM-o batch parsing
        """
        # 1. Phase 1: Extraction (pdftoppm)
        img_dir = output_dir / "high_res_pages"
        img_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"🚀 Phase 1: pdftoppm extraction for {file_path.name}")
        try:
            # pdftoppm -png -r 300 input.pdf output_prefix
            subprocess.run([
                "pdftoppm", "-png", "-r", "300", 
                str(file_path), str(img_dir / "page")
            ], check=True)
            
            # Get sorted list of generated images
            image_paths = sorted(list(img_dir.glob("page-*.png")))
            logger.info(f"✅ Extracted {len(image_paths)} high-res pages.")
        except Exception as e:
            logger.error(f"pdftoppm failed: {e}. Falling back to standard rendering.")
            from .pdf_renderer import PDFRenderer
            renderer = PDFRenderer(zoom_factor=6.0)
            image_paths = renderer.render_pdf_pages(file_path, img_dir)

        # 2. Phase 2: Parsing (MiniCPM-o)
        pages_data = []
        
        # Load Model once for the entire PDF
        model_info = self.model_manager.load_model_for_task(TaskType.VISION_UNDERSTANDING)
        if not model_info:
            logger.error("VLM Model could not be loaded. Aborting high-fidelity parse.")
            return []

        # Flow-Master Sequential Batching
        for i in range(0, len(image_paths), self.batch_size):
            batch = image_paths[i:i + self.batch_size]
            logger.info(f"🧠 Parsing batch {i//self.batch_size + 1} ({len(batch)} pages)...")
            
            for j, img_path in enumerate(batch):
                page_num = i + j + 1
                text = await self._parse_single_image(img_path, model_info)
                
                pages_data.append(PageData(
                    page_number=page_num,
                    text=text,
                    images=[str(img_path)],
                    tables=[],
                    equations=[]
                ))
            
            # Mandatory VRAM cleanup between batches (as per spec)
            logger.info("🧹 Mandatory VRAM cleanup after batch.")
            # We don't necessarily need to UNLOAD the model if it's the same task,
            # but we definitely need to clear cache and collect garbage.
            import torch
            import gc
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

        return pages_data

    async def _parse_single_image(self, img_path: Path, model_info: Any) -> str:
        """Helper for localized VLM parsing"""
        prompt = """Please transcribe this research paper page exactly. 
Preserve the document structure (headings, lists, tables).
Convert tables to high-fidelity Markdown tables.
Preserve mathematical formulas using LaTeX.
Output ONLY the clean Markdown."""

        try:
            # Case 1: HF Model (Transformers) - The "Better Way"
            if isinstance(model_info, dict) and model_info.get("type") == "hf_local":
                model = model_info["model"]
                tokenizer = model_info["tokenizer"]
                
                # Note: MiniCPM-V-o-4.5 specific inference logic goes here.
                # Usually requires specific image processing methods.
                # Assuming standard multimodal pipeline for now.
                # For actual MiniCPM-V, we'd use model.chat(...) if trust_remote_code=True
                
                image = Image.open(img_path).convert('RGB')
                msgs = [{'role': 'user', 'content': [image, prompt]}]
                
                # Check for model-specific chat method (MiniCPM-V style)
                if hasattr(model, 'chat'):
                    res = model.chat(
                        image=None,
                        msgs=msgs,
                        tokenizer=tokenizer,
                        sampling=True,
                        temperature=0.1
                    )
                    return res
                else:
                    # Fallback to standard generation if chat() not found
                    return "VLM Inference (Generic HF) Result Pending"

            # Case 2: Ollama Support
            elif isinstance(model_info, dict) and model_info.get("type") == "ollama":
                with open(img_path, "rb") as f:
                    img_bytes = f.read()
                base64_image = base64.b64encode(img_bytes).decode('utf-8')
                return self.model_manager.call_ollama(model_info["model_id"], prompt, images=[base64_image])

        except Exception as e:
            logger.error(f"VLM parse error for {img_path.name}: {e}")
            return f"[VLM ERROR: {e}]"
        
        return ""