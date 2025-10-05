"""Unit tests for AiMarkdownOptimizer service."""

import pytest
from unittest.mock import Mock, patch, call

from src.docx_to_notion.services.ai_markdown_optimizer import AiMarkdownOptimizer
from src.docx_to_notion.services.langchain_client import LangChainClient
from src.docx_to_notion.services.docx_to_pdf_converter import DocxToPdfConverter


@pytest.fixture
def mock_langchain_client():
    """Create a mock LangChain client."""
    return Mock(spec=LangChainClient)


@pytest.fixture
def mock_pdf_converter():
    """Create a mock PDF converter."""
    return Mock(spec=DocxToPdfConverter)


@pytest.fixture
def sample_markdown():
    """Sample markdown content for testing."""
    return "# Test Document\n\nThis is a test document with some content."


@pytest.fixture
def optimized_markdown():
    """Sample optimized markdown content."""
    return "# Test Document\n\n**This is a test document** with some *optimized* content.\n\n> Important note"


class TestAiMarkdownOptimizerInitialization:
    """Tests for AiMarkdownOptimizer initialization."""
    
    def test_initialization_with_enabled(self, mock_langchain_client, mock_pdf_converter):
        """Test optimizer initializes correctly when enabled."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        assert optimizer.langchain_client == mock_langchain_client
        assert optimizer.pdf_converter == mock_pdf_converter
        assert optimizer.enabled is True
    
    def test_initialization_with_disabled(self, mock_langchain_client, mock_pdf_converter):
        """Test optimizer initializes correctly when disabled."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=False
        )
        
        assert optimizer.enabled is False


class TestAiMarkdownOptimizerDisabled:
    """Tests for AiMarkdownOptimizer when optimization is disabled."""
    
    def test_returns_original_markdown_when_disabled(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test that original markdown is returned immediately when optimization is disabled."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=False
        )
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == sample_markdown
        # Verify no PDF conversion or AI calls were made
        mock_pdf_converter.convert.assert_not_called()
        mock_langchain_client.optimize_markdown.assert_not_called()
    
    def test_progress_callback_invoked_when_disabled(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test that progress callback is invoked with appropriate message when disabled."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=False
        )
        
        progress_callback = Mock()
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx",
            progress_callback=progress_callback
        )
        
        assert result == sample_markdown
        progress_callback.assert_called_once_with("AI optimization disabled")


class TestAiMarkdownOptimizerSuccess:
    """Tests for successful AI optimization."""
    
    def test_successful_optimization(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown, optimized_markdown
    ):
        """Test successful optimization with AI response."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        # Setup mocks
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.return_value = optimized_markdown
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == optimized_markdown
        mock_pdf_converter.convert.assert_called_once_with("/path/to/test.docx")
        mock_langchain_client.optimize_markdown.assert_called_once_with(
            markdown_content=sample_markdown,
            pdf_path="/tmp/test.pdf"
        )
        mock_pdf_converter.cleanup.assert_called_once_with("/tmp/test.pdf")
    
    def test_progress_callbacks_during_success(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown, optimized_markdown
    ):
        """Test that progress callbacks are invoked with appropriate messages during success."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        # Setup mocks
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.return_value = optimized_markdown
        
        progress_callback = Mock()
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx",
            progress_callback=progress_callback
        )
        
        assert result == optimized_markdown
        
        # Verify progress callbacks were called in order
        expected_calls = [
            call("Optimizing with AI: /path/to/test.docx"),
            call("Converting to PDF for visual analysis..."),
            call("Analyzing document with AI..."),
            call("AI optimization complete")
        ]
        assert progress_callback.call_args_list == expected_calls


