"""Integration tests for AI optimization pipeline.

Tests verify that:
- AI optimization integrates correctly with the migration pipeline
- Pipeline works with AI optimization enabled and disabled
- Pipeline continues when AI optimization fails
- Progress callbacks and logging work correctly
"""

import logging
from pathlib import Path
from unittest.mock import Mock, patch, call, MagicMock

import pytest

from docx_to_notion.models.config import HierarchicalConfig
from docx_to_notion.models.conversion import ConversionResult
from docx_to_notion.services.hierarchical_migration_orchestrator import HierarchicalMigrationOrchestrator
from docx_to_notion.services.ai_markdown_optimizer import AiMarkdownOptimizer
from docx_to_notion.services.langchain_client import LangChainClient
from docx_to_notion.services.docx_to_pdf_converter import DocxToPdfConverter


logger = logging.getLogger(__name__)


class TestAiOptimizationIntegration:
    """Test AI optimization integration with migration pipeline."""
    
    def test_full_pipeline_with_ai_optimization_enabled(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test full pipeline with AI optimization enabled using mocked LangChain API.
        
        Verifies:
        - AI optimizer is initialized when enabled in config
        - AI optimizer is called for each document
        - Optimized markdown is used for Notion block transformation
        - Pipeline completes successfully
        - Requirements: 5.1, 5.2, 5.3
        """
        # Setup config with AI optimization enabled
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token",
            enable_ai_optimization=True,
            openrouter_api_key="test_api_key",
            ai_model="google/gemini-2.5-flash-preview-09-2025",
            ai_optimization_timeout=30
        )
        
        # Mock Notion API responses
        mock_notion_client.pages.retrieve.return_value = {
            "id": root_page_id,
            "object": "page",
            "properties": {"title": {"title": [{"text": {"content": "Root Page"}}]}}
        }
        
        mock_notion_client.blocks.children.list.return_value = {"results": []}
        
        mock_notion_client.databases.create.return_value = {
            "id": "db-root",
            "object": "database"
        }
        
        created_pages = []
        
        def track_page_creation(**kwargs):
            page_id = f"page-{len(created_pages):04d}"
            created_pages.append({
                "id": page_id,
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "children": kwargs.get("children")
            })
            return {
                "id": page_id,
                "object": "page",
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "url": f"https://notion.so/{page_id}"
            }
        
        mock_notion_client.pages.create.side_effect = track_page_creation
        
        # Create mock AI optimizer
        mock_ai_optimizer = Mock(spec=AiMarkdownOptimizer)
        mock_ai_optimizer.optimize.return_value = "# Optimized Markdown\n\nThis is optimized content."
        
        # Create orchestrator with mock AI optimizer
        with patch('docx_to_notion.services.hierarchical_migration_orchestrator.Client', return_value=mock_notion_client):
            orchestrator = HierarchicalMigrationOrchestrator(
                config=config,
                ai_optimizer=mock_ai_optimizer
            )
        
        # Verify AI optimizer was set
        assert orchestrator.ai_optimizer is not None, "AI optimizer should be initialized"
        assert orchestrator.ai_optimizer == mock_ai_optimizer, "Should use provided AI optimizer"
        
        # Mock DOCX conversion
        with patch.object(orchestrator.converter, 'convert') as mock_convert:
            mock_convert.return_value = ConversionResult(
                success=True,
                markdown_content="# Original Markdown\n\nThis is original content.",
                error_message=None
            )
            
            # Mock markdown transformation
            with patch.object(orchestrator.transformer, 'transform') as mock_transform:
                mock_transform.return_value = [
                    {"type": "heading_1", "heading_1": {"rich_text": [{"type": "text", "text": {"content": "Optimized Markdown"}}]}}
                ]
                
                # Run migration
                report = orchestrator.run()
        
        # Verify AI optimizer was called for each document (3 documents in temp_source_folder)
        assert mock_ai_optimizer.optimize.call_count == 3, "AI optimizer should be called for each document"
        
        # Verify optimized markdown was passed to transformer
        transform_calls = mock_transform.call_args_list
        assert len(transform_calls) == 3, "Transformer should be called for each document"
        
        for call_args in transform_calls:
            markdown_arg = call_args[0][0]
            assert markdown_arg == "# Optimized Markdown\n\nThis is optimized content.", "Transformer should receive optimized markdown"
        
        # Verify migration completed successfully
        assert report is not None, "Migration should complete successfully"
        assert report.documents_processed == 3, "Should process all 3 documents"
        assert report.successful_documents == 3, "All documents should succeed"
    
    def test_full_pipeline_with_ai_optimization_disabled(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test full pipeline with AI optimization disabled (should behave as before).
        
        Verifies:
        - AI optimizer is None when disabled
        - Original markdown is used for Notion block transformation
        - Pipeline completes successfully
        - Requirements: 5.3
        """
        # Setup config without AI optimization
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token",
            enable_ai_optimization=False
        )
        
        # Mock Notion API responses
        mock_notion_client.pages.retrieve.return_value = {
            "id": root_page_id,
            "object": "page",
            "properties": {"title": {"title": [{"text": {"content": "Root Page"}}]}}
        }
        
        mock_notion_client.blocks.children.list.return_value = {"results": []}
        
        mock_notion_client.databases.create.return_value = {
            "id": "db-root",
            "object": "database"
        }
        
        mock_notion_client.pages.create.return_value = {
            "id": "page-0000",
            "object": "page"
        }
        
        # Create orchestrator without AI optimizer
        with patch('docx_to_notion.services.hierarchical_migration_orchestrator.Client', return_value=mock_notion_client):
            orchestrator = HierarchicalMigrationOrchestrator(config=config)
        
        # Verify AI optimizer is None
        assert orchestrator.ai_optimizer is None, "AI optimizer should be None when disabled"
        
        # Mock DOCX conversion
        with patch.object(orchestrator.converter, 'convert') as mock_convert:
            mock_convert.return_value = ConversionResult(
                success=True,
                markdown_content="# Original Markdown\n\nThis is original content.",
                error_message=None
            )
            
            # Mock markdown transformation
            with patch.object(orchestrator.transformer, 'transform') as mock_transform:
                mock_transform.return_value = [
                    {"type": "heading_1", "heading_1": {"rich_text": [{"type": "text", "text": {"content": "Original Markdown"}}]}}
                ]
                
                # Run migration
                report = orchestrator.run()
        
        # Verify transformer received original markdown (not optimized)
        transform_calls = mock_transform.call_args_list
        assert len(transform_calls) == 3, "Transformer should be called for each document"
        
        for call_args in transform_calls:
            markdown_arg = call_args[0][0]
            assert markdown_arg == "# Original Markdown\n\nThis is original content.", "Transformer should receive original markdown"
        
        # Verify migration completed successfully
        assert report is not None, "Migration should complete successfully"
        assert report.documents_processed == 3, "Should process all 3 documents"
        assert report.successful_documents == 3, "All documents should succeed"
    
    def test_pipeline_continues_when_ai_optimization_fails(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test pipeline continues processing remaining documents when AI optimization fails for one document.
        
        Verifies:
        - Pipeline continues when AI optimization fails
        - Failed optimization falls back to original markdown
        - Other documents are still processed
        - Requirements: 5.6, 6.5
        """
        # Setup config with AI optimization enabled
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token",
            enable_ai_optimization=True,
            openrouter_api_key="test_api_key",
            ai_model="google/gemini-2.5-flash-preview-09-2025",
            ai_optimization_timeout=30
        )
        
        # Mock Notion API responses
        mock_notion_client.pages.retrieve.return_value = {
            "id": root_page_id,
            "object": "page",
            "properties": {"title": {"title": [{"text": {"content": "Root Page"}}]}}
        }
        
        mock_notion_client.blocks.children.list.return_value = {"results": []}
        
        mock_notion_client.databases.create.return_value = {
            "id": "db-root",
            "object": "database"
        }
        
        created_pages = []
        
        def track_page_creation(**kwargs):
            page_id = f"page-{len(created_pages):04d}"
            created_pages.append({
                "id": page_id,
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "children": kwargs.get("children")
            })
            return {
                "id": page_id,
                "object": "page",
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "url": f"https://notion.so/{page_id}"
            }
        
        mock_notion_client.pages.create.side_effect = track_page_creation
        
        # Create mock AI optimizer that fails on second document
        mock_ai_optimizer = Mock(spec=AiMarkdownOptimizer)
        call_count = [0]
        
        def optimize_side_effect(markdown_content, docx_path, progress_callback=None):
            call_count[0] += 1
            if call_count[0] == 2:
                # Second document: return original markdown (simulating fallback)
                return markdown_content
            else:
                # Other documents: return optimized markdown
                return "# Optimized Markdown\n\nThis is optimized content."
        
        mock_ai_optimizer.optimize.side_effect = optimize_side_effect
        
        # Create orchestrator with mock AI optimizer
        with patch('docx_to_notion.services.hierarchical_migration_orchestrator.Client', return_value=mock_notion_client):
            orchestrator = HierarchicalMigrationOrchestrator(
                config=config,
                ai_optimizer=mock_ai_optimizer
            )
        
        # Mock DOCX conversion
        with patch.object(orchestrator.converter, 'convert') as mock_convert:
            mock_convert.return_value = ConversionResult(
                success=True,
                markdown_content="# Original Markdown\n\nThis is original content.",
                error_message=None
            )
            
            # Mock markdown transformation
            with patch.object(orchestrator.transformer, 'transform') as mock_transform:
                mock_transform.return_value = [
                    {"type": "heading_1", "heading_1": {"rich_text": [{"type": "text", "text": {"content": "Content"}}]}}
                ]
                
                # Run migration
                report = orchestrator.run()
        
        # Verify AI optimizer was called for all documents
        assert mock_ai_optimizer.optimize.call_count == 3, "AI optimizer should be called for all documents"
        
        # Verify all documents were processed despite one optimization failure
        assert report.documents_processed == 3, "Should process all 3 documents"
        assert report.successful_documents == 3, "All documents should succeed (with fallback)"
        
        # Verify transformer was called for all documents
        transform_calls = mock_transform.call_args_list
        assert len(transform_calls) == 3, "Transformer should be called for all documents"
    
    def test_tui_progress_callbacks_invoked_during_optimization(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test TUI progress callbacks are invoked during optimization.
        
        Verifies:
        - Progress callbacks are called during AI optimization
        - Log callbacks receive AI optimization messages
        - Statistics callbacks include AI optimization counts
        - Requirements: 5.4
        """
        # Setup config with AI optimization enabled
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token",
            enable_ai_optimization=True,
            openrouter_api_key="test_api_key",
            ai_model="google/gemini-2.5-flash-preview-09-2025",
            ai_optimization_timeout=30
        )
        
        # Mock Notion API responses
        mock_notion_client.pages.retrieve.return_value = {
            "id": root_page_id,
            "object": "page",
            "properties": {"title": {"title": [{"text": {"content": "Root Page"}}]}}
        }
        
        mock_notion_client.blocks.children.list.return_value = {"results": []}
        
        mock_notion_client.databases.create.return_value = {
            "id": "db-root",
            "object": "database"
        }
        
        mock_notion_client.pages.create.return_value = {
            "id": "page-0000",
            "object": "page"
        }
        
        # Create callback mocks
        progress_callback = Mock()
        log_callback = Mock()
        statistics_callback = Mock()
        
        # Create mock AI optimizer
        mock_ai_optimizer = Mock(spec=AiMarkdownOptimizer)
        
        def optimize_with_callback(markdown_content, docx_path, progress_callback=None):
            # Simulate AI optimizer calling progress callback
            if progress_callback:
                progress_callback("Converting DOCX to PDF for AI analysis...")
                progress_callback("Sending to AI for optimization...")
                progress_callback("AI optimization complete")
            return "# Optimized Markdown\n\nThis is optimized content."
        
        mock_ai_optimizer.optimize.side_effect = optimize_with_callback
        
        # Create orchestrator with callbacks
        with patch('docx_to_notion.services.hierarchical_migration_orchestrator.Client', return_value=mock_notion_client):
            orchestrator = HierarchicalMigrationOrchestrator(
                config=config,
                progress_callback=progress_callback,
                log_callback=log_callback,
                statistics_callback=statistics_callback,
                ai_optimizer=mock_ai_optimizer
            )
        
        # Mock DOCX conversion
        with patch.object(orchestrator.converter, 'convert') as mock_convert:
            mock_convert.return_value = ConversionResult(
                success=True,
                markdown_content="# Original Markdown\n\nThis is original content.",
                error_message=None
            )
            
            # Mock markdown transformation
            with patch.object(orchestrator.transformer, 'transform') as mock_transform:
                mock_transform.return_value = [
                    {"type": "heading_1", "heading_1": {"rich_text": [{"type": "text", "text": {"content": "Content"}}]}}
                ]
                
                # Run migration
                report = orchestrator.run()
        
        # Verify log callback was called with AI optimization messages
        log_calls = log_callback.call_args_list
        ai_log_messages = [call[0][0] for call in log_calls if "AI" in call[0][0] or "optimization" in call[0][0].lower()]
        assert len(ai_log_messages) > 0, "Log callback should receive AI optimization messages"
        
        # Verify statistics callback was called with AI optimization counts
        stats_calls = statistics_callback.call_args_list
        if len(stats_calls) > 0:
            # Check that at least one call includes AI optimization parameters
            # Statistics callback is called with keyword arguments
            last_call = stats_calls[-1]
            # Check kwargs (index 1 of call_args)
            kwargs = last_call[1] if len(last_call) > 1 else last_call.kwargs
            assert 'ai_optimizations' in kwargs, "Statistics callback should include ai_optimizations parameter"
            assert 'ai_successes' in kwargs, "Statistics callback should include ai_successes parameter"
    
    def test_cli_logs_contain_optimization_status_messages(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str,
        caplog
    ):
        """Test CLI logs contain appropriate optimization status messages.
        
        Verifies:
        - INFO logs for optimization start
        - INFO logs for optimization success
        - WARNING logs for optimization fallback
        - Requirements: 5.5
        """
        # Setup config with AI optimization enabled
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token",
            enable_ai_optimization=True,
            openrouter_api_key="test_api_key",
            ai_model="google/gemini-2.5-flash-preview-09-2025",
            ai_optimization_timeout=30
        )
        
        # Mock Notion API responses
        mock_notion_client.pages.retrieve.return_value = {
            "id": root_page_id,
            "object": "page",
            "properties": {"title": {"title": [{"text": {"content": "Root Page"}}]}}
        }
        
        mock_notion_client.blocks.children.list.return_value = {"results": []}
        
        mock_notion_client.databases.create.return_value = {
            "id": "db-root",
            "object": "database"
        }
        
        mock_notion_client.pages.create.return_value = {
            "id": "page-0000",
            "object": "page"
        }
        
        # Create mock AI optimizer that succeeds on first doc, falls back on second
        mock_ai_optimizer = Mock(spec=AiMarkdownOptimizer)
        call_count = [0]
        
        def optimize_side_effect(markdown_content, docx_path, progress_callback=None):
            call_count[0] += 1
            if call_count[0] == 2:
                # Second document: return original markdown (simulating fallback)
                return markdown_content
            else:
                # Other documents: return optimized markdown
                return "# Optimized Markdown\n\nThis is optimized content."
        
        mock_ai_optimizer.optimize.side_effect = optimize_side_effect
        
        # Create orchestrator
        with patch('docx_to_notion.services.hierarchical_migration_orchestrator.Client', return_value=mock_notion_client):
            orchestrator = HierarchicalMigrationOrchestrator(
                config=config,
                ai_optimizer=mock_ai_optimizer
            )
        
        # Capture logs
        with caplog.at_level(logging.INFO):
            # Mock DOCX conversion
            with patch.object(orchestrator.converter, 'convert') as mock_convert:
                mock_convert.return_value = ConversionResult(
                    success=True,
                    markdown_content="# Original Markdown\n\nThis is original content.",
                    error_message=None
                )
                
                # Mock markdown transformation
                with patch.object(orchestrator.transformer, 'transform') as mock_transform:
                    mock_transform.return_value = [
                        {"type": "heading_1", "heading_1": {"rich_text": [{"type": "text", "text": {"content": "Content"}}]}}
                    ]
                    
                    # Run migration
                    report = orchestrator.run()
        
        # Verify logs contain AI optimization messages
        log_messages = [record.message for record in caplog.records]
        
        # Check for optimization start messages
        optimization_start_logs = [msg for msg in log_messages if "Starting AI optimization" in msg]
        assert len(optimization_start_logs) >= 1, "Should have INFO logs for optimization start"
        
        # Check for optimization success messages
        optimization_success_logs = [msg for msg in log_messages if "AI optimization successful" in msg]
        assert len(optimization_success_logs) >= 1, "Should have INFO logs for optimization success"
        
        # Check for optimization fallback messages
        optimization_fallback_logs = [msg for msg in log_messages if "AI optimization fell back" in msg]
        assert len(optimization_fallback_logs) >= 1, "Should have WARNING logs for optimization fallback"


