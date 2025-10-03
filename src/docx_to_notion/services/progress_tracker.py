"""Progress tracking for migration operations."""

import logging
import time
from typing import List, Tuple
from ..models.tracking import MigrationReport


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