class TestAiMarkdownOptimizerPdfConversionFailure:
    """Tests for PDF conversion failure scenarios."""
    
    def test_fallback_when_pdf_conversion_returns_none(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test fallback to original markdown when PDF conversion returns None."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        # PDF conversion fails
        mock_pdf_converter.convert.return_value = None
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == sample_markdown
        mock_pdf_converter.convert.assert_called_once_with("/path/to/test.docx")
        # AI should not be called
        mock_langchain_client.optimize_markdown.assert_not_called()
        # Cleanup should not be called since pdf_path is None
        mock_pdf_converter.cleanup.assert_not_called()
    
    def test_progress_callback_on_pdf_conversion_failure(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test progress callback is invoked when PDF conversion fails."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = None
        progress_callback = Mock()
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx",
            progress_callback=progress_callback
        )
        
        assert result == sample_markdown
        
        # Verify appropriate callbacks were made
        assert any("PDF conversion failed" in str(call) for call in progress_callback.call_args_list)


class TestAiMarkdownOptimizerAiApiFailure:
    """Tests for AI API failure scenarios."""
    
    def test_fallback_when_ai_api_raises_exception(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test fallback to original markdown when AI API raises exception."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.side_effect = Exception("API Error")
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == sample_markdown
        # Cleanup should still happen
        mock_pdf_converter.cleanup.assert_called_once_with("/tmp/test.pdf")
    
    def test_fallback_when_ai_api_times_out(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test fallback to original markdown when AI API times out."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.side_effect = TimeoutError("Request timed out")
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == sample_markdown
        # Cleanup should still happen
        mock_pdf_converter.cleanup.assert_called_once_with("/tmp/test.pdf")
    
    def test_fallback_when_file_not_found(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test fallback to original markdown when file is not found."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.side_effect = FileNotFoundError("File not found")
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == sample_markdown
        # Cleanup should still happen
        mock_pdf_converter.cleanup.assert_called_once_with("/tmp/test.pdf")
    
    def test_progress_callback_on_timeout(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test progress callback is invoked when AI API times out."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.side_effect = TimeoutError("Timeout")
        progress_callback = Mock()
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx",
            progress_callback=progress_callback
        )
        
        assert result == sample_markdown
        assert any("timed out" in str(call) for call in progress_callback.call_args_list)
    
    def test_progress_callback_on_generic_exception(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test progress callback is invoked when AI API raises generic exception."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.side_effect = Exception("Generic error")
        progress_callback = Mock()
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx",
            progress_callback=progress_callback
        )
        
        assert result == sample_markdown
        assert any("failed" in str(call) for call in progress_callback.call_args_list)


class TestAiMarkdownOptimizerInvalidResponse:
    """Tests for invalid AI response scenarios."""
    
    def test_fallback_when_ai_returns_empty_string(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test fallback to original markdown when AI returns empty string."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.return_value = ""
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == sample_markdown
        # Cleanup should still happen
        mock_pdf_converter.cleanup.assert_called_once_with("/tmp/test.pdf")
    
    def test_fallback_when_ai_returns_whitespace_only(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test fallback to original markdown when AI returns only whitespace."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.return_value = "   \n\n  \t  "
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == sample_markdown
        # Cleanup should still happen
        mock_pdf_converter.cleanup.assert_called_once_with("/tmp/test.pdf")
    
    def test_progress_callback_on_empty_response(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test progress callback is invoked when AI returns empty response."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.return_value = ""
        progress_callback = Mock()
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx",
            progress_callback=progress_callback
        )
        
        assert result == sample_markdown
        assert any("empty response" in str(call) for call in progress_callback.call_args_list)


class TestAiMarkdownOptimizerPdfCleanup:
    """Tests for PDF cleanup in various scenarios."""
    
    def test_pdf_cleanup_on_success(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown, optimized_markdown
    ):
        """Test PDF cleanup happens after successful optimization."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.return_value = optimized_markdown
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == optimized_markdown
        mock_pdf_converter.cleanup.assert_called_once_with("/tmp/test.pdf")
    
    def test_pdf_cleanup_on_ai_failure(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test PDF cleanup happens even when AI optimization fails."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.side_effect = Exception("API Error")
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == sample_markdown
        mock_pdf_converter.cleanup.assert_called_once_with("/tmp/test.pdf")
    
    def test_pdf_cleanup_on_timeout(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test PDF cleanup happens even when AI optimization times out."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.side_effect = TimeoutError("Timeout")
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == sample_markdown
        mock_pdf_converter.cleanup.assert_called_once_with("/tmp/test.pdf")
    
    def test_pdf_cleanup_on_empty_response(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test PDF cleanup happens when AI returns empty response."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = "/tmp/test.pdf"
        mock_langchain_client.optimize_markdown.return_value = ""
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == sample_markdown
        mock_pdf_converter.cleanup.assert_called_once_with("/tmp/test.pdf")
    
    def test_no_cleanup_when_pdf_conversion_fails(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test no cleanup is attempted when PDF conversion returns None."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=True
        )
        
        mock_pdf_converter.convert.return_value = None
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == sample_markdown
        mock_pdf_converter.cleanup.assert_not_called()
    
    def test_cleanup_not_called_when_disabled(
        self, mock_langchain_client, mock_pdf_converter, sample_markdown
    ):
        """Test cleanup is not called when optimization is disabled."""
        optimizer = AiMarkdownOptimizer(
            langchain_client=mock_langchain_client,
            pdf_converter=mock_pdf_converter,
            enabled=False
        )
        
        result = optimizer.optimize(
            markdown_content=sample_markdown,
            docx_path="/path/to/test.docx"
        )
        
        assert result == sample_markdown
        mock_pdf_converter.cleanup.assert_not_called()
