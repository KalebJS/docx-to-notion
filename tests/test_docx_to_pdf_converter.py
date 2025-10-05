"""Unit tests for DocxToPdfConverter service."""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from docx_to_notion.services.docx_to_pdf_converter import DocxToPdfConverter


@pytest.fixture
def converter():
    """Create a DocxToPdfConverter instance."""
    return DocxToPdfConverter()


@pytest.fixture
def temp_docx_file():
    """Create a temporary DOCX file for testing."""
    with tempfile.NamedTemporaryFile(mode='wb', suffix='.docx', delete=False) as f:
        # Write minimal DOCX file signature (ZIP format)
        f.write(b'PK\x03\x04')
        temp_path = f.name
    
    yield temp_path
    
    # Cleanup
    if os.path.exists(temp_path):
        os.remove(temp_path)


@pytest.fixture
def temp_pdf_file():
    """Create a temporary PDF file for cleanup testing."""
    with tempfile.NamedTemporaryFile(mode='wb', suffix='.pdf', delete=False) as f:
        # Write minimal PDF file signature
        f.write(b'%PDF-1.4')
        temp_path = f.name
    
    yield temp_path
    
    # Cleanup (in case test doesn't clean it up)
    if os.path.exists(temp_path):
        os.remove(temp_path)


class TestDocxToPdfConverterInit:
    """Tests for DocxToPdfConverter initialization."""
    
    def test_init_creates_instance(self):
        """Test that converter can be initialized."""
        converter = DocxToPdfConverter()
        assert converter is not None
        assert isinstance(converter, DocxToPdfConverter)


class TestDocxToPdfConverterConvert:
    """Tests for DocxToPdfConverter.convert() method."""
    
    def test_convert_missing_docx_file_returns_none(self, converter):
        """Test handling of missing DOCX file (should return None)."""
        non_existent_path = "/path/to/nonexistent/file.docx"
        
        result = converter.convert(non_existent_path)
        
        assert result is None
    
    def test_convert_with_docx2pdf_not_installed_returns_none(self, converter, temp_docx_file):
        """Test handling when docx2pdf library is not installed."""
        # Patch the import to simulate missing library
        with patch('builtins.__import__', side_effect=ImportError("No module named 'docx2pdf'")):
            result = converter.convert(temp_docx_file)
            
            # Should return None when library is missing
            assert result is None
    
    @patch('docx2pdf.convert')
    def test_convert_successful_conversion(self, mock_convert, converter, temp_docx_file):
        """Test successful DOCX to PDF conversion."""
        # Create a temporary PDF file that will be "created" by the conversion
        temp_dir = tempfile.gettempdir()
        docx_filename = Path(temp_docx_file).stem
        expected_pdf_path = os.path.join(temp_dir, f"{docx_filename}_{os.getpid()}.pdf")
        
        # Mock the convert function to create the PDF file
        def create_pdf(docx_path, pdf_path):
            with open(pdf_path, 'wb') as f:
                f.write(b'%PDF-1.4')
        
        mock_convert.side_effect = create_pdf
        
        try:
            result = converter.convert(temp_docx_file)
            
            # Should return the PDF path
            assert result is not None
            assert result == expected_pdf_path
            assert os.path.exists(result)
            
            # Verify convert was called with correct arguments
            mock_convert.assert_called_once_with(temp_docx_file, expected_pdf_path)
        finally:
            # Cleanup the created PDF
            if os.path.exists(expected_pdf_path):
                os.remove(expected_pdf_path)
    
    @patch('docx2pdf.convert')
    def test_convert_pdf_not_created_returns_none(self, mock_convert, converter, temp_docx_file):
        """Test handling when PDF file is not created after conversion."""
        # Mock convert to succeed but not create the file
        mock_convert.return_value = None
        
        result = converter.convert(temp_docx_file)
        
        # Should return None when PDF is not created
        assert result is None
    
    @patch('docx2pdf.convert')
    def test_convert_corrupted_docx_file_returns_none(self, mock_convert, converter, temp_docx_file):
        """Test handling of corrupted DOCX file (should return None)."""
        # Mock convert to raise an exception (simulating corrupted file)
        mock_convert.side_effect = Exception("Corrupted DOCX file")
        
        result = converter.convert(temp_docx_file)
        
        # Should return None on conversion failure
        assert result is None
    
    @patch('docx2pdf.convert')
    def test_convert_handles_conversion_exception(self, mock_convert, converter, temp_docx_file):
        """Test that exceptions during conversion are handled gracefully."""
        # Mock convert to raise various exceptions
        mock_convert.side_effect = RuntimeError("Conversion failed")
        
        result = converter.convert(temp_docx_file)
        
        # Should return None and not propagate exception
        assert result is None


