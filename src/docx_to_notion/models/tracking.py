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
class FolderProcessingStatus:
    """Track folder processing status for hierarchical migrations.
    
    Pages are created atomically as database rows - either the folder page
    is created successfully (with its inline database) or it's not created at all.
    
    Attributes:
        folder_path: Path to the folder being processed
        page_created: Whether the folder page has been created (includes inline database)
        notion_page_id: Notion page ID after successful creation
        database_id: Database ID of the inline database within the folder page
        error_message: Error message if processing failed
    """
    folder_path: str
    page_created: bool = False
    notion_page_id: Optional[str] = None
    database_id: Optional[str] = None
    error_message: Optional[str] = None


@dataclass
class HierarchicalMigrationReport:
    """Migration report for hierarchical structure with external tracking only.
    
    Tracks metrics for hierarchical migrations including folder and document processing.
    All tracking is external (logs/console) - no status tracking is stored in Notion.
    
    Attributes:
        total_folders: Total number of folders in the source hierarchy
        total_documents: Total number of DOCX files to process
        folders_created: Number of folder pages successfully created
        documents_processed: Number of documents attempted (successful + failed)
        successful_documents: Number of documents successfully processed
        failed_documents: Number of documents that failed processing
        failed_files: List of (filename, error) tuples for failed files
        duration_seconds: Total migration duration in seconds
        root_page_url: URL to the root page containing the migrated hierarchy
        ai_optimizations_attempted: Number of documents where AI optimization was attempted
        ai_optimizations_successful: Number of documents where AI optimization succeeded
        ai_optimizations_failed: Number of documents where AI optimization failed (fell back to original)
    """
    total_folders: int
    total_documents: int
    folders_created: int
    documents_processed: int
    successful_documents: int
    failed_documents: int
    failed_files: List[Tuple[str, str]] = field(default_factory=list)
    duration_seconds: float = 0.0
    root_page_url: str = ""
    ai_optimizations_attempted: int = 0
    ai_optimizations_successful: int = 0
    ai_optimizations_failed: int = 0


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
