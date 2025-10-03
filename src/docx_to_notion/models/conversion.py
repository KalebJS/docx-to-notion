"""Conversion data models for DOCX to Notion transformation."""

from dataclasses import dataclass, field
from typing import Optional, List, Dict


@dataclass
class ImageData:
    """Represents an extracted image from a DOCX file.
    
    Attributes:
        filename: Name of the image file
        data: Raw image data as bytes
        format: Image format (e.g., 'png', 'jpg')
    """
    filename: str
    data: bytes
    format: str


@dataclass
class ConversionResult:
    """Result of DOCX to Markdown conversion.
    
    Attributes:
        markdown_content: Converted Markdown text
        images: List of extracted images
        success: Whether conversion was successful
        error_message: Error message if conversion failed
    """
    markdown_content: str
    images: List[ImageData] = field(default_factory=list)
    success: bool = True
    error_message: Optional[str] = None


@dataclass
class NotionPage:
    """Represents a Notion page to be created.
    
    Attributes:
        title: Page title
        blocks: List of Notion block dictionaries
        parent_id: Parent page or database ID
        file_path: Original DOCX file path for tracking
    """
    title: str
    blocks: List[Dict]
    parent_id: Optional[str]
    file_path: str
