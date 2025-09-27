"""
Integration tests for Assistant Orchestrator with MCP tools.

This module contains integration tests that verify the AssistantOrchestrator
works correctly with MCP tools and handles various error scenarios during
document processing workflows.
"""

import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, Mock, patch

import pytest

from src.models.data_models import FileInfo, ProcessingResult, ProcessingStatus
from src.services.mcp_client import MCPClientManager, MCPConnectionError
from src.services.orchestrator import AssistantOrchestrator


class TestAssistantOrchestratorIntegration:
    """Integration test cases for the AssistantOrchestrator with MCP tools."""

    @pytest.fixture
    def mock_mcp_client_manager(self):
        """Create a mock MCP client manager with realistic behavior."""
        mock_manager = Mock(spec=MCPClientManager)
        mock_manager.get_tools_for_assistant = AsyncMock()
        return mock_manager

    @pytest.fixture
    def orchestrator(self, mock_mcp_client_manager):
        """Create an AssistantOrchestrator instance for integration testing."""
        return AssistantOrchestrator(mock_mcp_client_manager)

    @pytest.fixture
    def sample_file_info(self):
        """Create a sample FileInfo object for testing."""
        return FileInfo(
            id=1,
            file_path="/test/documents/integration_test.docx",
            relative_path="documents/integration_test.docx",
            file_type="docx",
            size=2048,
            status=ProcessingStatus.PENDING,
            created_at=datetime.now(),
        )

    @pytest.fixture
    def mock_mcp_tools(self):
        """Create mock MCP tools for testing."""
        word_tool = Mock()
        word_tool.name = "word_extract_content"
        word_tool.description = "Extract content from Word documents"

        notion_tool = Mock()
        notion_tool.name = "notion_create_page"
        notion_tool.description = "Create pages in Notion"

        return [word_tool, notion_tool]

    @pytest.mark.asyncio
    async def test_full_document_processing_workflow(
        self, orchestrator, mock_mcp_client_manager, sample_file_info, mock_mcp_tools
    ):
        """Test the complete document processing workflow with MCP tools."""
        parent_notion_id = "notion_integration_test_123"
        mock_mcp_client_manager.get_tools_for_assistant.return_value = mock_mcp_tools

        result = await orchestrator.process_document_with_assistant(
            sample_file_info, parent_notion_id
        )

        assert isinstance(result, ProcessingResult)
        assert result.success is True
        assert result.notion_page_id is not None
        assert result.processing_time > 0
        assert result.error_message is None

        # Verify MCP tools were requested
        mock_mcp_client_manager.get_tools_for_assistant.assert_called_once()

    @pytest.mark.asyncio
    async def test_mcp_tools_retry_mechanism(
        self, orchestrator, mock_mcp_client_manager, sample_file_info
    ):
        """Test the retry mechanism when MCP tools are temporarily unavailable."""
        parent_notion_id = "notion_retry_test_123"

        # First two calls fail, third succeeds
        mock_mcp_client_manager.get_tools_for_assistant.side_effect = [
            MCPConnectionError("Connection failed"),
            MCPConnectionError("Still failing"),
            [Mock(), Mock()],  # Success on third attempt
        ]

        result = await orchestrator.process_document_with_assistant(
            sample_file_info, parent_notion_id
        )

        assert isinstance(result, ProcessingResult)
        assert result.success is True
        assert mock_mcp_client_manager.get_tools_for_assistant.call_count == 3

    @pytest.mark.asyncio
    async def test_mcp_tools_retry_exhaustion(
        self, orchestrator, mock_mcp_client_manager, sample_file_info
    ):
        """Test behavior when MCP tools retry attempts are exhausted."""
        parent_notion_id = "notion_retry_fail_test_123"

        # All retry attempts fail
        mock_mcp_client_manager.get_tools_for_assistant.side_effect = (
            MCPConnectionError("Persistent failure")
        )

        result = await orchestrator.process_document_with_assistant(
            sample_file_info, parent_notion_id
        )

        assert isinstance(result, ProcessingResult)
        assert result.success is False
        assert "No MCP tools available" in result.error_message
        assert (
            mock_mcp_client_manager.get_tools_for_assistant.call_count == 3
        )  # Max retries

    @pytest.mark.asyncio
    async def test_input_validation_invalid_file_info(self, orchestrator):
        """Test input validation with invalid file information."""
        parent_notion_id = "notion_validation_test_123"

        # Test with None file_info
        result = await orchestrator.process_document_with_assistant(
            None, parent_notion_id
        )
        assert result.success is False
        assert "Invalid file_info provided" in result.error_message

        # Test with file_info missing file_path
        invalid_file_info = FileInfo(
            id=1,
            file_path="",  # Empty path
            relative_path="test.docx",
            file_type="docx",
            size=1024,
            status=ProcessingStatus.PENDING,
            created_at=datetime.now(),
        )

        result = await orchestrator.process_document_with_assistant(
            invalid_file_info, parent_notion_id
        )
        assert result.success is False
        assert "Invalid file_info provided" in result.error_message

    @pytest.mark.asyncio
    async def test_input_validation_invalid_parent_id(
        self, orchestrator, sample_file_info
    ):
        """Test input validation with invalid parent Notion ID."""
        # Test with None parent_notion_id
        result = await orchestrator.process_document_with_assistant(
            sample_file_info, None
        )
        assert result.success is False
        assert "Invalid parent_notion_id provided" in result.error_message

        # Test with empty parent_notion_id
        result = await orchestrator.process_document_with_assistant(
            sample_file_info, "   "
        )
        assert result.success is False
        assert "Invalid parent_notion_id provided" in result.error_message

    @pytest.mark.asyncio
    async def test_processing_result_validation_success_without_page_id(
        self, orchestrator, mock_mcp_client_manager, sample_file_info, mock_mcp_tools
    ):
        """Test handling of processing result that claims success but has no page ID."""
        parent_notion_id = "notion_validation_test_123"
        mock_mcp_client_manager.get_tools_for_assistant.return_value = mock_mcp_tools

        # Mock the simulation to return success without page ID
        with patch.object(
            orchestrator, "_simulate_assistant_processing"
        ) as mock_simulate:
            mock_simulate.return_value = ProcessingResult(
                success=True,
                notion_page_id=None,  # Missing page ID
                processing_time=1.0,
            )

            result = await orchestrator.process_document_with_assistant(
                sample_file_info, parent_notion_id
            )

            assert result.success is False
            assert (
                "Processing completed but no Notion page was created"
                in result.error_message
            )

    @pytest.mark.asyncio
    async def test_error_handling_timeout_error(
        self, orchestrator, mock_mcp_client_manager, sample_file_info, mock_mcp_tools
    ):
        """Test handling of timeout errors during processing."""
        parent_notion_id = "notion_timeout_test_123"
        mock_mcp_client_manager.get_tools_for_assistant.return_value = mock_mcp_tools

        # Mock the simulation to raise TimeoutError
        with patch.object(
            orchestrator, "_simulate_assistant_processing"
        ) as mock_simulate:
            mock_simulate.side_effect = asyncio.TimeoutError("Processing timeout")

            result = await orchestrator.process_document_with_assistant(
                sample_file_info, parent_notion_id
            )

            assert result.success is False
            assert "Processing timeout" in result.error_message

    @pytest.mark.asyncio
    async def test_error_handling_memory_error(
        self, orchestrator, mock_mcp_client_manager, sample_file_info, mock_mcp_tools
    ):
        """Test handling of memory errors during processing."""
        parent_notion_id = "notion_memory_test_123"
        mock_mcp_client_manager.get_tools_for_assistant.return_value = mock_mcp_tools

        # Mock the simulation to raise MemoryError
        with patch.object(
            orchestrator, "_simulate_assistant_processing"
        ) as mock_simulate:
            mock_simulate.side_effect = MemoryError("Out of memory")

            result = await orchestrator.process_document_with_assistant(
                sample_file_info, parent_notion_id
            )

            assert result.success is False
            assert "Memory error during processing" in result.error_message

    @pytest.mark.asyncio
    async def test_error_handling_unexpected_error(
        self, orchestrator, mock_mcp_client_manager, sample_file_info, mock_mcp_tools
    ):
        """Test handling of unexpected errors during processing."""
        parent_notion_id = "notion_unexpected_test_123"
        mock_mcp_client_manager.get_tools_for_assistant.return_value = mock_mcp_tools

        # Mock the simulation to raise unexpected error
        with patch.object(
            orchestrator, "_simulate_assistant_processing"
        ) as mock_simulate:
            mock_simulate.side_effect = ValueError("Unexpected processing error")

            result = await orchestrator.process_document_with_assistant(
                sample_file_info, parent_notion_id
            )

            assert result.success is False
            assert "Unexpected error during processing" in result.error_message

    @pytest.mark.asyncio
    async def test_result_validation_integration(
        self, orchestrator, mock_mcp_client_manager, sample_file_info, mock_mcp_tools
    ):
        """Test that result validation is properly integrated into the workflow."""
        parent_notion_id = "notion_validation_integration_123"
        mock_mcp_client_manager.get_tools_for_assistant.return_value = mock_mcp_tools

        # Mock validation to fail
        with patch.object(
            orchestrator, "validate_processing_result", return_value=False
        ):
            result = await orchestrator.process_document_with_assistant(
                sample_file_info, parent_notion_id
            )

            assert result.success is False
            assert "Processing result validation failed" in result.error_message

    @pytest.mark.asyncio
    async def test_context_reset_between_processing(
        self, orchestrator, mock_mcp_client_manager, sample_file_info, mock_mcp_tools
    ):
        """Test that context can be properly reset between document processing sessions."""
        parent_notion_id = "notion_context_test_123"
        mock_mcp_client_manager.get_tools_for_assistant.return_value = mock_mcp_tools

        # Process first document
        result1 = await orchestrator.process_document_with_assistant(
            sample_file_info, parent_notion_id
        )
        assert result1.success is True

        # Check context has some content
        initial_context_size = orchestrator.get_context_size()

        # Reset context
        orchestrator.reset_context()
        assert orchestrator.get_context_size() == 0

        # Process second document
        sample_file_info.file_path = "/test/documents/second_test.docx"
        result2 = await orchestrator.process_document_with_assistant(
            sample_file_info, parent_notion_id
        )
        assert result2.success is True

    @pytest.mark.asyncio
    async def test_processing_time_tracking(
        self, orchestrator, mock_mcp_client_manager, sample_file_info, mock_mcp_tools
    ):
        """Test that processing time is accurately tracked throughout the workflow."""
        parent_notion_id = "notion_timing_test_123"
        mock_mcp_client_manager.get_tools_for_assistant.return_value = mock_mcp_tools

        result = await orchestrator.process_document_with_assistant(
            sample_file_info, parent_notion_id
        )

        assert result.success is True
        assert result.processing_time > 0
        assert (
            result.processing_time < 10
        )  # Should complete within reasonable time for mock

    @pytest.mark.asyncio
    async def test_mcp_tools_empty_list_handling(
        self, orchestrator, mock_mcp_client_manager, sample_file_info
    ):
        """Test handling when MCP client returns empty tools list."""
        parent_notion_id = "notion_empty_tools_test_123"
        mock_mcp_client_manager.get_tools_for_assistant.return_value = []  # Empty tools list

        result = await orchestrator.process_document_with_assistant(
            sample_file_info, parent_notion_id
        )

        assert result.success is False
        assert "No MCP tools available" in result.error_message

    @pytest.mark.asyncio
    async def test_concurrent_processing_safety(
        self, orchestrator, mock_mcp_client_manager, mock_mcp_tools
    ):
        """Test that the orchestrator handles concurrent processing requests safely."""
        parent_notion_id = "notion_concurrent_test_123"
        mock_mcp_client_manager.get_tools_for_assistant.return_value = mock_mcp_tools

        # Create multiple file info objects
        file_infos = [
            FileInfo(
                id=i,
                file_path=f"/test/documents/concurrent_test_{i}.docx",
                relative_path=f"documents/concurrent_test_{i}.docx",
                file_type="docx",
                size=1024,
                status=ProcessingStatus.PENDING,
                created_at=datetime.now(),
            )
            for i in range(3)
        ]

        # Process multiple documents concurrently
        tasks = [
            orchestrator.process_document_with_assistant(file_info, parent_notion_id)
            for file_info in file_infos
        ]

        results = await asyncio.gather(*tasks)

        # All should succeed
        for result in results:
            assert isinstance(result, ProcessingResult)
            assert result.success is True
            assert result.notion_page_id is not None


if __name__ == "__main__":
    pytest.main([__file__])
