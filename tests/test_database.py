"""
Unit tests for the DatabaseManager class.

This module contains comprehensive tests for database operations including
schema creation, file insertion, status updates, and progress reporting.
"""

import pytest
import tempfile
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from src.services.database import DatabaseManager, FileRecord, Base
from src.models.data_models import FileInfo, ProcessingStatus


class TestDatabaseManager:
    """Test suite for DatabaseManager functionality."""
    
    @pytest.fixture
    def temp_db_path(self):
        """Create a temporary database file for testing."""
        with tempfile.NamedTemporaryFile(suffix='.db', delete=True) as tmp_file:
            db_path = tmp_file.name
        # File is deleted when context exits, so it won't exist initially
        yield db_path
        # Clean up after test if it was created
        if os.path.exists(db_path):
            os.unlink(db_path)
    
    @pytest.fixture
    def db_manager(self, temp_db_path):
        """Create a DatabaseManager instance with temporary database."""
        manager = DatabaseManager(temp_db_path)
        manager.initialize_database()
        yield manager
        manager.close_connection()
    
    @pytest.fixture
    def sample_files(self) -> List[FileInfo]:
        """Create sample FileInfo objects for testing."""
        now = datetime.now(timezone.utc)
        return [
            FileInfo(
                id=None,
                file_path="/test/doc1.docx",
                relative_path="doc1.docx",
                file_type="docx",
                size=1024,
                status=ProcessingStatus.PENDING,
                created_at=now
            ),
            FileInfo(
                id=None,
                file_path="/test/subdir/doc2.docx",
                relative_path="subdir/doc2.docx",
                file_type="docx",
                size=2048,
                status=ProcessingStatus.PENDING,
                created_at=now
            ),
            FileInfo(
                id=None,
                file_path="/test/image.png",
                relative_path="image.png",
                file_type="png",
                size=512,
                status=ProcessingStatus.SKIPPED,
                created_at=now
            )
        ]
    
    def test_database_initialization(self, temp_db_path):
        """Test database initialization and schema creation."""
        manager = DatabaseManager(temp_db_path)
        
        # Database should not exist initially
        assert not os.path.exists(temp_db_path)
        
        # Initialize database
        manager.initialize_database()
        
        # Database file should be created
        assert os.path.exists(temp_db_path)
        
        # Should be able to get a session
        session = manager.get_session()
        assert session is not None
        session.close()
        
        manager.close_connection()
    
    def test_get_session_without_initialization(self):
        """Test that getting session without initialization raises error."""
        manager = DatabaseManager("test.db")
        
        with pytest.raises(RuntimeError, match="Database not initialized"):
            manager.get_session()
    
    def test_insert_files_success(self, db_manager, sample_files):
        """Test successful file insertion."""
        # Insert files
        db_manager.insert_files(sample_files)
        
        # Verify files were inserted
        session = db_manager.get_session()
        try:
            count = session.query(FileRecord).count()
            assert count == 3
            
            # Check specific file
            record = session.query(FileRecord).filter_by(
                file_path="/test/doc1.docx"
            ).first()
            assert record is not None
            assert record.file_type == "docx"
            assert record.size == 1024
            assert record.status == ProcessingStatus.PENDING
        finally:
            session.close()
    
    def test_insert_files_empty_list(self, db_manager):
        """Test inserting empty file list."""
        db_manager.insert_files([])
        
        # Should not raise error and database should be empty
        session = db_manager.get_session()
        try:
            count = session.query(FileRecord).count()
            assert count == 0
        finally:
            session.close()
    
    def test_insert_files_duplicates(self, db_manager, sample_files):
        """Test handling of duplicate file insertions."""
        # Insert files twice
        db_manager.insert_files(sample_files)
        db_manager.insert_files(sample_files)  # Should not create duplicates
        
        # Should still have only 3 records
        session = db_manager.get_session()
        try:
            count = session.query(FileRecord).count()
            assert count == 3
        finally:
            session.close()
    
    def test_get_next_unprocessed_file(self, db_manager, sample_files):
        """Test retrieving next unprocessed DOCX file."""
        # Insert files
        db_manager.insert_files(sample_files)
        
        # Get next unprocessed file
        next_file = db_manager.get_next_unprocessed_file()
        
        # Should return the first DOCX file (oldest by creation time)
        assert next_file is not None
        assert next_file.file_type == "docx"
        assert next_file.status == ProcessingStatus.PENDING
        assert next_file.file_path in ["/test/doc1.docx", "/test/subdir/doc2.docx"]
    
    def test_get_next_unprocessed_file_none_available(self, db_manager):
        """Test getting next file when none are available."""
        next_file = db_manager.get_next_unprocessed_file()
        assert next_file is None
    
    def test_update_file_status_success(self, db_manager, sample_files):
        """Test successful file status update."""
        # Insert files and get one to update
        db_manager.insert_files(sample_files)
        next_file = db_manager.get_next_unprocessed_file()
        assert next_file is not None
        
        # Update status to completed
        db_manager.update_file_status(
            next_file.id, 
            ProcessingStatus.COMPLETED
        )
        
        # Verify update
        session = db_manager.get_session()
        try:
            record = session.query(FileRecord).filter_by(id=next_file.id).first()
            assert record.status == ProcessingStatus.COMPLETED
            assert record.processed_at is not None
        finally:
            session.close()
    
    def test_update_file_status_with_error(self, db_manager, sample_files):
        """Test updating file status with error message."""
        # Insert files and get one to update
        db_manager.insert_files(sample_files)
        next_file = db_manager.get_next_unprocessed_file()
        
        error_msg = "Test error message"
        db_manager.update_file_status(
            next_file.id,
            ProcessingStatus.FAILED,
            error_msg
        )
        
        # Verify update
        session = db_manager.get_session()
        try:
            record = session.query(FileRecord).filter_by(id=next_file.id).first()
            assert record.status == ProcessingStatus.FAILED
            assert record.error_message == error_msg
            assert record.processed_at is not None
        finally:
            session.close()
    
    def test_update_file_status_invalid_id(self, db_manager):
        """Test updating status for non-existent file ID."""
        with pytest.raises(ValueError, match="File with ID 999 not found"):
            db_manager.update_file_status(999, ProcessingStatus.COMPLETED)
    
    def test_get_processing_summary(self, db_manager, sample_files):
        """Test generating processing summary."""
        # Insert files
        db_manager.insert_files(sample_files)
        
        # Update one file to completed
        next_file = db_manager.get_next_unprocessed_file()
        db_manager.update_file_status(next_file.id, ProcessingStatus.COMPLETED)
        
        # Get summary
        summary = db_manager.get_processing_summary()
        
        # Verify summary structure and content
        assert "total_files" in summary
        assert "docx_files" in summary
        assert "status_breakdown" in summary
        assert "last_updated" in summary
        
        assert summary["total_files"] == 3
        assert summary["docx_files"]["total"] == 2
        assert summary["docx_files"]["completed"] == 1
        assert summary["docx_files"]["pending"] == 1
        assert summary["status_breakdown"]["skipped"] == 1
    
    def test_get_files_by_status(self, db_manager, sample_files):
        """Test retrieving files by status."""
        # Insert files
        db_manager.insert_files(sample_files)
        
        # Get pending files
        pending_files = db_manager.get_files_by_status(ProcessingStatus.PENDING)
        assert len(pending_files) == 2  # Two DOCX files are pending
        
        # Get skipped files
        skipped_files = db_manager.get_files_by_status(ProcessingStatus.SKIPPED)
        assert len(skipped_files) == 1  # One PNG file is skipped
        
        # Get completed files (should be empty)
        completed_files = db_manager.get_files_by_status(ProcessingStatus.COMPLETED)
        assert len(completed_files) == 0
    
    def test_reset_processing_status(self, db_manager, sample_files):
        """Test resetting processing status."""
        # Insert files and update some statuses
        db_manager.insert_files(sample_files)
        
        # Update files to processing and failed
        files = db_manager.get_files_by_status(ProcessingStatus.PENDING)
        if len(files) >= 2:
            db_manager.update_file_status(files[0].id, ProcessingStatus.PROCESSING)
            db_manager.update_file_status(files[1].id, ProcessingStatus.FAILED, "Test error")
        
        # Reset processing status
        db_manager.reset_processing_status()
        
        # Verify reset
        processing_files = db_manager.get_files_by_status(ProcessingStatus.PROCESSING)
        failed_files = db_manager.get_files_by_status(ProcessingStatus.FAILED)
        pending_files = db_manager.get_files_by_status(ProcessingStatus.PENDING)
        
        assert len(processing_files) == 0
        assert len(failed_files) == 0
        assert len(pending_files) == 2  # Both DOCX files should be pending again
    
    def test_file_record_to_file_info_conversion(self, db_manager, sample_files):
        """Test conversion from FileRecord to FileInfo."""
        # Insert a file
        db_manager.insert_files([sample_files[0]])
        
        # Get the record and convert
        session = db_manager.get_session()
        try:
            record = session.query(FileRecord).first()
            file_info = record.to_file_info()
            
            # Verify conversion
            assert isinstance(file_info, FileInfo)
            assert file_info.file_path == sample_files[0].file_path
            assert file_info.file_type == sample_files[0].file_type
            assert file_info.status == sample_files[0].status
            assert file_info.id is not None  # Should have ID after insertion
        finally:
            session.close()


if __name__ == "__main__":
    pytest.main([__file__])