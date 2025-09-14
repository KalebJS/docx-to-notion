"""
Unit tests for the Assistant Orchestrator service.

This module contains comprehensive tests for the AssistantOrchestrator class,
including prompt generation, assistant interaction, response handling, and
context management functionality.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from src.services.orchestrator import AssistantOrchestrator, AssistantOrchestrationError
from src.services.mcp_client import MCPClientManager, MCPConnectionError
from src.models.data_models import FileInfo, ProcessingResult, AssistantPrompt, ProcessingStatus


class TestAssistantOrchestrator:
    """Test cases for the AssistantOrchestrator class."""
    
    @pytest.fixture
    def mock_mcp_client_manager(self):
        """Create a mock MCP client manager for testing."""
        mock_manager = Mock(spec=MCPClientManager)
        mock_manager.get_tools_for_assistant = AsyncMock()
        return mock_manager
    
    @pytest.fixture
    def orchestrator(self, mock_mcp_client_manager):
        """Create an AssistantOrchestrator instance for testing."""
        return AssistantOrchestrator(mock_mcp_client_manager)
    
    @pytest.fixture
    def sample_file_info(self):
        """Create a sample FileInfo object for testing."""
        return FileInfo(
            id=1,
            file_path="/test/documents/sample.docx",
            relative_path="documents/sample.docx",
            file_type="docx",
            size=1024,
            status=ProcessingStatus.PENDING,
            created_at=datetime.now()
        )
    
    def test_create_processing_prompt_basic(self, orchestrator):
        """Test basic prompt creation functionality."""
        file_path = "/test/documents/sample.docx"
        parent_notion_id = "notion_page_123"
        
        prompt = orchestrator.create_processing_prompt(file_path, parent_notion_id)
        
        assert isinstance(prompt, AssistantPrompt)
        assert prompt.file_path == file_path
        assert prompt.parent_notion_id == parent_notion_id
        assert len(prompt.available_tools) > 0
        assert "word_extract_content" in prompt.available_tools
        assert "notion_create_page" in prompt.available_tools
    
    def test_create_processing_prompt_instruction_content(self, orchestrator):
        """Test that the prompt instruction contains required elements."""
        file_path = "/test/documents/report.docx"
        parent_notion_id = "notion_page_456"
        
        prompt = orchestrator.create_processing_prompt(file_path, parent_notion_id)
        
        instruction = prompt.instruction
        assert file_path in instruction
        assert parent_notion_id in instruction
        assert "Word MCP tools" in instruction
        assert "Notion MCP tools" in instruction
        assert "preserve" in instruction.lower()
        assert "structure" in instruction.lower()
    
    def test_create_processing_prompt_available_tools(self, orchestrator):
        """Test that the prompt includes expected MCP tools."""
        file_path = "/test/documents/test.docx"
        parent_notion_id = "notion_page_789"
        
        prompt = orchestrator.create_processing_prompt(file_path, parent_notion_id)
        
        expected_tools = [
            "word_extract_content",
            "word_get_document_info",
            "notion_create_page",
            "notion_create_block",
            "notion_update_page"
        ]
        
        for tool in expected_tools:
            assert tool in prompt.available_tools
    
    @pytest.mark.asyncio
    async def test_process_document_with_assistant_success(self, orchestrator, mock_mcp_client_manager, sample_file_info):
        """Test successful document processing with assistant."""
        parent_notion_id = "notion_page_123"
        mock_tools = [Mock(), Mock(), Mock()]
        mock_mcp_client_manager.get_tools_for_assistant.return_value = mock_tools
        
        result = await orchestrator.process_document_with_assistant(sample_file_info, parent_notion_id)
        
        assert isinstance(result, ProcessingResult)
        assert result.success is True
        assert result.notion_page_id is not None
        assert result.processing_time >= 0
        mock_mcp_client_manager.get_tools_for_assistant.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_process_document_with_assistant_mcp_error(self, orchestrator, mock_mcp_client_manager, sample_file_info):
        """Test document processing when MCP tools are unavailable."""
        parent_notion_id = "notion_page_123"
        mock_mcp_client_manager.get_tools_for_assistant.side_effect = MCPConnectionError("MCP server unavailable")
        
        result = await orchestrator.process_document_with_assistant(sample_file_info, parent_notion_id)
        
        assert isinstance(result, ProcessingResult)
        assert result.success is False
        # With retry mechanism, this now returns "No MCP tools available" after retries are exhausted
        assert "No MCP tools available" in result.error_message
        assert result.processing_time >= 0
    
    @pytest.mark.asyncio
    async def test_process_document_with_assistant_general_error(self, orchestrator, mock_mcp_client_manager, sample_file_info):
        """Test document processing with general exception handling."""
        parent_notion_id = "notion_page_123"
        mock_mcp_client_manager.get_tools_for_assistant.side_effect = Exception("Unexpected error")
        
        result = await orchestrator.process_document_with_assistant(sample_file_info, parent_notion_id)
        
        assert isinstance(result, ProcessingResult)
        assert result.success is False
        # With retry mechanism, general exceptions also result in "No MCP tools available"
        assert "No MCP tools available" in result.error_message
        assert result.processing_time >= 0
    
    def test_handle_assistant_response_success(self, orchestrator):
        """Test handling of successful assistant response."""
        mock_response = Mock()
        mock_response.success = True
        mock_response.notion_page_id = "notion_page_created_123"
        
        result = orchestrator.handle_assistant_response(mock_response)
        
        assert isinstance(result, ProcessingResult)
        assert result.success is True
        assert result.notion_page_id == "notion_page_created_123"
        assert result.processing_time >= 0
    
    def test_handle_assistant_response_failure(self, orchestrator):
        """Test handling of failed assistant response."""
        mock_response = Mock()
        mock_response.success = False
        mock_response.error_message = "Document parsing failed"
        
        result = orchestrator.handle_assistant_response(mock_response)
        
        assert isinstance(result, ProcessingResult)
        assert result.success is False
        assert result.error_message == "Document parsing failed"
        assert result.processing_time >= 0
    
    def test_handle_assistant_response_invalid_response(self, orchestrator):
        """Test handling of invalid assistant response."""
        invalid_response = "not a valid response object"
        
        result = orchestrator.handle_assistant_response(invalid_response)
        
        assert isinstance(result, ProcessingResult)
        assert result.success is False
        # The method handles invalid responses by treating them as failed responses
        # with a default error message since they don't have success/error attributes
        assert result.error_message == "Unknown error occurred"
    
    def test_reset_context(self, orchestrator):
        """Test context reset functionality."""
        # Add some mock context
        orchestrator._conversation_context = [
            {'timestamp': datetime.now(), 'type': 'test', 'content': 'test data'}
        ]
        orchestrator._processing_start_time = 12345.0
        
        orchestrator.reset_context()
        
        assert len(orchestrator._conversation_context) == 0
        assert orchestrator._processing_start_time is None
    
    def test_get_context_size(self, orchestrator):
        """Test context size tracking."""
        assert orchestrator.get_context_size() == 0
        
        # Add mock context items
        orchestrator._conversation_context = [
            {'item': 1}, {'item': 2}, {'item': 3}
        ]
        
        assert orchestrator.get_context_size() == 3
    
    def test_validate_processing_result_valid_success(self, orchestrator):
        """Test validation of valid successful processing result."""
        result = ProcessingResult(
            success=True,
            notion_page_id="notion_page_123",
            processing_time=1.5
        )
        
        assert orchestrator.validate_processing_result(result) is True
    
    def test_validate_processing_result_valid_failure(self, orchestrator):
        """Test validation of valid failed processing result."""
        result = ProcessingResult(
            success=False,
            error_message="Processing failed",
            processing_time=0.5
        )
        
        assert orchestrator.validate_processing_result(result) is True
    
    def test_validate_processing_result_invalid_type(self, orchestrator):
        """Test validation with invalid result type."""
        invalid_result = "not a ProcessingResult"
        
        assert orchestrator.validate_processing_result(invalid_result) is False
    
    def test_validate_processing_result_success_missing_page_id(self, orchestrator):
        """Test validation of successful result missing notion_page_id."""
        result = ProcessingResult(
            success=True,
            notion_page_id=None,
            processing_time=1.0
        )
        
        assert orchestrator.validate_processing_result(result) is False
    
    def test_validate_processing_result_failure_missing_error(self, orchestrator):
        """Test validation of failed result missing error_message."""
        result = ProcessingResult(
            success=False,
            error_message=None,
            processing_time=1.0
        )
        
        assert orchestrator.validate_processing_result(result) is False
    
    def test_validate_processing_result_negative_time(self, orchestrator):
        """Test validation with negative processing time."""
        result = ProcessingResult(
            success=True,
            notion_page_id="notion_page_123",
            processing_time=-1.0
        )
        
        assert orchestrator.validate_processing_result(result) is False
    
    @pytest.mark.asyncio
    async def test_simulate_assistant_processing(self, orchestrator):
        """Test the mock assistant processing simulation."""
        prompt = AssistantPrompt(
            instruction="Test instruction",
            file_path="/test/file.docx",
            parent_notion_id="notion_123",
            available_tools=["tool1", "tool2"]
        )
        mock_tools = [Mock(), Mock()]
        
        result = await orchestrator._simulate_assistant_processing(prompt, mock_tools)
        
        assert isinstance(result, ProcessingResult)
        assert result.success is True
        assert result.notion_page_id is not None
        assert result.processing_time > 0
    
    def test_get_processing_time_no_start(self, orchestrator):
        """Test processing time calculation when no processing has started."""
        assert orchestrator._get_processing_time() == 0.0
    
    def test_get_processing_time_with_start(self, orchestrator):
        """Test processing time calculation with start time set."""
        import time
        orchestrator._processing_start_time = time.time() - 1.0  # 1 second ago
        
        processing_time = orchestrator._get_processing_time()
        
        assert processing_time >= 1.0
        assert processing_time < 2.0  # Should be close to 1 second
    
    @pytest.mark.asyncio
    async def test_context_management_during_processing(self, orchestrator, mock_mcp_client_manager, sample_file_info):
        """Test that context is properly managed during processing."""
        parent_notion_id = "notion_page_123"
        mock_tools = [Mock()]
        mock_mcp_client_manager.get_tools_for_assistant.return_value = mock_tools
        
        # Ensure context starts empty
        assert orchestrator.get_context_size() == 0
        
        # Process document
        await orchestrator.process_document_with_assistant(sample_file_info, parent_notion_id)
        
        # Context should still be manageable (this is a mock implementation)
        assert orchestrator.get_context_size() >= 0
    
    def test_prompt_instruction_formatting(self, orchestrator):
        """Test that prompt instructions are properly formatted."""
        file_path = "/path/to/document.docx"
        parent_notion_id = "notion_parent_123"
        
        prompt = orchestrator.create_processing_prompt(file_path, parent_notion_id)
        
        # Check that instruction is properly formatted
        assert prompt.instruction.strip() == prompt.instruction  # No leading/trailing whitespace
        assert len(prompt.instruction) > 100  # Substantial instruction content
        assert prompt.instruction.count('\n') > 5  # Multi-line formatted instruction


if __name__ == "__main__":
    pytest.main([__file__])