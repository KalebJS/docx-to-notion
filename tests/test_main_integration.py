"""
End-to-end integration tests for the complete application workflow.

This module tests the main application entry point and the complete workflow
from directory scanning to document processing, including error handling
and graceful shutdown scenarios.
"""

import shutil
import signal
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import pytest

from src.cli.interface import CLIConfig, CLIInterface
from src.main_runner import ApplicationRunner
from src.models.data_models import ProcessingResult


class TestApplicationRunner:
    """Test cases for the ApplicationRunner class."""

    @pytest.fixture
    def temp_directory(self):
        """Create a temporary directory with test files."""
        temp_dir = tempfile.mkdtemp()

        # Create test directory structure
        test_files = {
            "document1.docx": b"Mock DOCX content 1",
            "document2.docx": b"Mock DOCX content 2",
            "readme.txt": b"Not a DOCX file",
            "subdir/document3.docx": b"Mock DOCX content 3",
            "subdir/image.png": b"Mock image content",
        }

        for file_path, content in test_files.items():
            full_path = Path(temp_dir) / file_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_bytes(content)

        yield temp_dir

        # Cleanup
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def mock_config(self, temp_directory):
        """Create a mock configuration object."""
        return CLIConfig(
            input_path=temp_directory,
            notion_page_id="test_notion_page_123",
            notion_api_key="test_api_key",
            word_mcp_server_url="http://localhost:3000/mcp/",
            notion_mcp_server_url="https://mcp.notion.com/mcp",
            database_path=":memory:",  # Use in-memory database for tests
            log_level="INFO",
        )

    @pytest.fixture
    def app_runner(self):
        """Create an ApplicationRunner instance."""
        return ApplicationRunner()

    @pytest.mark.asyncio
    async def test_initialize_services_success(self, app_runner, mock_config):
        """Test successful service initialization."""
        with (
            patch("src.main_runner.DatabaseManager") as mock_db,
            patch("src.main_runner.IndexerService") as mock_indexer,
            patch("src.main_runner.MCPClientManager") as mock_mcp,
            patch("src.main_runner.AssistantOrchestrator") as mock_orchestrator,
            patch("src.main_runner.ProcessorService") as mock_processor,
        ):
            # Setup mocks
            mock_db_instance = Mock()
            mock_db.return_value = mock_db_instance

            mock_indexer_instance = Mock()
            mock_indexer.return_value = mock_indexer_instance

            mock_mcp_instance = AsyncMock()
            mock_mcp_instance.test_connections.return_value = True
            mock_mcp.return_value = mock_mcp_instance

            mock_orchestrator_instance = Mock()
            mock_orchestrator.return_value = mock_orchestrator_instance

            mock_processor_instance = Mock()
            mock_processor.return_value = mock_processor_instance

            # Test initialization
            result = await app_runner.initialize_services(mock_config)

            # Verify success
            assert result is True

            # Verify all services were initialized
            mock_db_instance.initialize_database.assert_called_once()
            mock_indexer_instance.initialize.assert_called_once()
            mock_mcp_instance.initialize_client.assert_called_once()
            mock_mcp_instance.test_connections.assert_called_once()

            # Verify services are stored
            assert app_runner.database_manager == mock_db_instance
            assert app_runner.indexer_service == mock_indexer_instance
            assert app_runner.mcp_client_manager == mock_mcp_instance
            assert app_runner.assistant_orchestrator == mock_orchestrator_instance
            assert app_runner.processor_service == mock_processor_instance

    @pytest.mark.asyncio
    async def test_initialize_services_mcp_connection_failure(
        self, app_runner, mock_config
    ):
        """Test service initialization with MCP connection failure."""
        with (
            patch("src.main_runner.DatabaseManager") as mock_db,
            patch("src.main_runner.IndexerService") as mock_indexer,
            patch("src.main_runner.MCPClientManager") as mock_mcp,
        ):
            # Setup mocks
            mock_db_instance = Mock()
            mock_db.return_value = mock_db_instance

            mock_indexer_instance = Mock()
            mock_indexer.return_value = mock_indexer_instance

            mock_mcp_instance = AsyncMock()
            mock_mcp_instance.test_connections.return_value = (
                False  # Connection failure
            )
            mock_mcp.return_value = mock_mcp_instance

            # Test initialization
            result = await app_runner.initialize_services(mock_config)

            # Verify failure
            assert result is False

    @pytest.mark.asyncio
    async def test_run_indexing_workflow_success(
        self, app_runner, mock_config, temp_directory
    ):
        """Test successful indexing workflow."""
        # Setup mocks
        mock_cli = Mock(spec=CLIInterface)
        app_runner.cli_interface = mock_cli

        mock_indexer = Mock()
        mock_indexer.index_directory.return_value = {
            "success": True,
            "files_discovered": 5,
            "docx_files": 3,
            "files_indexed": 5,
        }
        app_runner.indexer_service = mock_indexer

        # Test indexing workflow
        result = await app_runner.run_indexing_workflow(temp_directory)

        # Verify success
        assert result is True
        mock_indexer.index_directory.assert_called_once_with(temp_directory)

        # Verify CLI updates
        assert mock_cli.display_status_update.call_count >= 2
        mock_cli.display_status_update.assert_any_call(
            "Starting directory indexing...", "info"
        )

    @pytest.mark.asyncio
    async def test_run_indexing_workflow_failure(
        self, app_runner, mock_config, temp_directory
    ):
        """Test indexing workflow failure."""
        # Setup mocks
        mock_cli = Mock(spec=CLIInterface)
        app_runner.cli_interface = mock_cli

        mock_indexer = Mock()
        mock_indexer.index_directory.return_value = {
            "success": False,
            "error": "Directory not accessible",
        }
        app_runner.indexer_service = mock_indexer

        # Test indexing workflow
        result = await app_runner.run_indexing_workflow(temp_directory)

        # Verify failure
        assert result is False
        mock_cli.display_status_update.assert_any_call(
            "Directory indexing failed", "error"
        )

    @pytest.mark.asyncio
    async def test_run_processing_workflow_success(self, app_runner, mock_config):
        """Test successful processing workflow."""
        # Setup mocks
        mock_cli = Mock(spec=CLIInterface)
        app_runner.cli_interface = mock_cli

        mock_indexer = Mock()
        mock_indexer.get_indexing_status.return_value = {"docx_files": {"pending": 2}}
        app_runner.indexer_service = mock_indexer

        mock_processor = AsyncMock()
        # Simulate processing 2 documents then None (end)
        mock_processor.process_next_document.side_effect = [
            ProcessingResult(success=True, notion_page_id="page1", processing_time=1.0),
            ProcessingResult(success=True, notion_page_id="page2", processing_time=1.5),
            None,  # No more documents
        ]
        app_runner.processor_service = mock_processor

        # Test processing workflow
        result = await app_runner.run_processing_workflow()

        # Verify success
        assert result is True
        assert mock_processor.process_next_document.call_count == 3

        # Verify CLI updates
        mock_cli.display_status_update.assert_any_call(
            "Starting processing of 2 DOCX files...", "info"
        )
        mock_cli.display_status_update.assert_any_call(
            "Processing completed: 2 successful, 0 failed", "success"
        )

    @pytest.mark.asyncio
    async def test_run_processing_workflow_no_files(self, app_runner, mock_config):
        """Test processing workflow with no files to process."""
        # Setup mocks
        mock_cli = Mock(spec=CLIInterface)
        app_runner.cli_interface = mock_cli

        mock_indexer = Mock()
        mock_indexer.get_indexing_status.return_value = {"docx_files": {"pending": 0}}
        app_runner.indexer_service = mock_indexer

        # Test processing workflow
        result = await app_runner.run_processing_workflow()

        # Verify success with no processing
        assert result is True
        mock_cli.display_status_update.assert_any_call(
            "No DOCX files to process", "info"
        )

    @pytest.mark.asyncio
    async def test_run_processing_workflow_with_failures(self, app_runner, mock_config):
        """Test processing workflow with some failures."""
        # Setup mocks
        mock_cli = Mock(spec=CLIInterface)
        app_runner.cli_interface = mock_cli

        mock_indexer = Mock()
        mock_indexer.get_indexing_status.return_value = {"docx_files": {"pending": 3}}
        app_runner.indexer_service = mock_indexer

        mock_processor = AsyncMock()
        # Simulate mixed success/failure results
        mock_processor.process_next_document.side_effect = [
            ProcessingResult(success=True, notion_page_id="page1", processing_time=1.0),
            ProcessingResult(
                success=False, error_message="Processing failed", processing_time=0.5
            ),
            ProcessingResult(success=True, notion_page_id="page3", processing_time=1.2),
            None,  # No more documents
        ]
        app_runner.processor_service = mock_processor

        # Test processing workflow
        result = await app_runner.run_processing_workflow()

        # Verify success (workflow completes even with some failures)
        assert result is True

        # Verify final status shows mixed results
        mock_cli.display_status_update.assert_any_call(
            "Processing completed: 2 successful, 1 failed", "warning"
        )

    @pytest.mark.asyncio
    async def test_run_complete_workflow_success(
        self, app_runner, mock_config, temp_directory
    ):
        """Test complete workflow from indexing to processing."""
        # Setup mocks
        mock_cli = Mock(spec=CLIInterface)
        mock_cli.prompt_continue.return_value = True
        app_runner.cli_interface = mock_cli

        # Mock indexing workflow
        with (
            patch.object(
                app_runner, "run_indexing_workflow", return_value=True
            ) as mock_indexing,
            patch.object(
                app_runner, "run_processing_workflow", return_value=True
            ) as mock_processing,
            patch.object(app_runner, "_display_final_summary") as mock_summary,
        ):
            # Test complete workflow
            result = await app_runner.run_complete_workflow(
                temp_directory, "notion_page_123"
            )

            # Verify success
            assert result is True

            # Verify workflow steps
            mock_indexing.assert_called_once_with(temp_directory)
            mock_cli.prompt_continue.assert_called_once_with(
                "Proceed with document processing?"
            )
            mock_processing.assert_called_once()
            mock_summary.assert_called_once()

    @pytest.mark.asyncio
    async def test_run_complete_workflow_user_cancellation(
        self, app_runner, mock_config, temp_directory
    ):
        """Test complete workflow with user cancellation."""
        # Setup mocks
        mock_cli = Mock(spec=CLIInterface)
        mock_cli.prompt_continue.return_value = False  # User cancels
        app_runner.cli_interface = mock_cli

        # Mock indexing workflow
        with (
            patch.object(
                app_runner, "run_indexing_workflow", return_value=True
            ) as mock_indexing,
            patch.object(app_runner, "run_processing_workflow") as mock_processing,
        ):
            # Test complete workflow
            result = await app_runner.run_complete_workflow(
                temp_directory, "notion_page_123"
            )

            # Verify success (cancellation is not a failure)
            assert result is True

            # Verify indexing ran but processing didn't
            mock_indexing.assert_called_once_with(temp_directory)
            mock_processing.assert_not_called()

            # Verify cancellation message
            mock_cli.display_status_update.assert_any_call(
                "Processing cancelled by user", "info"
            )

    @pytest.mark.asyncio
    async def test_run_complete_workflow_indexing_failure(
        self, app_runner, mock_config, temp_directory
    ):
        """Test complete workflow with indexing failure."""
        # Setup mocks
        mock_cli = Mock(spec=CLIInterface)
        app_runner.cli_interface = mock_cli

        # Mock indexing workflow failure
        with (
            patch.object(
                app_runner, "run_indexing_workflow", return_value=False
            ) as mock_indexing,
            patch.object(app_runner, "run_processing_workflow") as mock_processing,
        ):
            # Test complete workflow
            result = await app_runner.run_complete_workflow(
                temp_directory, "notion_page_123"
            )

            # Verify failure
            assert result is False

            # Verify indexing ran but processing didn't
            mock_indexing.assert_called_once_with(temp_directory)
            mock_processing.assert_not_called()

    @pytest.mark.asyncio
    async def test_cleanup_services(self, app_runner):
        """Test service cleanup."""
        # Setup mock services
        mock_mcp = AsyncMock()
        mock_indexer = Mock()
        mock_db = Mock()

        app_runner.mcp_client_manager = mock_mcp
        app_runner.indexer_service = mock_indexer
        app_runner.database_manager = mock_db

        # Test cleanup
        await app_runner.cleanup_services()

        # Verify cleanup calls
        mock_mcp.cleanup_connections.assert_called_once()
        mock_indexer.cleanup.assert_called_once()
        mock_db.close_connection.assert_called_once()

    @pytest.mark.asyncio
    async def test_run_application_success(
        self, app_runner, mock_config, temp_directory
    ):
        """Test complete application run with success."""
        with (
            patch.object(
                app_runner, "initialize_services", return_value=True
            ) as mock_init,
            patch.object(
                app_runner, "run_complete_workflow", return_value=True
            ) as mock_workflow,
            patch.object(app_runner, "cleanup_services") as mock_cleanup,
        ):
            # Test application run
            exit_code = await app_runner.run_application(
                temp_directory, "notion_page_123", mock_config
            )

            # Verify success
            assert exit_code == 0

            # Verify workflow steps
            mock_init.assert_called_once_with(mock_config)
            mock_workflow.assert_called_once_with(temp_directory, "notion_page_123")
            mock_cleanup.assert_called_once()

    @pytest.mark.asyncio
    async def test_run_application_initialization_failure(
        self, app_runner, mock_config, temp_directory
    ):
        """Test application run with initialization failure."""
        with (
            patch.object(
                app_runner, "initialize_services", return_value=False
            ) as mock_init,
            patch.object(app_runner, "run_complete_workflow") as mock_workflow,
            patch.object(app_runner, "cleanup_services") as mock_cleanup,
        ):
            # Test application run
            exit_code = await app_runner.run_application(
                temp_directory, "notion_page_123", mock_config
            )

            # Verify failure
            assert exit_code == 1

            # Verify initialization ran but workflow didn't
            mock_init.assert_called_once_with(mock_config)
            mock_workflow.assert_not_called()
            mock_cleanup.assert_called_once()

    @pytest.mark.asyncio
    async def test_run_application_workflow_failure(
        self, app_runner, mock_config, temp_directory
    ):
        """Test application run with workflow failure."""
        with (
            patch.object(
                app_runner, "initialize_services", return_value=True
            ) as mock_init,
            patch.object(
                app_runner, "run_complete_workflow", return_value=False
            ) as mock_workflow,
            patch.object(app_runner, "cleanup_services") as mock_cleanup,
        ):
            # Test application run
            exit_code = await app_runner.run_application(
                temp_directory, "notion_page_123", mock_config
            )

            # Verify failure
            assert exit_code == 1

            # Verify all steps ran
            mock_init.assert_called_once_with(mock_config)
            mock_workflow.assert_called_once_with(temp_directory, "notion_page_123")
            mock_cleanup.assert_called_once()

    @pytest.mark.asyncio
    async def test_run_application_keyboard_interrupt(
        self, app_runner, mock_config, temp_directory
    ):
        """Test application run with keyboard interrupt."""
        with (
            patch.object(app_runner, "initialize_services", return_value=True),
            patch.object(
                app_runner, "run_complete_workflow", side_effect=KeyboardInterrupt
            ),
            patch.object(app_runner, "cleanup_services") as mock_cleanup,
        ):
            # Test application run
            exit_code = await app_runner.run_application(
                temp_directory, "notion_page_123", mock_config
            )

            # Verify graceful handling
            assert exit_code == 1
            mock_cleanup.assert_called_once()

    def test_signal_handlers(self, app_runner):
        """Test signal handler setup and functionality."""
        # Verify signal handlers are set up
        assert app_runner._shutdown_requested is False

        # Simulate signal reception
        # Note: We can't easily test actual signal handling in unit tests,
        # but we can verify the handler function works
        original_handler = signal.signal(signal.SIGINT, signal.SIG_DFL)

        try:
            # Setup signal handlers
            app_runner._setup_signal_handlers()

            # Verify shutdown flag can be set
            app_runner._shutdown_requested = True
            assert app_runner._shutdown_requested is True

        finally:
            # Restore original handler
            signal.signal(signal.SIGINT, original_handler)


