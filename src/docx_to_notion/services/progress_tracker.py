"""Progress tracking for migration operations."""

import logging
import time
from typing import List, Tuple, Dict
from ..models.tracking import MigrationReport, HierarchicalMigrationReport, FolderProcessingStatus


logger = logging.getLogger(__name__)


class ProgressTracker:
    """Tracks and reports progress during migration.
    
    This class maintains counters for successful, failed, and skipped files,
    logs progress updates, and generates a final migration report.
    """
    
    def __init__(self, total_files: int):
        """Initialize progress tracker.
        
        Args:
            total_files: Total number of files to process
        """
        self.total_files = total_files
        self.successful = 0
        self.failed = 0
        self.skipped = 0
        self.failed_files: List[Tuple[str, str]] = []
        self.start_time = time.time()
        self.processed = 0

    def update(self, file_name: str, status: str) -> None:
        """Update and log current progress.
        
        Args:
            file_name: Name of the file being processed
            status: Current status of the file
        """
        self.processed += 1
        progress_msg = f"Processing {self.processed}/{self.total_files}: {file_name} - {status}"
        print(progress_msg)
        logger.info(progress_msg)
    
    def log_success(self, file_name: str, page_url: str) -> None:
        """Log successful conversion.
        
        Args:
            file_name: Name of the successfully converted file
            page_url: URL of the created Notion page
        """
        self.successful += 1
        success_msg = f"Success: {file_name} -> {page_url}"
        print(f"✓ {success_msg}")
        logger.info(success_msg)
    
    def log_error(self, file_name: str, error: str) -> None:
        """Log conversion error.
        
        Args:
            file_name: Name of the file that failed
            error: Error message describing the failure
        """
        self.failed += 1
        self.failed_files.append((file_name, error))
        error_msg = f"Error: {file_name} - {error}"
        print(f"✗ {error_msg}")
        logger.error(f"File processing failed: {file_name}", extra={"error": error})

    def generate_report(self) -> MigrationReport:
        """Generate final migration report.
        
        Returns:
            MigrationReport with statistics and failed files list
        """
        duration = time.time() - self.start_time
        
        report = MigrationReport(
            total_files=self.total_files,
            successful=self.successful,
            failed=self.failed,
            skipped=self.skipped,
            failed_files=self.failed_files,
            duration_seconds=duration
        )
        
        return report