class TestDocxToPdfConverterCleanup:
    """Tests for DocxToPdfConverter.cleanup() method."""
    
    def test_cleanup_removes_existing_pdf(self, converter, temp_pdf_file):
        """Test cleanup method removes temporary PDF files."""
        # Verify file exists before cleanup
        assert os.path.exists(temp_pdf_file)
        
        # Cleanup the file
        converter.cleanup(temp_pdf_file)
        
        # Verify file was removed
        assert not os.path.exists(temp_pdf_file)
    
    def test_cleanup_nonexistent_file_does_not_raise(self, converter):
        """Test cleanup with non-existent file does not raise exception."""
        non_existent_path = "/path/to/nonexistent/file.pdf"
        
        # Should not raise exception
        converter.cleanup(non_existent_path)
    
    def test_cleanup_with_none_path_does_not_raise(self, converter):
        """Test cleanup with None path does not raise exception."""
        # Should not raise exception
        converter.cleanup(None)
    
    def test_cleanup_with_empty_string_does_not_raise(self, converter):
        """Test cleanup with empty string does not raise exception."""
        # Should not raise exception
        converter.cleanup("")
    
    def test_cleanup_handles_permission_error(self, converter, temp_pdf_file):
        """Test cleanup handles permission errors gracefully."""
        with patch('os.remove', side_effect=PermissionError("Permission denied")):
            # Should not raise exception
            converter.cleanup(temp_pdf_file)
            
            # File should still exist since removal failed
            assert os.path.exists(temp_pdf_file)


class TestDocxToPdfConverterIntegration:
    """Integration tests for DocxToPdfConverter."""
    
    @patch('docx2pdf.convert')
    def test_convert_and_cleanup_workflow(self, mock_convert, converter, temp_docx_file):
        """Test complete workflow: convert and cleanup."""
        # Setup: Mock conversion to create PDF
        temp_dir = tempfile.gettempdir()
        docx_filename = Path(temp_docx_file).stem
        pdf_path = os.path.join(temp_dir, f"{docx_filename}_{os.getpid()}.pdf")
        
        def create_pdf(docx_path, pdf_path):
            with open(pdf_path, 'wb') as f:
                f.write(b'%PDF-1.4')
        
        mock_convert.side_effect = create_pdf
        
        try:
            # Convert
            result = converter.convert(temp_docx_file)
            assert result is not None
            assert os.path.exists(result)
            
            # Cleanup
            converter.cleanup(result)
            assert not os.path.exists(result)
        finally:
            # Ensure cleanup even if test fails
            if os.path.exists(pdf_path):
                os.remove(pdf_path)
    
    @patch('docx2pdf.convert')
    def test_cleanup_after_failed_conversion(self, mock_convert, converter, temp_docx_file):
        """Test cleanup can be called even after failed conversion."""
        # Mock conversion to fail
        mock_convert.side_effect = Exception("Conversion failed")
        
        # Convert (should return None)
        result = converter.convert(temp_docx_file)
        assert result is None
        
        # Cleanup should handle None gracefully
        converter.cleanup(result)
