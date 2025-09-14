"""
Integration tests for the complete document processing pipeline.

This module contains comprehensive integration tests that verify the complete
workflow from document selection through processing to status updates,
testing the integration between all services in the processing pipeline.
"""

import pytest
import asyncio
import tempfile
import os
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime, timezone
from pathlib import Path

from src.services.processor import ProcessorService, ProcessorServiceError
from src.services.database import DatabaseManager
from src.services.mcp_client import MCPClientManager, MCPConnectionError
from src.services.orchestrator import AssistantOrchestrator, AssistantOrchestrationError
from src.models.data_models import FileInfo, ProcessingResult, ProcessingStatus


class TestProcessorIntegration:
    """Integration test cases for the complete processing pipeline."""
    
    @pytest.fixture
    def temp_database(self):
        """Create a temporary database for testing."""
        with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as temp_file:
            db_path = temp_file.name
        
        # Initialize database
        db_manager = DatabaseManager(db_path)
        db_manager.initialize_database()
        
        yield db_manager
        
        # Cleanup
        db_manager.close_connection()
        if os.path.exists(db_path):
            os.unlink(db_path)
    
    @pytest.fixture
    def mock_mcp_client_manager(self):
        """Create a mock MCP client manager for integration testing."""
        mock = Mock(spec=MCPClientManager)
        mock.get_tools_for_assistant = AsyncMock(return_value=[
            Mock(name="word_extract_content"),
            Mock(name="notion_create_page")
        ])
        mock.test_connections = AsyncMock(return_value=True)
        return mock
    
    @pytest.fixture
    def mock_assistant_orchestrator(self):
        """Create a mock assistant orchestrator for integration testing."""
        mock = Mock(spec=AssistantOrchestrator)
        mock.process_document_with_assistant = AsyncMock()
        mock.validate_processing_result = Mock(return_value=True)
        mock.reset_context = Mock()
        return mock
    
    @pytest.fixture
    def temp_test_files(self):
        """Create temporary test files for processing."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create test directory structure
            docs_dir = Path(temp_dir) / "documents"
            subdocs_dir = docs_dir / "subdirectory"
            
            docs_dir.mkdir()
            subdocs_dir.mkdir()
            
            # Create test DOCX files
            test_files = [
                docs_dir / "test1.docx",
                docs_dir / "test2.docx",
                subdocs_dir / "nested.docx"
            ]
            
            for file_path in test_files:
                file_path.write_text("Mock DOCX content")
            
            yield temp_dir, test_files
    
    @pytest.fixture
    def sample_file_infos(self, temp_test_files):
        """Create sample FileInfo objects for the test files."""
        temp_dir, test_files = temp_test_files
        
        file_infos = []
        for i, file_path in enumerate(test_files):
            relative_path = str(file_path.relative_to(temp_dir))
            file_info = FileInfo(
                id=i + 1,
                file_path=str(file_path),
                relative_path=relative_path,
                file_type="docx",
                size=len("Mock DOCX content"),
                status=ProcessingStatus.PENDING,
                created_at=datetime.now(timezone.utc)
            )
            file_infos.append(file_info)
        
        return file_infos
    
    @pytest.fixture
    def integrated_processor_service(self, temp_database, mock_mcp_client_manager, 
                                   mock_assistant_orchestrator):
        """Create a ProcessorService with real database and mocked external services."""
        return ProcessorService(
            database_manager=temp_database,
            mcp_client_manager=mock_mcp_client_manager,
            assistant_orchestrator=mock_assistant_orchestrator,
            max_retries=2,
            retry_delay=0.1
        )
    
    @pytest.mark.asyncio
    async def test_complete_processing_pipeline_success(self, integrated_processor_service, 
                                                      temp_database, mock_assistant_orchestrator,
                                                      sample_file_infos):
        """Test the complete processing pipeline from database to completion."""
        # Insert test files into database
        temp_database.insert_files(sample_file_infos)
        
        # Mock successful processing
        mock_assistant_orchestrator.process_document_with_assistant.return_value = ProcessingResult(
            success=True,
            notion_page_id="notion_page_123",
            processing_time=1.0
        )
        
        # Process the first document
        result = await integrated_processor_service.process_next_document()
        
        # Verify successful processing
        assert result is not None
        assert result.success is True
        assert result.notion_page_id == "notion_page_123"
        
        # Verify database status was updated
        summary = temp_database.get_processing_summary()
        assert summary['docx_files']['completed'] == 1
        assert summary['docx_files']['pending'] == 2
        
        # Verify assistant was called correctly
        mock_assistant_orchestrator.process_document_with_assistant.assert_called_once()
        mock_assistant_orchestrator.reset_context.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_complete_processing_pipeline_failure(self, integrated_processor_service,
                                                      temp_database, mock_assistant_orchestrator,
                                                      sample_file_infos):
        """Test the complete processing pipeline with processing failure."""
        # Insert test files into database
        temp_database.insert_files(sample_file_infos)
        
        # Mock processing failure
        mock_assistant_orchestrator.process_document_with_assistant.return_value = ProcessingResult(
            success=False,
            error_message="Processing failed",
            processing_time=0.5
        )
        
        # Process the first document
        result = await integrated_processor_service.process_next_document()
        
        # Verify failed processing
        assert result is not None
        assert result.success is False
        assert "Processing failed after 3 attempts" in result.error_message
        
        # Verify database status was updated
        summary = temp_database.get_processing_summary()
        assert summary['docx_files']['failed'] == 1
        assert summary['docx_files']['pending'] == 2
        
        # Verify retry attempts were made
        assert mock_assistant_orchestrator.process_document_with_assistant.call_count == 3  # Initial + 2 retries
    
    @pytest.mark.asyncio
    async def test_notion_hierarchy_integration(self, integrated_processor_service,
                                              temp_database, mock_assistant_orchestrator,
                                              sample_file_infos):
        """Test Notion hierarchy creation integration with processing pipeline."""
        # Insert test files into database
        temp_database.insert_files(sample_file_infos)
        
        # Mock successful processing
        mock_assistant_orchestrator.process_document_with_assistant.return_value = ProcessingResult(
            success=True,
            notion_page_id="notion_page_nested",
            processing_time=1.0
        )
        
        # Process a nested file (should be the third file in our test data)
        # First, process and complete the first two files to get to the nested one
        for _ in range(2):
            await integrated_processor_service.process_next_document()
        
        # Now process the nested file
        result = await integrated_processor_service.process_next_document()
        
        # Verify successful processing
        assert result is not None
        assert result.success is True
        
        # Verify hierarchy cache was populated
        cache = integrated_processor_service.get_notion_hierarchy_cache()
        assert len(cache) > 0  # Should have cached directory pages
        
        # Verify processing statistics
        stats = integrated_processor_service.get_processing_stats()
        assert stats['total_processed'] == 3
        assert stats['successful'] == 3
    
    @pytest.mark.asyncio
    async def test_error_handling_and_logging_integration(self, integrated_processor_service,
                                                        temp_database, mock_assistant_orchestrator,
                                                        sample_file_infos):
        """Test comprehensive error handling and logging throughout the pipeline."""
        # Insert test files into database
        temp_database.insert_files(sample_file_infos)
        
        # Mock assistant orchestration error
        mock_assistant_orchestrator.process_document_with_assistant.side_effect = \
            AssistantOrchestrationError("MCP connection failed")
        
        # Process document and expect error handling
        result = await integrated_processor_service.process_next_document()
        
        # Verify error was handled properly
        assert result is not None
        assert result.success is False
        assert "MCP connection failed" in result.error_message
        
        # Verify database reflects the failure
        failed_files = temp_database.get_files_by_status(ProcessingStatus.FAILED)
        assert len(failed_files) == 1
        assert failed_files[0].error_message is not None
        
        # Verify processing statistics
        stats = integrated_processor_service.get_processing_stats()
        assert stats['total_processed'] == 1
        assert stats['failed'] == 1
        assert stats['retries_attempted'] == 2  # Should have attempted retries
    
    @pytest.mark.asyncio
    async def test_database_status_updates_integration(self, integrated_processor_service,
                                                     temp_database, mock_assistant_orchestrator,
                                                     sample_file_infos):
        """Test database status updates throughout the complete processing workflow."""
        # Insert test files into database
        temp_database.insert_files(sample_file_infos)
        
        # Verify initial state
        summary = temp_database.get_processing_summary()
        assert summary['docx_files']['pending'] == 3
        assert summary['docx_files']['completed'] == 0
        assert summary['docx_files']['failed'] == 0
        
        # Mock successful processing
        mock_assistant_orchestrator.process_document_with_assistant.return_value = ProcessingResult(
            success=True,
            notion_page_id="notion_page_123",
            processing_time=1.0
        )
        
        # Process one document
        result = await integrated_processor_service.process_next_document()
        
        # Verify status progression: pending -> processing -> completed
        summary = temp_database.get_processing_summary()
        assert summary['docx_files']['pending'] == 2
        assert summary['docx_files']['completed'] == 1
        assert summary['docx_files']['failed'] == 0
        
        # Verify the processed file has correct status and timestamps
        completed_files = temp_database.get_files_by_status(ProcessingStatus.COMPLETED)
        assert len(completed_files) == 1
        assert completed_files[0].processed_at is not None
        assert completed_files[0].error_message is None
    
    @pytest.mark.asyncio
    async def test_retry_logic_integration(self, integrated_processor_service,
                                         temp_database, mock_assistant_orchestrator,
                                         sample_file_infos):
        """Test retry logic integration with database and error handling."""
        # Insert test files into database
        temp_database.insert_files(sample_file_infos)
        
        # Mock transient failure followed by success
        mock_assistant_orchestrator.process_document_with_assistant.side_effect = [
            ProcessingResult(success=False, error_message="Transient error"),
            ProcessingResult(success=True, notion_page_id="page_123", processing_time=1.0)
        ]
        
        # Process document
        result = await integrated_processor_service.process_next_document()
        
        # Verify eventual success
        assert result is not None
        assert result.success is True
        assert result.notion_page_id == "page_123"
        
        # Verify retry statistics
        stats = integrated_processor_service.get_processing_stats()
        assert stats['retries_attempted'] == 1  # One retry was needed
        assert stats['successful'] == 1
        
        # Verify database shows successful completion
        summary = temp_database.get_processing_summary()
        assert summary['docx_files']['completed'] == 1
        assert summary['docx_files']['failed'] == 0
    
    @pytest.mark.asyncio
    async def test_context_reset_integration(self, integrated_processor_service,
                                           temp_database, mock_assistant_orchestrator,
                                           sample_file_infos):
        """Test assistant context reset integration between document processing."""
        # Insert test files into database
        temp_database.insert_files(sample_file_infos)
        
        # Mock successful processing
        mock_assistant_orchestrator.process_document_with_assistant.return_value = ProcessingResult(
            success=True,
            notion_page_id="notion_page_123",
            processing_time=1.0
        )
        
        # Process multiple documents
        for i in range(2):
            result = await integrated_processor_service.process_next_document()
            assert result is not None
            assert result.success is True
        
        # Verify context was reset between documents
        assert mock_assistant_orchestrator.reset_context.call_count == 2
        
        # Verify both documents were processed successfully
        summary = temp_database.get_processing_summary()
        assert summary['docx_files']['completed'] == 2
        assert summary['docx_files']['pending'] == 1
    
    @pytest.mark.asyncio
    async def test_processing_pipeline_with_no_files(self, integrated_processor_service,
                                                   temp_database):
        """Test processing pipeline behavior when no files are available."""
        # Don't insert any files - database should be empty
        
        # Attempt to process next document
        result = await integrated_processor_service.process_next_document()
        
        # Should return None when no files available
        assert result is None
        
        # Verify statistics remain at zero
        stats = integrated_processor_service.get_processing_stats()
        assert stats['total_processed'] == 0
        assert stats['successful'] == 0
        assert stats['failed'] == 0
    
    @pytest.mark.asyncio
    async def test_concurrent_processing_safety(self, integrated_processor_service,
                                              temp_database, mock_assistant_orchestrator,
                                              sample_file_infos):
        """Test that the processing pipeline handles concurrent access safely."""
        # Insert test files into database
        temp_database.insert_files(sample_file_infos)
        
        # Mock processing with delay to simulate concurrent access
        async def delayed_processing(*args, **kwargs):
            await asyncio.sleep(0.1)
            return ProcessingResult(success=True, notion_page_id="page_123", processing_time=0.1)
        
        mock_assistant_orchestrator.process_document_with_assistant.side_effect = delayed_processing
        
        # Attempt concurrent processing (should be safe due to database locking)
        tasks = [
            integrated_processor_service.process_next_document(),
            integrated_processor_service.process_next_document()
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # At least one should succeed, others might return None (no files) or succeed
        successful_results = [r for r in results if isinstance(r, ProcessingResult) and r.success]
        none_results = [r for r in results if r is None]
        
        # Should have processed at least one file successfully
        assert len(successful_results) >= 1
        
        # Total results should account for all tasks
        assert len(successful_results) + len(none_results) == len(tasks)


if __name__ == "__main__":
    pytest.main([__file__])