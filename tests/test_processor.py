"""
Unit tests for the ProcessorService class.

This module contains comprehensive tests for the document processing workflow
coordination including next document selection, Notion hierarchy management,
error handling, and retry logic.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime, timezone
from pathlib import Path

from src.services.processor import ProcessorService, ProcessorServiceError
from src.services.database import DatabaseManager
from src.services.mcp_client import MCPClientManager, MCPConnectionError
from src.services.orchestrator import AssistantOrchestrator, AssistantOrchestrationError
from src.models.data_models import FileInfo, ProcessingResult, ProcessingStatus


class TestProcessorService:
    """Test cases for ProcessorService class."""
    
    @pytest.fixture
    def mock_database_manager(self):
        """Create a mock DatabaseManager."""
        mock = Mock(spec=DatabaseManager)
        return mock
    
    @pytest.fixture
    def mock_mcp_client_manager(self):
        """Create a mock MCPClientManager."""
        mock = Mock(spec=MCPClientManager)
        return mock
    
    @pytest.fixture
    def mock_assistant_orchestrator(self):
        """Create a mock AssistantOrchestrator."""
        mock = Mock(spec=AssistantOrchestrator)
        mock.process_document_with_assistant = AsyncMock()
        mock.validate_processing_result = Mock(return_value=True)
        mock.reset_context = Mock()
        return mock
    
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
            created_at=datetime.now(timezone.utc)
        )
    
    @pytest.fixture
    def processor_service(self, mock_database_manager, mock_mcp_client_manager, mock_assistant_orchestrator):
        """Create a ProcessorService instance with mocked dependencies."""
        return ProcessorService(
            database_manager=mock_database_manager,
            mcp_client_manager=mock_mcp_client_manager,
            assistant_orchestrator=mock_assistant_orchestrator,
            max_retries=2,
            retry_delay=0.1  # Short delay for testing
        )
    
    def test_processor_service_initialization(self, processor_service):
        """Test ProcessorService initialization with correct parameters."""
        assert processor_service.max_retries == 2
        assert processor_service.retry_delay == 0.1
        assert processor_service._notion_hierarchy_cache == {}
        assert processor_service._processing_stats['total_processed'] == 0
        assert processor_service._processing_stats['successful'] == 0
        assert processor_service._processing_stats['failed'] == 0
        assert processor_service._processing_stats['retries_attempted'] == 0
    
    @pytest.mark.asyncio
    async def test_process_next_document_success(self, processor_service, mock_database_manager, 
                                               mock_assistant_orchestrator, sample_file_info):
        """Test successful processing of next document."""
        # Setup mocks
        mock_database_manager.get_next_unprocessed_file.return_value = sample_file_info
        mock_database_manager.update_file_status = Mock()
        
        mock_result = ProcessingResult(
            success=True,
            notion_page_id="notion_page_123",
            processing_time=1.5
        )
        mock_assistant_orchestrator.process_document_with_assistant.return_value = mock_result
        
        # Mock hierarchy creation and file existence
        with patch.object(processor_service, 'create_notion_hierarchy', 
                         new_callable=AsyncMock, return_value="parent_page_123"), \
             patch('pathlib.Path.exists', return_value=True):
            
            result = await processor_service.process_next_document()
        
        # Verify result
        assert result is not None
        assert result.success is True
        assert result.notion_page_id == "notion_page_123"
        
        # Verify database calls
        mock_database_manager.get_next_unprocessed_file.assert_called_once()
        assert mock_database_manager.update_file_status.call_count == 2  # Processing + Completed
        
        # Verify assistant calls
        mock_assistant_orchestrator.process_document_with_assistant.assert_called_once()
        mock_assistant_orchestrator.reset_context.assert_called_once()
        
        # Verify stats update
        stats = processor_service.get_processing_stats()
        assert stats['total_processed'] == 1
        assert stats['successful'] == 1
        assert stats['failed'] == 0
    
    @pytest.mark.asyncio
    async def test_process_next_document_no_files(self, processor_service, mock_database_manager):
        """Test processing when no unprocessed files are available."""
        mock_database_manager.get_next_unprocessed_file.return_value = None
        
        result = await processor_service.process_next_document()
        
        assert result is None
        mock_database_manager.get_next_unprocessed_file.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_process_next_document_hierarchy_failure(self, processor_service, mock_database_manager, 
                                                         sample_file_info):
        """Test processing failure when Notion hierarchy creation fails."""
        mock_database_manager.get_next_unprocessed_file.return_value = sample_file_info
        mock_database_manager.update_file_status = Mock()
        
        # Mock hierarchy creation failure
        with patch.object(processor_service, 'create_notion_hierarchy', 
                         new_callable=AsyncMock, return_value=None):
            
            result = await processor_service.process_next_document()
        
        # Verify failure result
        assert result is not None
        assert result.success is False
        assert "Failed to create Notion hierarchy" in result.error_message
        
        # Verify database status updates
        assert mock_database_manager.update_file_status.call_count == 2  # Processing + Failed
    
    @pytest.mark.asyncio
    async def test_create_notion_hierarchy_root_directory(self, processor_service):
        """Test Notion hierarchy creation for files in root directory."""
        with patch.object(processor_service, '_get_root_parent_id', return_value="root_123"):
            result = await processor_service.create_notion_hierarchy("sample.docx")
        
        assert result == "root_123"
    
    @pytest.mark.asyncio
    async def test_create_notion_hierarchy_nested_directory(self, processor_service):
        """Test Notion hierarchy creation for nested directory structure."""
        with patch.object(processor_service, '_get_root_parent_id', return_value="root_123"), \
             patch.object(processor_service, '_create_notion_directory_page', 
                         new_callable=AsyncMock) as mock_create_page:
            
            # Mock page creation to return different IDs for each level
            mock_create_page.side_effect = ["page_docs", "page_subfolder"]
            
            result = await processor_service.create_notion_hierarchy("docs/subfolder/file.docx")
        
        assert result == "page_subfolder"
        assert mock_create_page.call_count == 2
        
        # Verify cache is populated
        cache = processor_service.get_notion_hierarchy_cache()
        assert "docs" in cache
        assert "docs/subfolder" in cache
    
    @pytest.mark.asyncio
    async def test_create_notion_hierarchy_with_cache(self, processor_service):
        """Test Notion hierarchy creation using cached pages."""
        # Pre-populate cache
        processor_service._notion_hierarchy_cache["docs"] = "cached_page_123"
        
        with patch.object(processor_service, '_get_root_parent_id', return_value="root_123"), \
             patch.object(processor_service, '_create_notion_directory_page', 
                         new_callable=AsyncMock) as mock_create_page:
            
            mock_create_page.return_value = "page_subfolder"
            
            result = await processor_service.create_notion_hierarchy("docs/subfolder/file.docx")
        
        assert result == "page_subfolder"
        # Should only create one page (subfolder) since docs is cached
        assert mock_create_page.call_count == 1
    
    @pytest.mark.asyncio
    async def test_create_notion_directory_page(self, processor_service):
        """Test creation of individual Notion directory page."""
        result = await processor_service._create_notion_directory_page("test_dir", "parent_123")
        
        # Should return a mock page ID
        assert result is not None
        assert result.startswith("notion_page_")
    
    @pytest.mark.asyncio
    async def test_process_with_retry_success_first_attempt(self, processor_service, 
                                                          mock_assistant_orchestrator, sample_file_info):
        """Test retry logic when processing succeeds on first attempt."""
        mock_result = ProcessingResult(success=True, notion_page_id="page_123")
        
        with patch.object(processor_service, 'delegate_to_assistant', 
                         new_callable=AsyncMock, return_value=mock_result):
            
            result = await processor_service._process_with_retry(sample_file_info, "parent_123")
        
        assert result.success is True
        assert result.notion_page_id == "page_123"
        
        # Should not have attempted any retries
        stats = processor_service.get_processing_stats()
        assert stats['retries_attempted'] == 0
    
    @pytest.mark.asyncio
    async def test_process_with_retry_success_after_retry(self, processor_service, 
                                                        mock_assistant_orchestrator, sample_file_info):
        """Test retry logic when processing succeeds after initial failure."""
        # First call fails, second succeeds
        failed_result = ProcessingResult(success=False, error_message="Temporary failure")
        success_result = ProcessingResult(success=True, notion_page_id="page_123")
        
        with patch.object(processor_service, 'delegate_to_assistant', 
                         new_callable=AsyncMock, side_effect=[failed_result, success_result]):
            
            result = await processor_service._process_with_retry(sample_file_info, "parent_123")
        
        assert result.success is True
        assert result.notion_page_id == "page_123"
        
        # Should have attempted one retry
        stats = processor_service.get_processing_stats()
        assert stats['retries_attempted'] == 1
    
    @pytest.mark.asyncio
    async def test_process_with_retry_max_retries_exceeded(self, processor_service, 
                                                         mock_assistant_orchestrator, sample_file_info):
        """Test retry logic when max retries are exceeded."""
        failed_result = ProcessingResult(success=False, error_message="Persistent failure")
        
        with patch.object(processor_service, 'delegate_to_assistant', 
                         new_callable=AsyncMock, return_value=failed_result):
            
            result = await processor_service._process_with_retry(sample_file_info, "parent_123")
        
        assert result.success is False
        assert "Processing failed after 3 attempts" in result.error_message
        
        # Should have attempted max retries
        stats = processor_service.get_processing_stats()
        assert stats['retries_attempted'] == 2  # max_retries value
    
    @pytest.mark.asyncio
    async def test_process_with_retry_exception_handling(self, processor_service, sample_file_info):
        """Test retry logic with exception handling."""
        with patch.object(processor_service, 'delegate_to_assistant', 
                         new_callable=AsyncMock, 
                         side_effect=AssistantOrchestrationError("Connection failed")):
            
            result = await processor_service._process_with_retry(sample_file_info, "parent_123")
        
        assert result.success is False
        assert "Connection failed" in result.error_message
    
    @pytest.mark.asyncio
    async def test_delegate_to_assistant_success(self, processor_service, mock_assistant_orchestrator, 
                                               sample_file_info):
        """Test successful delegation to assistant orchestrator."""
        mock_result = ProcessingResult(success=True, notion_page_id="page_123")
        mock_assistant_orchestrator.process_document_with_assistant.return_value = mock_result
        
        with patch('pathlib.Path.exists', return_value=True):
            result = await processor_service.delegate_to_assistant(sample_file_info, "parent_123")
        
        assert result.success is True
        assert result.notion_page_id == "page_123"
        mock_assistant_orchestrator.process_document_with_assistant.assert_called_once_with(
            sample_file_info, "parent_123"
        )
    
    @pytest.mark.asyncio
    async def test_delegate_to_assistant_file_not_found(self, processor_service, sample_file_info):
        """Test delegation failure when file doesn't exist."""
        with patch('pathlib.Path.exists', return_value=False):
            with pytest.raises(AssistantOrchestrationError, match="File not found"):
                await processor_service.delegate_to_assistant(sample_file_info, "parent_123")
    
    @pytest.mark.asyncio
    async def test_delegate_to_assistant_invalid_inputs(self, processor_service):
        """Test delegation with invalid input parameters."""
        # Test with None file_info
        with pytest.raises(AssistantOrchestrationError, match="Invalid file_info"):
            await processor_service.delegate_to_assistant(None, "parent_123")
        
        # Test with empty parent_notion_id
        sample_file = FileInfo(
            id=1, file_path="/test.docx", relative_path="test.docx",
            file_type="docx", size=1024, status=ProcessingStatus.PENDING,
            created_at=datetime.now(timezone.utc)
        )
        
        with pytest.raises(AssistantOrchestrationError, match="Invalid parent_notion_id"):
            await processor_service.delegate_to_assistant(sample_file, "")
    
    def test_get_processing_stats(self, processor_service):
        """Test retrieval of processing statistics."""
        # Update some stats
        processor_service._processing_stats['total_processed'] = 5
        processor_service._processing_stats['successful'] = 3
        processor_service._processing_stats['failed'] = 2
        
        stats = processor_service.get_processing_stats()
        
        assert stats['total_processed'] == 5
        assert stats['successful'] == 3
        assert stats['failed'] == 2
        assert stats['retries_attempted'] == 0
        
        # Verify it returns a copy (not the original)
        stats['total_processed'] = 10
        assert processor_service._processing_stats['total_processed'] == 5
    
    def test_clear_notion_hierarchy_cache(self, processor_service):
        """Test clearing of Notion hierarchy cache."""
        # Populate cache
        processor_service._notion_hierarchy_cache["test/path"] = "page_123"
        
        assert len(processor_service._notion_hierarchy_cache) == 1
        
        processor_service.clear_notion_hierarchy_cache()
        
        assert len(processor_service._notion_hierarchy_cache) == 0
    
    def test_get_notion_hierarchy_cache(self, processor_service):
        """Test retrieval of Notion hierarchy cache."""
        # Populate cache
        processor_service._notion_hierarchy_cache["test/path"] = "page_123"
        
        cache = processor_service.get_notion_hierarchy_cache()
        
        assert cache["test/path"] == "page_123"
        
        # Verify it returns a copy (not the original)
        cache["new/path"] = "page_456"
        assert "new/path" not in processor_service._notion_hierarchy_cache
    
    def test_get_root_parent_id(self, processor_service):
        """Test retrieval of root parent ID."""
        root_id = processor_service._get_root_parent_id()
        
        assert root_id == "notion_root_page_12345"
    
    @pytest.mark.asyncio
    async def test_update_processing_status_success(self, processor_service, mock_database_manager, 
                                                  sample_file_info):
        """Test database status update for successful processing."""
        result = ProcessingResult(success=True, notion_page_id="page_123")
        
        await processor_service._update_processing_status(sample_file_info, result)
        
        mock_database_manager.update_file_status.assert_called_once_with(
            sample_file_info.id, ProcessingStatus.COMPLETED
        )
    
    @pytest.mark.asyncio
    async def test_update_processing_status_failure(self, processor_service, mock_database_manager, 
                                                  sample_file_info):
        """Test database status update for failed processing."""
        result = ProcessingResult(success=False, error_message="Processing failed")
        
        await processor_service._update_processing_status(sample_file_info, result)
        
        mock_database_manager.update_file_status.assert_called_once_with(
            sample_file_info.id, ProcessingStatus.FAILED, "Processing failed"
        )
    
    def test_update_processing_stats_success(self, processor_service):
        """Test processing statistics update for successful result."""
        result = ProcessingResult(success=True, notion_page_id="page_123")
        
        processor_service._update_processing_stats(result)
        
        stats = processor_service.get_processing_stats()
        assert stats['total_processed'] == 1
        assert stats['successful'] == 1
        assert stats['failed'] == 0
    
    def test_update_processing_stats_failure(self, processor_service):
        """Test processing statistics update for failed result."""
        result = ProcessingResult(success=False, error_message="Failed")
        
        processor_service._update_processing_stats(result)
        
        stats = processor_service.get_processing_stats()
        assert stats['total_processed'] == 1
        assert stats['successful'] == 0
        assert stats['failed'] == 1
    
    @pytest.mark.asyncio
    async def test_handle_processing_failure(self, processor_service, mock_database_manager, 
                                           sample_file_info):
        """Test handling of processing failures."""
        error_message = "Test error message"
        
        await processor_service._handle_processing_failure(sample_file_info, error_message)
        
        mock_database_manager.update_file_status.assert_called_once_with(
            sample_file_info.id, ProcessingStatus.FAILED, error_message
        )
    
    @pytest.mark.asyncio
    async def test_process_next_document_critical_error(self, processor_service, mock_database_manager):
        """Test handling of critical errors in process_next_document."""
        mock_database_manager.get_next_unprocessed_file.side_effect = Exception("Database error")
        
        with pytest.raises(ProcessorServiceError, match="Critical error in process_next_document"):
            await processor_service.process_next_document()
    
    def test_get_comprehensive_status(self, processor_service, mock_database_manager):
        """Test retrieval of comprehensive processing status."""
        # Mock database summary
        mock_summary = {
            'total_files': 10,
            'docx_files': {
                'total': 5,
                'completed': 2,
                'failed': 1,
                'pending': 2,
                'completion_rate': 40.0
            },
            'status_breakdown': {'pending': 2, 'completed': 2, 'failed': 1},
            'last_updated': '2023-01-01T00:00:00Z'
        }
        mock_database_manager.get_processing_summary.return_value = mock_summary
        
        # Update some internal stats
        processor_service._processing_stats['total_processed'] = 3
        processor_service._processing_stats['successful'] = 2
        processor_service._processing_stats['failed'] = 1
        
        # Add some hierarchy cache
        processor_service._notion_hierarchy_cache['docs'] = 'page_123'
        
        status = processor_service.get_comprehensive_status()
        
        # Verify comprehensive status structure
        assert 'database_summary' in status
        assert 'processing_stats' in status
        assert 'notion_hierarchy' in status
        assert 'configuration' in status
        assert 'status_timestamp' in status
        
        # Verify content
        assert status['database_summary'] == mock_summary
        assert status['processing_stats']['total_processed'] == 3
        assert status['notion_hierarchy']['cached_directories'] == 1
        assert status['configuration']['max_retries'] == 2
    
    def test_get_comprehensive_status_error_handling(self, processor_service, mock_database_manager):
        """Test comprehensive status error handling when database fails."""
        mock_database_manager.get_processing_summary.side_effect = Exception("Database error")
        
        status = processor_service.get_comprehensive_status()
        
        # Should return error status instead of raising exception
        assert 'error' in status
        assert 'Database error' in status['error']
        assert 'status_timestamp' in status
    
    @pytest.mark.asyncio
    async def test_log_processing_summary(self, processor_service, mock_database_manager):
        """Test logging of processing summary."""
        # Mock database summary
        mock_summary = {
            'total_files': 10,
            'docx_files': {
                'total': 5,
                'completed': 2,
                'failed': 1,
                'pending': 2,
                'completion_rate': 40.0
            }
        }
        mock_database_manager.get_processing_summary.return_value = mock_summary
        
        # This should not raise any exceptions
        await processor_service.log_processing_summary()
        
        # Verify database was called
        mock_database_manager.get_processing_summary.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_log_processing_summary_error_handling(self, processor_service, mock_database_manager):
        """Test processing summary logging with database errors."""
        mock_database_manager.get_processing_summary.side_effect = Exception("Database error")
        
        # Should handle error gracefully without raising exception
        await processor_service.log_processing_summary()
        
        # Verify database was called despite error
        mock_database_manager.get_processing_summary.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__])