"""DOCX to Markdown conversion service."""

import logging
from pathlib import Path
from markitdown import MarkItDown

from ..models.conversion import ConversionResult, ImageData


logger = logging.getLogger(__name__)


class DocxToMarkdownConverter:
    """Converts DOCX files to Markdown format using MarkItDown.
    
    This class handles the conversion of DOCX documents to Markdown text
    and extracts embedded images for separate processing.
    """
    
    def __init__(self):
        """Initialize the MarkItDown converter."""
        self.converter: MarkItDown = MarkItDown()
        logger.debug("DocxToMarkdownConverter initialized")
    
    def convert(self, docx_path: str) -> ConversionResult:
        """Convert a DOCX file to Markdown.
        
        Args:
            docx_path: Path to the DOCX file to convert
            
        Returns:
            ConversionResult with markdown content, images, and success status
        """
        try:
            logger.info(f"Converting DOCX file: {docx_path}")
            
            # Validate file exists
            path = Path(docx_path)
            if not path.exists():
                error_msg = f"File not found: {docx_path}"
                logger.error(error_msg)
                return ConversionResult(
                    markdown_content="",
                    images=[],
                    success=False,
                    error_message=error_msg
                )
            
            # Convert DOCX to Markdown using MarkItDown
            result = self.converter.convert(docx_path)
            markdown_content = result.text_content
            
            # Extract images from the DOCX file
            images = self.extract_images(docx_path)
            
            # Strip image references from markdown since we can't host them
            # This prevents invalid image URL errors in Notion
            if images:
                logger.info(f"Stripping {len(images)} image references from markdown (no external hosting configured)")
                markdown_content = self._strip_image_references(markdown_content)
            
            logger.info(f"Successfully converted {docx_path} to Markdown")
            logger.debug(f"Extracted {len(images)} images from {docx_path}")
            
            return ConversionResult(
                markdown_content=markdown_content,
                images=images,
                success=True,
                error_message=None
            )
            
        except Exception as e:
            error_msg = f"Failed to convert {docx_path}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return ConversionResult(
                markdown_content="",
                images=[],
                success=False,
                error_message=error_msg
            )
    
    def _strip_image_references(self, markdown: str) -> str:
        """Strip image references from markdown content.
        
        Removes markdown image syntax like ![alt](url) since we can't
        host images externally without additional configuration.
        
        Args:
            markdown: Markdown content with potential image references
            
        Returns:
            Markdown content with image references removed
        """
        import re
        # Remove markdown image syntax: ![alt text](image_url)
        # This regex matches ![anything](anything)
        cleaned = re.sub(r'!\[([^\]]*)\]\([^\)]+\)', r'[Image: \1]', markdown)
        return cleaned
    
    def extract_images(self, docx_path: str) -> list[ImageData]:
        """Extract images from a DOCX file.
        
        Args:
            docx_path: Path to the DOCX file
            
        Returns:
            List of ImageData objects for each extracted image
        """
        images: list[ImageData] = []
        
        try:
            logger.debug(f"Extracting images from: {docx_path}")
            
            # Import python-docx here to avoid import errors if not installed
            from docx import Document
            
            # Open the DOCX file using python-docx
            doc = Document(docx_path)
            
            # Extract images from document relationships
            for rel in doc.part.rels.values():
                if "image" in rel.target_ref:
                    try:
                        # Get image data
                        image_part = rel.target_part
                        image_data = image_part.blob
                        
                        # Get image filename and format
                        filename = rel.target_ref.split('/')[-1]
                        image_format = filename.split('.')[-1].lower()
                        
                        images.append(ImageData(
                            filename=filename,
                            data=image_data,
                            format=image_format
                        ))
                        
                        logger.debug(f"Extracted image: {filename}")
                        
                    except Exception as e:
                        logger.warning(f"Failed to extract image from {docx_path}: {str(e)}")
                        continue
            
            logger.info(f"Extracted {len(images)} images from {docx_path}")
            
        except Exception as e:
            logger.warning(f"Failed to extract images from {docx_path}: {str(e)}")
        
        return images