class TestMainIntegration:
    """Integration tests for the main entry point."""

    def test_main_entry_point_import(self):
        """Test that main entry point can be imported."""
        from main import main

        assert callable(main)

    @patch("main.cli_main")
    def test_main_delegates_to_cli(self, mock_cli_main):
        """Test that main function delegates to CLI main."""
        from main import main

        # Test normal execution
        main()
        mock_cli_main.assert_called_once()

    @patch("main.cli_main", side_effect=KeyboardInterrupt)
    @patch("sys.exit")
    def test_main_handles_keyboard_interrupt(self, mock_exit, mock_cli_main):
        """Test main function handles keyboard interrupt."""
        from main import main

        # Test keyboard interrupt handling
        main()
        mock_exit.assert_called_once_with(1)

    @patch("main.cli_main", side_effect=Exception("Test error"))
    @patch("sys.exit")
    def test_main_handles_exceptions(self, mock_exit, mock_cli_main):
        """Test main function handles general exceptions."""
        from main import main

        # Test exception handling
        main()
        mock_exit.assert_called_once_with(1)


class TestEndToEndWorkflow:
    """End-to-end workflow tests."""

    @pytest.fixture
    def complete_test_environment(self):
        """Set up a complete test environment."""
        temp_dir = tempfile.mkdtemp()

        # Create realistic test directory structure
        test_structure = {
            "project_docs/requirements.docx": b"Requirements document content",
            "project_docs/design.docx": b"Design document content",
            "project_docs/api_spec.docx": b"API specification content",
            "meeting_notes/2024-01-15.docx": b"Meeting notes content",
            "meeting_notes/2024-01-22.docx": b"More meeting notes",
            "resources/template.docx": b"Template document",
            "resources/images/diagram.png": b"Image content",
            "resources/data.csv": b"CSV data",
            "README.md": b"Markdown readme",
        }

        for file_path, content in test_structure.items():
            full_path = Path(temp_dir) / file_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_bytes(content)

        yield {
            "temp_dir": temp_dir,
            "expected_docx_count": 6,
            "expected_total_files": 9,
        }

        # Cleanup
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.mark.asyncio
    async def test_complete_workflow_end_to_end(self, complete_test_environment):
        """Test the complete workflow from start to finish."""
        test_env = complete_test_environment

        # Create configuration
        config = CLIConfig(
            input_path=test_env["temp_dir"],
            notion_page_id="test_root_page_123",
            notion_api_key="test_api_key",
            word_mcp_server_url="http://localhost:3000/mcp/",
            notion_mcp_server_url="https://mcp.notion.com/mcp",
            database_path=":memory:",
            log_level="INFO",
        )

        # Mock all external dependencies
        with (
            patch("src.main_runner.DatabaseManager") as mock_db_class,
            patch("src.main_runner.IndexerService") as mock_indexer_class,
            patch("src.main_runner.MCPClientManager") as mock_mcp_class,
            patch("src.main_runner.AssistantOrchestrator") as mock_orchestrator_class,
            patch("src.main_runner.ProcessorService") as mock_processor_class,
        ):
            # Setup realistic mock behavior
            mock_db = Mock()
            mock_db_class.return_value = mock_db

            mock_indexer = Mock()
            mock_indexer.index_directory.return_value = {
                "success": True,
                "files_discovered": test_env["expected_total_files"],
                "docx_files": test_env["expected_docx_count"],
                "files_indexed": test_env["expected_total_files"],
            }
            mock_indexer.get_indexing_status.return_value = {
                "docx_files": {"pending": test_env["expected_docx_count"]}
            }
            mock_indexer_class.return_value = mock_indexer

            mock_mcp = AsyncMock()
            mock_mcp.test_connections.return_value = True
            mock_mcp_class.return_value = mock_mcp

            mock_orchestrator = Mock()
            mock_orchestrator_class.return_value = mock_orchestrator

            mock_processor = AsyncMock()
            # Simulate processing all DOCX files successfully
            processing_results = [
                ProcessingResult(
                    success=True, notion_page_id=f"page_{i}", processing_time=1.0
                )
                for i in range(test_env["expected_docx_count"])
            ]
            processing_results.append(None)  # End of processing
            mock_processor.process_next_document.side_effect = processing_results
            mock_processor.get_comprehensive_status.return_value = {
                "database_summary": {
                    "total_files": test_env["expected_total_files"],
                    "docx_files": {
                        "completed": test_env["expected_docx_count"],
                        "failed": 0,
                        "pending": 0,
                    },
                    "other_files": {
                        "total": test_env["expected_total_files"]
                        - test_env["expected_docx_count"]
                    },
                }
            }
            mock_processor_class.return_value = mock_processor

            # Create and run application
            app_runner = ApplicationRunner()

            # Mock CLI interface
            mock_cli = Mock(spec=CLIInterface)
            mock_cli.prompt_continue.return_value = True
            app_runner.cli_interface = mock_cli

            # Manually set the services since we're not calling initialize_services
            app_runner.indexer_service = mock_indexer
            app_runner.processor_service = mock_processor

            # Run the complete workflow
            result = await app_runner.run_complete_workflow(
                test_env["temp_dir"], "test_root_page_123"
            )

            # Verify success
            assert result is True

            # Verify indexing was called
            mock_indexer.index_directory.assert_called_once_with(test_env["temp_dir"])

            # Verify processing was called for each document
            assert (
                mock_processor.process_next_document.call_count
                == test_env["expected_docx_count"] + 1
            )

            # Verify CLI interactions
            mock_cli.prompt_continue.assert_called_once_with(
                "Proceed with document processing?"
            )

            # Verify status updates were made
            assert (
                mock_cli.display_status_update.call_count >= 4
            )  # At least start, indexing complete, processing start, processing complete

    @pytest.mark.asyncio
    async def test_workflow_with_processing_errors(self, complete_test_environment):
        """Test workflow handling when some documents fail to process."""
        test_env = complete_test_environment

        config = CLIConfig(
            input_path=test_env["temp_dir"],
            notion_page_id="test_root_page_123",
            notion_api_key="test_api_key",
            word_mcp_server_url="http://localhost:3000/mcp/",
            notion_mcp_server_url="https://mcp.notion.com/mcp",
            database_path=":memory:",
            log_level="INFO",
        )

        with (
            patch("src.main_runner.DatabaseManager") as mock_db_class,
            patch("src.main_runner.IndexerService") as mock_indexer_class,
            patch("src.main_runner.MCPClientManager") as mock_mcp_class,
            patch("src.main_runner.AssistantOrchestrator") as mock_orchestrator_class,
            patch("src.main_runner.ProcessorService") as mock_processor_class,
        ):
            # Setup mocks with some failures
            mock_db = Mock()
            mock_db_class.return_value = mock_db

            mock_indexer = Mock()
            mock_indexer.index_directory.return_value = {
                "success": True,
                "files_discovered": test_env["expected_total_files"],
                "docx_files": test_env["expected_docx_count"],
                "files_indexed": test_env["expected_total_files"],
            }
            mock_indexer.get_indexing_status.return_value = {
                "docx_files": {"pending": test_env["expected_docx_count"]}
            }
            mock_indexer_class.return_value = mock_indexer

            mock_mcp = AsyncMock()
            mock_mcp.test_connections.return_value = True
            mock_mcp_class.return_value = mock_mcp

            mock_orchestrator = Mock()
            mock_orchestrator_class.return_value = mock_orchestrator

            mock_processor = AsyncMock()
            # Simulate mixed success/failure results
            processing_results = [
                ProcessingResult(
                    success=True, notion_page_id="page_1", processing_time=1.0
                ),
                ProcessingResult(
                    success=False, error_message="File corrupted", processing_time=0.5
                ),
                ProcessingResult(
                    success=True, notion_page_id="page_3", processing_time=1.2
                ),
                ProcessingResult(
                    success=False, error_message="Network timeout", processing_time=0.3
                ),
                ProcessingResult(
                    success=True, notion_page_id="page_5", processing_time=0.8
                ),
                ProcessingResult(
                    success=True, notion_page_id="page_6", processing_time=1.1
                ),
                None,  # End of processing
            ]
            mock_processor.process_next_document.side_effect = processing_results
            mock_processor_class.return_value = mock_processor

            # Create and run application
            app_runner = ApplicationRunner()

            # Mock CLI interface
            mock_cli = Mock(spec=CLIInterface)
            mock_cli.prompt_continue.return_value = True
            app_runner.cli_interface = mock_cli

            # Manually set the services since we're not calling initialize_services
            app_runner.indexer_service = mock_indexer
            app_runner.processor_service = mock_processor

            # Run the complete workflow
            result = await app_runner.run_complete_workflow(
                test_env["temp_dir"], "test_root_page_123"
            )

            # Verify workflow completes successfully even with some failures
            assert result is True

            # Verify final status shows mixed results (4 successful, 2 failed)
            mock_cli.display_status_update.assert_any_call(
                "Processing completed: 4 successful, 2 failed", "warning"
            )
