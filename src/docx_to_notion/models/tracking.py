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
    
    Attributes:
        folder_path: Path to the folder being processed
        page_created: Whether the folder page has been created
        database_created: Whether the embedded database has been created
        entries_added: Number of entries added to this folder's database
        notion_page_id: Notion page ID after successful creation
        database_id: Database ID of the embedded database
        error_message: Error message if processing failed
    """
    folder_path: str
    page_created: bool = False
    database_created: bool = False
    entries_added: int = 0
    notion_page_id: Optional[str] = None
    database_id: Optional[str] = None
    error_message: Optional[str] = None


@dataclass
class HierarchicalMigrationReport:
    """Enhanced migration report for hierarchical structure with detailed statistics.
    
    Tracks comprehensive metrics for hierarchical migrations including folder pages,
    embedded databases, and database entries in addition to document processing.
    
    Attributes:
        total_folders: Total number of folders in the source hierarchy
        total_documents: Total number of DOCX files to process
        folders_created: Number of folder pages successfully created
        documents_processed: Number of documents successfully converted and linked
        databases_created: Number of embedded databases created in folder pages
        database_entries_added: Total number of entries added to all databases
        successful_documents: Number of documents successfully processed
        failed_documents: Number of documents that failed processing
        failed_files: List of (filename, error) tuples for failed files
        duration_seconds: Total migration duration in seconds
        root_page_url: URL to the root page containing the migrated hierarchy
    """
    total_folders: int
    total_documents: int
    folders_created: int
    documents_processed: int
    databases_created: int
    database_entries_added: int
    successful_documents: int
    failed_documents: int
    failed_files: List[Tuple[str, str]] = field(default_factory=list)
    duration_seconds: float = 0.0
    root_page_url: str = ""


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