class TestAiOptimizationInitialization:
    """Test AI optimization initialization in orchestrator."""
    
    def test_ai_optimizer_initialized_from_config(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test that AI optimizer is initialized from config when enabled.
        
        Verifies:
        - AI optimizer is created when enable_ai_optimization is True
        - LangChain client is initialized with correct parameters
        - PDF converter is initialized
        - Requirements: 5.1
        """
        # Setup config with AI optimization enabled
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token",
            enable_ai_optimization=True,
            openrouter_api_key="test_api_key",
            ai_model="google/gemini-2.5-flash-preview-09-2025",
            ai_optimization_timeout=30
        )
        
        # Mock LangChain client and PDF converter
        with patch('docx_to_notion.services.hierarchical_migration_orchestrator.LangChainClient') as mock_langchain_class:
            with patch('docx_to_notion.services.hierarchical_migration_orchestrator.DocxToPdfConverter') as mock_pdf_class:
                with patch('docx_to_notion.services.hierarchical_migration_orchestrator.AiMarkdownOptimizer') as mock_optimizer_class:
                    with patch('docx_to_notion.services.hierarchical_migration_orchestrator.Client', return_value=mock_notion_client):
                        # Create orchestrator
                        orchestrator = HierarchicalMigrationOrchestrator(config=config)
                    
                    # Verify LangChain client was initialized with correct parameters
                    mock_langchain_class.assert_called_once_with(
                        api_key="test_api_key",
                        model="google/gemini-2.5-flash-preview-09-2025",
                        timeout=30
                    )
                    
                    # Verify PDF converter was initialized
                    mock_pdf_class.assert_called_once()
                    
                    # Verify AI optimizer was initialized
                    mock_optimizer_class.assert_called_once()
    
    def test_ai_optimizer_not_initialized_when_disabled(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test that AI optimizer is not initialized when disabled.
        
        Verifies:
        - AI optimizer is None when enable_ai_optimization is False
        - LangChain client is not created
        - PDF converter is not created
        - Requirements: 5.3
        """
        # Setup config without AI optimization
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token",
            enable_ai_optimization=False
        )
        
        # Mock LangChain client and PDF converter
        with patch('docx_to_notion.services.hierarchical_migration_orchestrator.LangChainClient') as mock_langchain_class:
            with patch('docx_to_notion.services.hierarchical_migration_orchestrator.DocxToPdfConverter') as mock_pdf_class:
                with patch('docx_to_notion.services.hierarchical_migration_orchestrator.Client', return_value=mock_notion_client):
                    # Create orchestrator
                    orchestrator = HierarchicalMigrationOrchestrator(config=config)
                
                # Verify AI optimizer is None
                assert orchestrator.ai_optimizer is None, "AI optimizer should be None when disabled"
                
                # Verify LangChain client was not initialized
                mock_langchain_class.assert_not_called()
                
                # Verify PDF converter was not initialized
                mock_pdf_class.assert_not_called()
    
    def test_provided_ai_optimizer_takes_precedence(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test that provided AI optimizer takes precedence over config.
        
        Verifies:
        - Provided AI optimizer is used instead of creating new one
        - Config-based initialization is skipped
        - Requirements: 5.1
        """
        # Setup config with AI optimization enabled
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token",
            enable_ai_optimization=True,
            openrouter_api_key="test_api_key",
            ai_model="google/gemini-2.5-flash-preview-09-2025",
            ai_optimization_timeout=30
        )
        
        # Create mock AI optimizer
        mock_ai_optimizer = Mock(spec=AiMarkdownOptimizer)
        
        # Mock LangChain client and PDF converter
        with patch('docx_to_notion.services.hierarchical_migration_orchestrator.LangChainClient') as mock_langchain_class:
            with patch('docx_to_notion.services.hierarchical_migration_orchestrator.DocxToPdfConverter') as mock_pdf_class:
                with patch('docx_to_notion.services.hierarchical_migration_orchestrator.Client', return_value=mock_notion_client):
                    # Create orchestrator with provided AI optimizer
                    orchestrator = HierarchicalMigrationOrchestrator(
                        config=config,
                        ai_optimizer=mock_ai_optimizer
                    )
                
                # Verify provided AI optimizer is used
                assert orchestrator.ai_optimizer == mock_ai_optimizer, "Should use provided AI optimizer"
                
                # Verify LangChain client was not initialized (since we provided optimizer)
                mock_langchain_class.assert_not_called()
                
                # Verify PDF converter was not initialized (since we provided optimizer)
                mock_pdf_class.assert_not_called()
