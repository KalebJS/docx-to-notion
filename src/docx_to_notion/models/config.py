"""Configuration data models for the DOCX to Notion migration tool."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class Config:
    """Configuration for DOCX to Notion migration.
    
    Attributes:
        notion_token: Notion API integration token (required)
        database_id: Target Notion database ID (required)
        source_folder: Path to folder containing DOCX files (required)
        batch_size: Number of files to process in a batch (default: 10)
        retry_limit: Maximum number of retry attempts for failed operations (default: 3)
        image_upload_mode: Mode for image handling - "notion" or "external" (default: "notion")
        external_storage_url: URL for external image storage (optional, required if image_upload_mode is "external")
        log_level: Logging level (default: "INFO")
    """
    
    notion_token: str
    database_id: str
    source_folder: str
    batch_size: int = 10
    retry_limit: int = 3
    image_upload_mode: str = "notion"
    external_storage_url: Optional[str] = None
    log_level: str = "INFO"
