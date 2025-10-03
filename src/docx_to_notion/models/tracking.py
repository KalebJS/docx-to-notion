"""Tracking data models for migration progress and error handling."""

from dataclasses import dataclass, field
from typing import Optional, List, Tuple


@dataclass
class ProcessingStatus:
    """Tracks processing status of a file.
    
    Attributes:
        file_path: Path to the file being processed
        status: Current status ('pending', 'processing', 'success', 'failed')
        notion_page_id: Notion page ID after successful creation
        error_message: Error message if processing failed
        attempts: Number of processing attempts made
    """
    file_path: str
    status: str  # "pending", "processing", "success", "failed"
    notion_page_id: Optional[str] = None
    error_message: Optional[str] = None
    attempts: int = 0


@dataclass
class MigrationReport:
    """Final migration report with statistics.
    
    Attributes:
        total_files: Total number of files processed
        successful: Number of successfully converted files
        failed: Number of failed conversions
        skipped: Number of skipped files
        failed_files: List of (filename, error) tuples for failed files
        duration_seconds: Total migration duration in seconds
    """
    total_files: int
    successful: int
    failed: int
    skipped: int
    failed_files: List[Tuple[str, str]] = field(default_factory=list)
    duration_seconds: float = 0.0


@dataclass
class ErrorAction:
    """Represents an error handling decision.
    
    Attributes:
        action: Action to take ('retry', 'skip', 'abort')
        wait_seconds: Number of seconds to wait before action
        message: Human-readable message about the action
    """
    action: str  # "retry", "skip", "abort"
    wait_seconds: int = 0
    message: str = ""
