"""Unit tests for LangChainClient service."""

import base64
import pytest
from unittest.mock import Mock, patch

from langchain_core.messages import HumanMessage, AIMessage
from langchain_openai import ChatOpenAI

from docx_to_notion.services.langchain_client import LangChainClient


class TestLangChainClientInitialization:
    """Tests for LangChainClient initialization."""

    def test_initialization_with_valid_api_key(self):
        """Test client initialization with valid API key."""
        api_key = "test-api-key-123"
        model = "google/gemini-2.5-flash-preview-09-2025"
        timeout = 30

        with patch("docx_to_notion.services.langchain_client.ChatOpenAI") as mock_chat:
            client = LangChainClient(api_key=api_key, model=model, timeout=timeout)

            assert client.api_key == api_key
            assert client.model == model
            assert client.timeout == timeout
            
            # Verify ChatOpenAI was initialized with correct parameters
            mock_chat.assert_called_once_with(
                model=model,
                openai_api_key=api_key,
                openai_api_base="https://openrouter.ai/api/v1",
                timeout=timeout,
                max_retries=2
            )

    def test_initialization_with_custom_model_and_timeout(self):
        """Test client initialization with custom model and timeout."""
        api_key = "test-api-key-456"
        custom_model = "google/gemini-pro"
        custom_timeout = 60

        with patch("docx_to_notion.services.langchain_client.ChatOpenAI"):
            client = LangChainClient(
                api_key=api_key,
                model=custom_model,
                timeout=custom_timeout
            )

            assert client.model == custom_model
            assert client.timeout == custom_timeout

    def test_initialization_with_missing_api_key(self):
        """Test client initialization with missing API key raises ValueError."""
        with pytest.raises(ValueError, match="OpenRouter API key is required"):
            _ = LangChainClient(api_key="")

    def test_initialization_with_none_api_key(self):
        """Test client initialization with None API key raises ValueError."""
        with pytest.raises(ValueError, match="OpenRouter API key is required"):
            _ = LangChainClient(api_key=None)  # type: ignore

    def test_initialization_with_whitespace_api_key(self):
        """Test client initialization with whitespace-only API key raises ValueError."""
        with pytest.raises(ValueError, match="OpenRouter API key is required"):
            _ = LangChainClient(api_key="   ")


