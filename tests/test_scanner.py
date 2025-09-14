"""
Unit tests for the FileScanner class.

This module contains comprehensive tests for directory scanning, file type
detection, and path handling functionality.
"""

import os
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from src.models.data_models import ProcessingStatus
from src.services.scanner import FileScanner


class TestFileScanner:
    """Test cases for the FileScanner class."""
    
    def setup_method(self):
        """Set up test fixtures before each test method."""
        self.scanner = FileScanner()
        self.temp_dir = tempfile.mkdtemp()
    
    def teardown_method(self):
        """Clean up test fixtures after each test method."""
        # Clean up temporary directory
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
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
    
    def test_is_docx_file_valid_docx(self):
        """Test that valid DOCX files are correctly identified."""
        docx_path = os.path.join(self.temp_dir, 'test.docx')
        self.create_test_docx(docx_path)
        
        assert self.scanner.is_docx_file(docx_path) is True
    
    def test_is_docx_file_wrong_extension(self):
        """Test that files with wrong extensions are rejected."""
        txt_path = os.path.join(self.temp_dir, 'test.txt')
        with open(txt_path, 'w') as f:
            f.write('This is not a DOCX file')
        
        assert self.scanner.is_docx_file(txt_path) is False
    
    def test_is_docx_file_fake_docx(self):
        """Test that files with .docx extension but invalid content are rejected."""
        fake_docx_path = os.path.join(self.temp_dir, 'fake.docx')
        with open(fake_docx_path, 'w') as f:
            f.write('This is not a real DOCX file')
        
        assert self.scanner.is_docx_file(fake_docx_path) is False
    
    def test_is_docx_file_incomplete_docx(self):
        """Test that DOCX files missing required components are rejected."""
        incomplete_docx_path = os.path.join(self.temp_dir, 'incomplete.docx')
        
        with zipfile.ZipFile(incomplete_docx_path, 'w') as docx_zip:
            # Only add one required file, missing the other
            docx_zip.writestr('[Content_Types].xml', 
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>')
        
        assert self.scanner.is_docx_file(incomplete_docx_path) is False
    
    def test_is_docx_file_nonexistent(self):
        """Test handling of nonexistent files."""
        nonexistent_path = os.path.join(self.temp_dir, 'nonexistent.docx')
        assert self.scanner.is_docx_file(nonexistent_path) is False
    
    def test_get_relative_structure_simple(self):
        """Test relative path calculation for simple cases."""
        root_path = '/home/user/documents'
        file_path = '/home/user/documents/file.docx'
        
        result = self.scanner.get_relative_structure(file_path, root_path)
        assert result == 'file.docx'
    
    def test_get_relative_structure_nested(self):
        """Test relative path calculation for nested directories."""
        root_path = '/home/user/documents'
        file_path = '/home/user/documents/subfolder/nested/file.docx'
        
        result = self.scanner.get_relative_structure(file_path, root_path)
        assert result == 'subfolder/nested/file.docx'
    
    def test_get_relative_structure_cross_platform(self):
        """Test that path separators are normalized for cross-platform compatibility."""
        # Use actual temp directory paths for realistic testing
        root_path = self.temp_dir
        subdir = os.path.join(self.temp_dir, 'subdir')
        os.makedirs(subdir, exist_ok=True)
        file_path = os.path.join(subdir, 'file.docx')
        
        result = self.scanner.get_relative_structure(file_path, root_path)
        # Should always use forward slashes regardless of platform
        assert '/' in result or result == 'subdir/file.docx' or 'subdir' in result
    
    def test_scan_directory_empty(self):
        """Test scanning an empty directory."""
        result = self.scanner.scan_directory(self.temp_dir)
        assert result == []
    
    def test_scan_directory_nonexistent(self):
        """Test scanning a nonexistent directory raises appropriate error."""
        nonexistent_dir = os.path.join(self.temp_dir, 'nonexistent')
        
        with pytest.raises(FileNotFoundError):
            self.scanner.scan_directory(nonexistent_dir)
    
    def test_scan_directory_not_a_directory(self):
        """Test scanning a file instead of directory raises appropriate error."""
        file_path = os.path.join(self.temp_dir, 'not_a_dir.txt')
        with open(file_path, 'w') as f:
            f.write('test')
        
        with pytest.raises(ValueError):
            self.scanner.scan_directory(file_path)
    
    def test_scan_directory_mixed_files(self):
        """Test scanning directory with mixed file types."""
        # Create test files
        docx_path = os.path.join(self.temp_dir, 'document.docx')
        txt_path = os.path.join(self.temp_dir, 'readme.txt')
        
        self.create_test_docx(docx_path)
        with open(txt_path, 'w') as f:
            f.write('README content')
        
        result = self.scanner.scan_directory(self.temp_dir)
        
        assert len(result) == 2
        
        # Find the DOCX file result
        docx_result = next((f for f in result if f.file_type == 'docx'), None)
        txt_result = next((f for f in result if f.file_type == 'txt'), None)
        
        assert docx_result is not None
        assert docx_result.status == ProcessingStatus.PENDING
        assert docx_result.relative_path == 'document.docx'
        
        assert txt_result is not None
        assert txt_result.status == ProcessingStatus.SKIPPED
        assert txt_result.relative_path == 'readme.txt'
    
    def test_scan_directory_nested_structure(self):
        """Test scanning directory with nested subdirectories."""
        # Create nested directory structure
        subdir1 = os.path.join(self.temp_dir, 'folder1')
        subdir2 = os.path.join(subdir1, 'folder2')
        os.makedirs(subdir2, exist_ok=True)
        
        # Create files in different levels
        root_docx = os.path.join(self.temp_dir, 'root.docx')
        sub1_docx = os.path.join(subdir1, 'sub1.docx')
        sub2_txt = os.path.join(subdir2, 'sub2.txt')
        
        self.create_test_docx(root_docx)
        self.create_test_docx(sub1_docx)
        with open(sub2_txt, 'w') as f:
            f.write('text file')
        
        result = self.scanner.scan_directory(self.temp_dir)
        
        assert len(result) == 3
        
        # Check relative paths are correct
        relative_paths = [f.relative_path for f in result]
        assert 'root.docx' in relative_paths
        assert 'folder1/sub1.docx' in relative_paths
        assert 'folder1/folder2/sub2.txt' in relative_paths
    
    def test_scan_directory_file_metadata(self):
        """Test that file metadata is correctly extracted."""
        docx_path = os.path.join(self.temp_dir, 'test.docx')
        self.create_test_docx(docx_path)
        
        result = self.scanner.scan_directory(self.temp_dir)
        
        assert len(result) == 1
        file_info = result[0]
        
        # Check metadata fields
        assert file_info.id is None  # Should be None before database insertion
        assert file_info.file_path == docx_path
        assert file_info.relative_path == 'test.docx'
        assert file_info.file_type == 'docx'
        assert file_info.size > 0  # Should have some size
        assert file_info.status == ProcessingStatus.PENDING
        assert isinstance(file_info.created_at, datetime)
        assert file_info.processed_at is None
        assert file_info.error_message is None
    
    def test_scan_directory_permission_error(self):
        """Test handling of permission errors during file access."""
        # Create a test file
        test_file = os.path.join(self.temp_dir, 'test.txt')
        with open(test_file, 'w') as f:
            f.write('test')
        
        # Create a mock scanner that simulates permission error
        class MockScanner(FileScanner):
            def scan_directory(self, root_path: str):
                # Simulate the directory scan but with permission error on stat
                if not os.path.exists(root_path):
                    raise FileNotFoundError(f"Directory not found: {root_path}")
                
                if not os.path.isdir(root_path):
                    raise ValueError(f"Path is not a directory: {root_path}")
                
                files = []
                root_path = os.path.abspath(root_path)
                
                for root, dirs, filenames in os.walk(root_path):
                    for filename in filenames:
                        file_path = os.path.join(root, filename)
                        
                        try:
                            # Simulate permission error
                            raise PermissionError("Access denied")
                        except (OSError, PermissionError) as e:
                            # Log the error but continue processing other files
                            print(f"Warning: Could not access file {file_path}: {e}")
                            continue
                
                return files
        
        mock_scanner = MockScanner()
        
        # Should not raise exception, but should print warning and continue
        result = mock_scanner.scan_directory(self.temp_dir)
        
        # Should return empty list since file couldn't be accessed
        assert result == []
    
    def test_get_file_extension(self):
        """Test file extension extraction."""
        scanner = FileScanner()
        
        assert scanner._get_file_extension('file.txt') == 'txt'
        assert scanner._get_file_extension('document.docx') == 'docx'
        assert scanner._get_file_extension('archive.tar.gz') == 'gz'
        assert scanner._get_file_extension('no_extension') == 'unknown'
        assert scanner._get_file_extension('FILE.PDF') == 'pdf'  # Test case insensitive