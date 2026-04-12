
import logging
from pathlib import Path
from typing import List, Optional, Tuple
import fitz  # PyMuPDF
from PIL import Image
import io

logger = logging.getLogger(__name__)

class PDFRenderer:
    """
    Renders PDF pages as high-resolution images for VLM input.
    """
    
    def __init__(self, zoom_factor: float = 4.0):
        """
        Initialize the renderer.
        
        Args:
            zoom_factor (float): The zoom factor for rendering. 
                                 Default 4.0 (approx 2400px width for A4).
                                 Use 6.0-7.0 for 4K resolution.
        """
        self.zoom_factor = zoom_factor
        self.matrix = fitz.Matrix(zoom_factor, zoom_factor)

    def render_pdf_pages(self, pdf_path: Path, output_dir: Path) -> List[Path]:
        """
        Render all pages of a PDF to images.
        
        Args:
            pdf_path: Path to the source PDF.
            output_dir: Directory to save the images.
            
        Returns:
            List of paths to the generated images.
        """
        if not output_dir.exists():
            output_dir.mkdir(parents=True, exist_ok=True)
            
        image_paths = []
        
        try:
            doc = fitz.open(pdf_path)
            logger.info(f"Rendering {len(doc)} pages from {pdf_path.name} at {self.zoom_factor}x zoom")
            
            for page_num, page in enumerate(doc):
                # Render page to pixmap
                pix = page.get_pixmap(matrix=self.matrix, alpha=False)
                
                # Save as PNG
                image_filename = f"page_{page_num + 1}.png"
                image_path = output_dir / image_filename
                pix.save(str(image_path))
                
                image_paths.append(image_path)
                logger.debug(f"Rendered page {page_num + 1} to {image_path}")
                
            doc.close()
            logger.info(f"Successfully rendered {len(image_paths)} pages.")
            return image_paths
            
        except Exception as e:
            logger.error(f"Failed to render PDF pages: {e}")
            raise