class TestLangChainClientOptimizeMarkdown:
    """Tests for LangChainClient.optimize_markdown method."""

    @pytest.fixture
    def mock_client(self):
        """Create a LangChainClient with mocked ChatOpenAI."""
        with patch("docx_to_notion.services.langchain_client.ChatOpenAI"):
            client = LangChainClient(api_key="test-key")
            client.client = Mock(spec=ChatOpenAI)
            return client

    @pytest.fixture
    def sample_markdown(self):
        """Sample markdown content for testing."""
        return "# Test Document\n\nThis is a test document with **bold** text."

    @pytest.fixture
    def sample_pdf_content(self):
        """Sample PDF content as bytes."""
        return b"%PDF-1.4\ntest pdf content"

    def test_successful_markdown_optimization(self, mock_client, sample_markdown, sample_pdf_content, tmp_path):
        """Test successful markdown optimization with mocked API response."""
        # Create temporary PDF file
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(sample_pdf_content)

        # Mock API response
        optimized_content = "# Optimized Document\n\nThis is **optimized** content."
        mock_response = AIMessage(content=optimized_content)
        mock_client.client.invoke.return_value = mock_response

        # Call optimize_markdown
        result = mock_client.optimize_markdown(sample_markdown, str(pdf_path))

        # Verify result
        assert result == optimized_content
        
        # Verify API was called
        mock_client.client.invoke.assert_called_once()
        
        # Verify the message structure
        call_args = mock_client.client.invoke.call_args[0][0]
        assert len(call_args) == 1
        assert isinstance(call_args[0], HumanMessage)

    def test_multimodal_message_construction(self, mock_client, sample_markdown, sample_pdf_content, tmp_path):
        """Test multimodal message construction with text and base64-encoded PDF."""
        # Create temporary PDF file
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(sample_pdf_content)

        # Mock API response
        mock_response = AIMessage(content="optimized")
        mock_client.client.invoke.return_value = mock_response

        # Call optimize_markdown
        mock_client.optimize_markdown(sample_markdown, str(pdf_path))

        # Get the message that was sent
        call_args = mock_client.client.invoke.call_args[0][0]
        message = call_args[0]

        # Verify message structure
        assert isinstance(message, HumanMessage)
        assert isinstance(message.content, list)
        assert len(message.content) == 2

        # Verify text content
        text_part = message.content[0]
        assert text_part["type"] == "text"
        assert LangChainClient.SYSTEM_PROMPT in text_part["text"]
        assert sample_markdown in text_part["text"]

        # Verify image content
        image_part = message.content[1]
        assert image_part["type"] == "image_url"
        assert "image_url" in image_part
        assert "url" in image_part["image_url"]
        
        # Verify base64 encoding
        expected_base64 = base64.b64encode(sample_pdf_content).decode("utf-8")
        expected_url = f"data:application/pdf;base64,{expected_base64}"
        assert image_part["image_url"]["url"] == expected_url

    def test_pdf_file_not_found(self, mock_client, sample_markdown):
        """Test handling of missing PDF file."""
        non_existent_path = "/path/to/nonexistent.pdf"

        with pytest.raises(FileNotFoundError, match="PDF file not found"):
            mock_client.optimize_markdown(sample_markdown, non_existent_path)

    def test_timeout_handling(self, mock_client, sample_markdown, sample_pdf_content, tmp_path):
        """Test timeout handling raises TimeoutError."""
        # Create temporary PDF file
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(sample_pdf_content)

        # Mock timeout error
        mock_client.client.invoke.side_effect = TimeoutError("Request timed out")

        with pytest.raises(TimeoutError):
            mock_client.optimize_markdown(sample_markdown, str(pdf_path))

    def test_api_error_handling(self, mock_client, sample_markdown, sample_pdf_content, tmp_path):
        """Test API error handling."""
        # Create temporary PDF file
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(sample_pdf_content)

        # Mock API error
        mock_client.client.invoke.side_effect = Exception("API Error: Invalid request")

        with pytest.raises(Exception, match="API Error"):
            mock_client.optimize_markdown(sample_markdown, str(pdf_path))

    def test_pdf_read_error_handling(self, mock_client, sample_markdown, tmp_path):
        """Test handling of PDF read errors."""
        # Create a PDF path that exists but can't be read
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"test")

        # Mock file read to raise an error
        with patch("builtins.open", side_effect=IOError("Permission denied")):
            with pytest.raises(IOError, match="Permission denied"):
                mock_client.optimize_markdown(sample_markdown, str(pdf_path))

    def test_empty_markdown_content(self, mock_client, sample_pdf_content, tmp_path):
        """Test optimization with empty markdown content."""
        # Create temporary PDF file
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(sample_pdf_content)

        # Mock API response
        mock_response = AIMessage(content="")
        mock_client.client.invoke.return_value = mock_response

        result = mock_client.optimize_markdown("", str(pdf_path))

        # Should return empty string (stripped)
        assert result == ""

    def test_response_content_stripping(self, mock_client, sample_markdown, sample_pdf_content, tmp_path):
        """Test that response content is stripped of whitespace."""
        # Create temporary PDF file
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(sample_pdf_content)

        # Mock API response with extra whitespace
        mock_response = AIMessage(content="  \n\nOptimized content\n\n  ")
        mock_client.client.invoke.return_value = mock_response

        result = mock_client.optimize_markdown(sample_markdown, str(pdf_path))

        assert result == "Optimized content"

    def test_large_pdf_handling(self, mock_client, sample_markdown, tmp_path):
        """Test handling of large PDF files."""
        # Create a larger PDF file (1MB)
        pdf_path = tmp_path / "large.pdf"
        large_content = b"%PDF-1.4\n" + b"x" * (1024 * 1024)
        pdf_path.write_bytes(large_content)

        # Mock API response
        mock_response = AIMessage(content="optimized")
        mock_client.client.invoke.return_value = mock_response

        result = mock_client.optimize_markdown(sample_markdown, str(pdf_path))

        # Verify it processes successfully
        assert result == "optimized"
        
        # Verify base64 encoding happened
        call_args = mock_client.client.invoke.call_args[0][0]
        message = call_args[0]
        image_part = message.content[1]
        
        # Base64 encoded size should be larger than original
        base64_data = image_part["image_url"]["url"].split(",")[1]
        assert len(base64_data) > len(large_content)


class TestLangChainClientSystemPrompt:
    """Tests for system prompt configuration."""

    def test_system_prompt_includes_notion_instructions(self):
        """Test that system prompt includes Notion-specific instructions."""
        prompt = LangChainClient.SYSTEM_PROMPT
        
        assert "Notion" in prompt
        assert "markdown" in prompt
        assert "heading levels" in prompt
        assert "formatting" in prompt
        assert "Return ONLY the optimized markdown" in prompt

    def test_system_prompt_included_in_message(self, tmp_path):
        """Test that system prompt is included in the API message."""
        with patch("docx_to_notion.services.langchain_client.ChatOpenAI"):
            client = LangChainClient(api_key="test-key")
            client.client = Mock(spec=ChatOpenAI)
            
            # Create temporary PDF
            pdf_path = tmp_path / "test.pdf"
            pdf_path.write_bytes(b"%PDF-1.4\ntest")
            
            # Mock response
            mock_response = AIMessage(content="optimized")
            client.client.invoke.return_value = mock_response
            
            # Call optimize
            client.optimize_markdown("# Test", str(pdf_path))
            
            # Verify system prompt is in the message
            call_args = client.client.invoke.call_args[0][0]
            message = call_args[0]
            text_content = message.content[0]["text"]
            
            assert LangChainClient.SYSTEM_PROMPT in text_content
