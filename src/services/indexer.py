"""
Indexing service that integrates file scanning with database management.

This module provides the IndexerService class that coordinates between
the FileScanner and DatabaseManager to provide a complete file indexing
workflow for the DOCX to Notion migration system.
"""

import logging
from pathlib import Path
from typing import List, Dict, Any

from .scanner import FileScanner
from .database import DatabaseManager
from ..models.data_models import FileInfo, ProcessingStatus

# Configure logging
logger = logging.getLogger(__name__)


class IndexerService:
    """
    Service class that coordinates file scanning and database indexing.
    
    This class provides a high-level interface for the complete indexing
    workflow, combining directory scanning with database storage and
    providing progress tracking and error handling.
    """
    
    def __init__(self, database_path: str = "indexer.db"):
        """
        Initialize the IndexerService with required components.
        
        Args:
            database_path: Path to the SQLite database file
        """
        self.scanner = FileScanner()
        self.db_manager = DatabaseManager(database_path)
        self._initialized = False
    
    def initialize(self) -> None:
        """
        Initialize the indexing service and database connection.
        
        This method must be called before using other service methods.
        
        Raises:
            Exception: If initialization fails
        """
        try:
            self.db_manager.initialize_database()
            self._initialized = True
            logger.info("IndexerService initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize IndexerService: {e}")
            raise
    
    def index_directory(self, directory_path: str, force_reindex: bool = False) -> Dict[str, Any]:
        """
        Scan a directory and index all files in the database.
        
        This method performs the complete indexing workflow: scanning the
        directory structure, identifying files, and storing the results
        in the database with appropriate status tracking.
        
        Args:
            directory_path: Path to the directory to index
            force_reindex: If True, re-index files that already exist in database
            
        Returns:
            Dictionary containing indexing results and statistics
            
        Raises:
            RuntimeError: If service is not initialized
            FileNotFoundError: If directory doesn't exist
            Exception: If indexing fails
        """
        if not self._initialized:
            raise RuntimeError("IndexerService not initialized. Call initialize() first.")
        
        logger.info(f"Starting directory indexing: {directory_path}")
        
        try:
            # Scan directory for files
            logger.info("Scanning directory structure...")
            discovered_files = self.scanner.scan_directory(directory_path)
            
            if not discovered_files:
                logger.warning(f"No files found in directory: {directory_path}")
                return {
                    "success": True,
                    "directory_path": directory_path,
                    "files_discovered": 0,
                    "files_indexed": 0,
                    "docx_files": 0,
                    "skipped_files": 0,
                    "errors": []
                }
            
            logger.info(f"Discovered {len(discovered_files)} files")
            
            # Filter files if not force reindexing
            files_to_index = discovered_files
            if not force_reindex:
                files_to_index = self._filter_existing_files(discovered_files)
            
            # Insert files into database
            if files_to_index:
                logger.info(f"Indexing {len(files_to_index)} files...")
                self.db_manager.insert_files(files_to_index)
            else:
                logger.info("No new files to index")
            
            # Generate statistics
            stats = self._generate_indexing_stats(discovered_files, files_to_index, directory_path)
            
            logger.info(f"Indexing completed successfully. "
                       f"Indexed {stats['files_indexed']} files, "
                       f"found {stats['docx_files']} DOCX files")
            
            return stats
            
        except Exception as e:
            logger.error(f"Directory indexing failed: {e}")
            raise
    
    def get_indexing_status(self) -> Dict[str, Any]:
        """
        Get current indexing and processing status from the database.
        
        Returns:
            Dictionary containing comprehensive status information
            
        Raises:
            RuntimeError: If service is not initialized
        """
        if not self._initialized:
            raise RuntimeError("IndexerService not initialized. Call initialize() first.")
        
        try:
            return self.db_manager.get_processing_summary()
        except Exception as e:
            logger.error(f"Failed to get indexing status: {e}")
            raise
    
    def get_pending_docx_files(self) -> List[FileInfo]:
        """
        Get all DOCX files that are pending processing.
        
        Returns:
            List of FileInfo objects for pending DOCX files
            
        Raises:
            RuntimeError: If service is not initialized
        """
        if not self._initialized:
            raise RuntimeError("IndexerService not initialized. Call initialize() first.")
        
        try:
            all_pending = self.db_manager.get_files_by_status(ProcessingStatus.PENDING)
            # Filter for DOCX files only
            docx_pending = [f for f in all_pending if f.file_type == "docx"]
            logger.debug(f"Found {len(docx_pending)} pending DOCX files")
            return docx_pending
        except Exception as e:
            logger.error(f"Failed to get pending DOCX files: {e}")
            raise
    
    def reset_failed_files(self) -> int:
        """
        Reset all failed files back to pending status for retry.
        
        Returns:
            Number of files that were reset
            
        Raises:
            RuntimeError: If service is not initialized
        """
        if not self._initialized:
            raise RuntimeError("IndexerService not initialized. Call initialize() first.")
        
        try:
            # Get count of failed files before reset
            failed_files = self.db_manager.get_files_by_status(ProcessingStatus.FAILED)
            failed_count = len(failed_files)
            
            # Reset processing status
            self.db_manager.reset_processing_status()
            
            logger.info(f"Reset {failed_count} failed files to pending status")
            return failed_count
            
        except Exception as e:
            logger.error(f"Failed to reset failed files: {e}")
            raise
    
    def cleanup(self) -> None:
        """
        Clean up resources and close database connections.
        """
        try:
            if self.db_manager:
                self.db_manager.close_connection()
            logger.info("IndexerService cleanup completed")
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
    
    def _filter_existing_files(self, files: List[FileInfo]) -> List[FileInfo]:
        """
        Filter out files that already exist in the database.
        
        Args:
            files: List of FileInfo objects to filter
            
        Returns:
            List of FileInfo objects that don't exist in database
        """
        try:
            # Get all existing file paths from database
            session = self.db_manager.get_session()
            try:
                from .database import FileRecord
                existing_paths = set(
                    path[0] for path in session.query(FileRecord.file_path).all()
                )
            finally:
                session.close()
            
            # Filter out existing files
            new_files = [f for f in files if f.file_path not in existing_paths]
            
            if len(new_files) < len(files):
                logger.info(f"Filtered out {len(files) - len(new_files)} existing files")
            
            return new_files
            
        except Exception as e:
            logger.warning(f"Failed to filter existing files, proceeding with all files: {e}")
            return files
    
    def _generate_indexing_stats(self, discovered_files: List[FileInfo], 
                                indexed_files: List[FileInfo], 
                                directory_path: str) -> Dict[str, Any]:
        """
        Generate comprehensive statistics about the indexing operation.
        
        Args:
            discovered_files: All files found during scanning
            indexed_files: Files that were actually indexed
            directory_path: Path that was indexed
            
        Returns:
            Dictionary containing detailed statistics
        """
        # Count file types in discovered files
        docx_count = len([f for f in discovered_files if f.file_type == "docx"])
        skipped_count = len([f for f in discovered_files if f.status == ProcessingStatus.SKIPPED])
        
        # Count file types in indexed files
        indexed_docx = len([f for f in indexed_files if f.file_type == "docx"])
        
        return {
            "success": True,
            "directory_path": directory_path,
            "files_discovered": len(discovered_files),
            "files_indexed": len(indexed_files),
            "docx_files": docx_count,
            "indexed_docx_files": indexed_docx,
            "skipped_files": skipped_count,
            "file_types": self._count_file_types(discovered_files),
            "errors": []  # Could be extended to track specific errors
        }
    
    def _count_file_types(self, files: List[FileInfo]) -> Dict[str, int]:
        """
        Count files by type for statistics.
        
        Args:
            files: List of FileInfo objects
            
        Returns:
            Dictionary mapping file types to counts
        """
        type_counts = {}
        for file_info in files:
            file_type = file_info.file_type
            type_counts[file_type] = type_counts.get(file_type, 0) + 1
        
        return type_counts