class HierarchicalProgressTracker:
    """Progress tracker for hierarchical migrations with external tracking only.
    
    Tracks folder and document processing with detailed logging and statistics.
    All tracking is external (logs/console) - no status tracking is stored in Notion.
    """
    
    def __init__(
        self,
        total_folders: int,
        total_documents: int,
        root_page_id: str,
        progress_callback=None,
        log_callback=None,
        statistics_callback=None
    ):
        """Initialize hierarchical progress tracker.
        
        Args:
            total_folders: Total number of folders to process
            total_documents: Total number of documents to process
            root_page_id: ID of the root page for URL generation
            progress_callback: Optional callback for progress updates (current, total, status)
            log_callback: Optional callback for log messages (message, level)
            statistics_callback: Optional callback for statistics updates (folders_current, folders_total, documents_current, documents_total, errors)
        """
        self.total_folders = total_folders
        self.total_documents = total_documents
        self.root_page_id = root_page_id
        self.progress_callback = progress_callback
        self.log_callback = log_callback
        self.statistics_callback = statistics_callback
        
        # Folder tracking
        self.folders_created = 0
        self.folder_statuses: Dict[str, FolderProcessingStatus] = {}
        
        # Document tracking
        self.documents_processed = 0
        self.successful_documents = 0
        self.failed_documents = 0
        
        # AI optimization tracking
        self.ai_optimizations_attempted = 0
        self.ai_optimizations_successful = 0
        self.ai_optimizations_failed = 0
        
        # Error tracking
        self.failed_files: List[Tuple[str, str]] = []
        
        # Timing
        self.start_time = time.time()
        
        logger.info(f"Starting hierarchical migration: {total_folders} folders, {total_documents} documents")
        self._notify_log(f"Starting migration: {total_folders} folders, {total_documents} documents", "INFO")
    
    def _notify_progress(self, status: str) -> None:
        """Notify progress callback if provided.
        
        Args:
            status: Status message
        """
        if self.progress_callback:
            total_items = self.total_folders + self.total_documents
            current_items = self.folders_created + self.documents_processed
            self.progress_callback(current_items, total_items, status)
    
    def _notify_log(self, message: str, level: str) -> None:
        """Notify log callback if provided.
        
        Args:
            message: Log message
            level: Log level (INFO, WARNING, ERROR, etc.)
        """
        if self.log_callback:
            self.log_callback(message, level)
    
    def _notify_statistics(self) -> None:
        """Notify statistics callback with current counts."""
        if self.statistics_callback:
            self.statistics_callback(
                folders_current=self.folders_created,
                folders_total=self.total_folders,
                documents_current=self.successful_documents,
                documents_total=self.total_documents,
                errors=self.failed_documents,
                ai_optimizations=self.ai_optimizations_attempted,
                ai_successes=self.ai_optimizations_successful
            )

    def log_folder_creation_start(self, folder_path: str, folder_name: str) -> None:
        """Log the start of folder page creation as database row.
        
        Args:
            folder_path: Full path to the folder
            folder_name: Name of the folder being created
        """
        self.folder_statuses[folder_path] = FolderProcessingStatus(folder_path=folder_path)
        progress_msg = f"Creating folder as database row: {folder_name}"
        print(f"📁 {progress_msg}")
        logger.info(progress_msg)
        self._notify_log(progress_msg, "INFO")
        self._notify_progress(progress_msg)

    def log_folder_page_created(self, folder_path: str, folder_name: str, page_id: str) -> None:
        """Log successful folder page creation as database row with inline database.
        
        Args:
            folder_path: Full path to the folder
            folder_name: Name of the folder
            page_id: Notion page ID of the created folder page
        """
        if folder_path in self.folder_statuses:
            self.folder_statuses[folder_path].page_created = True
            self.folder_statuses[folder_path].notion_page_id = page_id
        
        self.folders_created += 1
        success_msg = f"Folder created as database row: {folder_name}"
        print(f"✓ {success_msg}")
        logger.info(f"{success_msg} (Page: {page_id})")
        self._notify_log(success_msg, "INFO")
        self._notify_progress(success_msg)
        self._notify_statistics()

    def log_document_processing_start(self, document_name: str) -> None:
        """Log the start of document processing as database row.
        
        Args:
            document_name: Name of the document being processed
        """
        progress_msg = f"Creating document as database row: {document_name}"
        print(f"📄 {progress_msg}")
        logger.info(progress_msg)
        self._notify_log(progress_msg, "INFO")
        self._notify_progress(progress_msg)
    
    def log_ai_optimization_start(self, document_name: str) -> None:
        """Log the start of AI optimization for a document.
        
        Args:
            document_name: Name of the document being optimized
        """
        self.ai_optimizations_attempted += 1
        progress_msg = f"Optimizing with AI: {document_name}"
        logger.info(progress_msg)
        self._notify_log(progress_msg, "INFO")
        self._notify_progress(progress_msg)
    
    def log_ai_optimization_success(self, document_name: str) -> None:
        """Log successful AI optimization for a document.
        
        Args:
            document_name: Name of the document that was optimized
        """
        self.ai_optimizations_successful += 1
        progress_msg = f"AI optimization complete: {document_name}"
        logger.info(progress_msg)
        self._notify_log(progress_msg, "INFO")
        self._notify_statistics()
    
    def log_ai_optimization_fallback(self, document_name: str, reason: str) -> None:
        """Log AI optimization fallback (using original markdown).
        
        Args:
            document_name: Name of the document
            reason: Reason for fallback
        """
        self.ai_optimizations_failed += 1
        warning_msg = f"AI optimization fallback for {document_name}: {reason}"
        logger.warning(warning_msg)
        self._notify_log(warning_msg, "WARNING")
        self._notify_statistics()

    def log_document_success(self, document_name: str, page_id: str) -> None:
        """Log successful document processing as database row.
        
        Args:
            document_name: Name of the successfully processed document
            page_id: Notion page ID of the created document page
        """
        self.documents_processed += 1
        self.successful_documents += 1
        
        page_url = f"https://notion.so/{page_id.replace('-', '')}"
        success_msg = f"Document created as database row: {document_name}"
        print(f"✓ {success_msg} -> {page_url}")
        logger.info(f"{success_msg} -> {page_url}")
        self._notify_log(success_msg, "INFO")
        self._notify_progress(success_msg)
        self._notify_statistics()

    def log_document_error(self, document_name: str, error: str) -> None:
        """Log document processing error (no database row created).
        
        Failed documents are logged but do not create Notion entries.
        
        Args:
            document_name: Name of the document that failed
            error: Error message describing the failure
        """
        self.documents_processed += 1
        self.failed_documents += 1
        self.failed_files.append((document_name, error))
        
        error_msg = f"Document failed (no database row created): {document_name} - {error}"
        print(f"✗ {error_msg}")
        logger.error(f"Document processing failed: {document_name}", extra={"error": error})
        self._notify_log(error_msg, "ERROR")
        self._notify_progress(f"Failed: {document_name}")
        self._notify_statistics()

    def log_folder_error(self, folder_path: str, folder_name: str, error: str) -> None:
        """Log folder processing error.
        
        Args:
            folder_path: Full path to the folder
            folder_name: Name of the folder that failed
            error: Error message describing the failure
        """
        if folder_path in self.folder_statuses:
            self.folder_statuses[folder_path].error_message = error
        
        self.failed_files.append((folder_name, error))
        error_msg = f"Folder failed: {folder_name} - {error}"
        print(f"✗ {error_msg}")
        logger.error(f"Folder processing failed: {folder_name}", extra={"error": error})

    def log_progress_summary(self) -> None:
        """Log current progress summary."""
        folder_progress = f"{self.folders_created}/{self.total_folders} folders"
        document_progress = f"{self.successful_documents}/{self.total_documents} documents"
        failed_progress = f"{self.failed_documents} failed" if self.failed_documents > 0 else ""
        
        summary_parts = [folder_progress, document_progress]
        if failed_progress:
            summary_parts.append(failed_progress)
        
        summary_msg = f"Progress: {', '.join(summary_parts)}"
        print(f"📊 {summary_msg}")
        logger.info(summary_msg)

    def generate_hierarchical_report(self) -> HierarchicalMigrationReport:
        """Generate hierarchical migration report with external tracking only.
        
        Returns:
            HierarchicalMigrationReport with statistics (no Notion-stored status)
        """
        duration = time.time() - self.start_time
        root_page_url = f"https://notion.so/{self.root_page_id.replace('-', '')}"
        
        report = HierarchicalMigrationReport(
            total_folders=self.total_folders,
            total_documents=self.total_documents,
            folders_created=self.folders_created,
            documents_processed=self.documents_processed,
            successful_documents=self.successful_documents,
            failed_documents=self.failed_documents,
            failed_files=self.failed_files,
            duration_seconds=duration,
            root_page_url=root_page_url,
            ai_optimizations_attempted=self.ai_optimizations_attempted,
            ai_optimizations_successful=self.ai_optimizations_successful,
            ai_optimizations_failed=self.ai_optimizations_failed
        )
        
        return report
