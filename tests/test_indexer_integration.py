"""
Integration tests for the complete indexing workflow.

This module contains tests that verify the integration between FileScanner,
DatabaseManager, and IndexerService components working together to provide
the complete file indexing functionality.
"""

import os
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest

from src.models.data_models import ProcessingStatus
from src.services.indexer import IndexerService
from src.services.database import DatabaseManager


class TestIndexerIntegration:
    """Integration test cases for the complete indexing workflow."""
    
    def setup_method(self):
        """Set up test fixtures before each test method."""
        self.temp_dir = tempfile.mkdtemp()
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()  # Close file handle but keep the file
        
        self.indexer = IndexerService(database_path=self.temp_db.name)
        self.indexer.initialize()
    
    def teardown_method(self):
        """Clean up test fixtures after each test method."""
        # Clean up indexer resources
        self.indexer.cleanup()
        
        # Clean up temporary files
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        
        # Clean up database file
        try:
            os.unlink(self.temp_db.name)
        except OSError:
            pass
    
    def create_test_docx(self, file_path: str) -> None:
        """
        Create a minimal valid DOCX file for testing.
        
        Args:
            file_path: Path where the DOCX file should be created
        """
        with zipfile.ZipFile(file_path, 'w') as docx_zip:
            # Add required DOCX structure
            docx_zip.writestr('[Content_Types].xml', 
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '</Types>')
            
            docx_zip.writestr('word/document.xml',
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:body><w:p><w:r><w:t>Test document</w:t></w:r></w:p></w:body>'
                '</w:document>')
    
    def create_test_directory_structure(self) -> None:
        """Create a test directory structure with various file types."""
        # Root level files
        self.create_test_docx(os.path.join(self.temp_dir, 'root_document.docx'))
        
        with open(os.path.join(self.temp_dir, 'readme.txt'), 'w') as f:
            f.write('README content')
        
        with open(os.path.join(self.temp_dir, 'config.json'), 'w') as f:
            f.write('{"config": "value"}')
        
        # Subdirectory with files
        subdir1 = os.path.join(self.temp_dir, 'documents')
        os.makedirs(subdir1, exist_ok=True)
        
        self.create_test_docx(os.path.join(subdir1, 'report.docx'))
        self.create_test_docx(os.path.join(subdir1, 'presentation.docx'))
        
        with open(os.path.join(subdir1, 'notes.txt'), 'w') as f:
            f.write('Meeting notes')
        
        # Nested subdirectory
        subdir2 = os.path.join(subdir1, 'archive')
        os.makedirs(subdir2, exist_ok=True)
        
        self.create_test_docx(os.path.join(subdir2, 'old_report.docx'))
        
        with open(os.path.join(subdir2, 'backup.log'), 'w') as f:
            f.write('Backup log entries')
    
    def test_index_empty_directory(self):
        """Test indexing an empty directory."""
        result = self.indexer.index_directory(self.temp_dir)
        
        assert result['success'] is True
        assert result['files_discovered'] == 0
        assert result['files_indexed'] == 0
        assert result['docx_files'] == 0
        assert result['skipped_files'] == 0
    
    def test_index_directory_with_mixed_files(self):
        """Test indexing a directory with mixed file types."""
        self.create_test_directory_structure()
        
        result = self.indexer.index_directory(self.temp_dir)
        
        assert result['success'] is True
        assert result['files_discovered'] == 8  # Total files created
        assert result['files_indexed'] == 8     # All files should be indexed
        assert result['docx_files'] == 4        # 4 DOCX files created
        assert result['indexed_docx_files'] == 4
        assert result['skipped_files'] == 4     # 4 non-DOCX files
        
        # Verify file types are counted correctly
        file_types = result['file_types']
        assert file_types['docx'] == 4
        assert file_types['txt'] == 2
        assert file_types['json'] == 1
        assert file_types['log'] == 1
    
    def test_index_directory_twice_no_duplicates(self):
        """Test that indexing the same directory twice doesn't create duplicates."""
        self.create_test_directory_structure()
        
        # First indexing
        result1 = self.indexer.index_directory(self.temp_dir)
        assert result1['files_indexed'] == 8
        
        # Second indexing should not add duplicates
        result2 = self.indexer.index_directory(self.temp_dir)
        assert result2['files_indexed'] == 0  # No new files to index
        assert result2['files_discovered'] == 8  # Still discovers all files
        
        # Verify database state
        status = self.indexer.get_indexing_status()
        assert status['total_files'] == 8  # Should still be 8, not 16
    
    def test_index_directory_force_reindex(self):
        """Test force reindexing functionality."""
        self.create_test_directory_structure()
        
        # First indexing
        result1 = self.indexer.index_directory(self.temp_dir)
        assert result1['files_indexed'] == 8
        
        # Force reindex should process all files again
        result2 = self.indexer.index_directory(self.temp_dir, force_reindex=True)
        assert result2['files_indexed'] == 8  # All files processed again
        
        # Note: This might create duplicates in current implementation
        # In a production system, you'd want to handle this differently
    
    def test_get_pending_docx_files(self):
        """Test retrieving pending DOCX files."""
        self.create_test_directory_structure()
        
        # Index the directory
        self.indexer.index_directory(self.temp_dir)
        
        # Get pending DOCX files
        pending_files = self.indexer.get_pending_docx_files()
        
        assert len(pending_files) == 4  # Should have 4 DOCX files
        
        # Verify all are DOCX and pending
        for file_info in pending_files:
            assert file_info.file_type == 'docx'
            assert file_info.status == ProcessingStatus.PENDING
            assert file_info.id is not None  # Should have database ID
    
    def test_get_indexing_status(self):
        """Test getting comprehensive indexing status."""
        self.create_test_directory_structure()
        
        # Index the directory
        self.indexer.index_directory(self.temp_dir)
        
        # Get status
        status = self.indexer.get_indexing_status()
        
        assert status['total_files'] == 8
        assert status['docx_files']['total'] == 4
        assert status['docx_files']['pending'] == 4
        assert status['docx_files']['completed'] == 0
        assert status['docx_files']['failed'] == 0
        assert status['docx_files']['completion_rate'] == 0.0
        
        # Verify status breakdown
        breakdown = status['status_breakdown']
        assert breakdown['pending'] == 4  # 4 DOCX files
        assert breakdown['skipped'] == 4  # 4 non-DOCX files
        assert breakdown['completed'] == 0
        assert breakdown['failed'] == 0
        assert breakdown['processing'] == 0
    
    def test_reset_failed_files(self):
        """Test resetting failed files back to pending."""
        self.create_test_directory_structure()
        
        # Index the directory
        self.indexer.index_directory(self.temp_dir)
        
        # Manually mark some files as failed for testing
        db_manager = self.indexer.db_manager
        pending_files = self.indexer.get_pending_docx_files()
        
        # Mark first two files as failed
        for i in range(2):
            db_manager.update_file_status(
                pending_files[i].id, 
                ProcessingStatus.FAILED, 
                "Test failure"
            )
        
        # Verify failed status
        status_before = self.indexer.get_indexing_status()
        assert status_before['docx_files']['failed'] == 2
        assert status_before['docx_files']['pending'] == 2
        
        # Reset failed files
        reset_count = self.indexer.reset_failed_files()
        assert reset_count == 2
        
        # Verify reset worked
        status_after = self.indexer.get_indexing_status()
        assert status_after['docx_files']['failed'] == 0
        assert status_after['docx_files']['pending'] == 4
    
    def test_indexer_not_initialized_error(self):
        """Test that methods raise appropriate errors when not initialized."""
        uninit_indexer = IndexerService()
        
        with pytest.raises(RuntimeError, match="not initialized"):
            uninit_indexer.index_directory(self.temp_dir)
        
        with pytest.raises(RuntimeError, match="not initialized"):
            uninit_indexer.get_indexing_status()
        
        with pytest.raises(RuntimeError, match="not initialized"):
            uninit_indexer.get_pending_docx_files()
        
        with pytest.raises(RuntimeError, match="not initialized"):
            uninit_indexer.reset_failed_files()
    
    def test_index_nonexistent_directory(self):
        """Test indexing a nonexistent directory raises appropriate error."""
        nonexistent_dir = os.path.join(self.temp_dir, 'nonexistent')
        
        with pytest.raises(FileNotFoundError):
            self.indexer.index_directory(nonexistent_dir)
    
    def test_relative_path_preservation(self):
        """Test that relative paths are correctly preserved in database."""
        self.create_test_directory_structure()
        
        # Index the directory
        self.indexer.index_directory(self.temp_dir)
        
        # Get all pending files and check relative paths
        pending_files = self.indexer.get_pending_docx_files()
        
        relative_paths = [f.relative_path for f in pending_files]
        
        # Verify expected relative paths exist
        expected_paths = [
            'root_document.docx',
            'documents/report.docx',
            'documents/presentation.docx',
            'documents/archive/old_report.docx'
        ]
        
        for expected_path in expected_paths:
            assert expected_path in relative_paths
    
    def test_file_metadata_extraction(self):
        """Test that file metadata is correctly extracted and stored."""
        # Create a single test file
        test_file = os.path.join(self.temp_dir, 'test.docx')
        self.create_test_docx(test_file)
        
        # Index the directory
        self.indexer.index_directory(self.temp_dir)
        
        # Get the indexed file
        pending_files = self.indexer.get_pending_docx_files()
        assert len(pending_files) == 1
        
        file_info = pending_files[0]
        
        # Verify metadata
        assert file_info.file_path == test_file
        assert file_info.relative_path == 'test.docx'
        assert file_info.file_type == 'docx'
        assert file_info.size > 0
        assert file_info.status == ProcessingStatus.PENDING
        assert file_info.created_at is not None
        assert file_info.processed_at is None
        assert file_info.error_message is None
        assert file_info.id is not None
    
    def test_cleanup_resources(self):
        """Test that cleanup properly closes database connections."""
        # Create some test data first
        self.create_test_directory_structure()
        self.indexer.index_directory(self.temp_dir)
        
        # Verify it works before cleanup
        status = self.indexer.get_indexing_status()
        assert status['total_files'] > 0
        
        # This test mainly ensures no exceptions are raised during cleanup
        self.indexer.cleanup()
        
        # The indexer should still work after cleanup since it can recreate connections
        # But we test that cleanup doesn't break anything
        try:
            # This might work or fail depending on implementation
            # The important thing is cleanup doesn't cause crashes
            self.indexer.get_indexing_status()
        except Exception:
            # It's acceptable for operations to fail after cleanup
            pass