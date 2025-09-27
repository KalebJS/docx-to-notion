"""
Unit tests for CLI interface module.
"""

import os
import tempfile
from unittest.mock import patch

from click.testing import CliRunner

from src.cli.interface import CLIConfig, CLIInterface, ProcessingSummary, main


class TestCLIInterface:
    """Test cases for CLIInterface class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.cli = CLIInterface()

    def test_load_environment_config_defaults(self):
        """Test loading environment config with default values."""
        with patch.dict(os.environ, {}, clear=True):
            config = self.cli.load_environment_config()

            assert config["notion_api_key"] is None
            assert config["word_mcp_server_url"] == "http://localhost:3000/mcp/"
            assert config["notion_mcp_server_url"] == "https://mcp.notion.com/mcp"
            assert config["database_path"] == "indexer.db"
            assert config["log_level"] == "INFO"

    def test_load_environment_config_custom_values(self):
        """Test loading environment config with custom values."""
        env_vars = {
            "NOTION_API_KEY": "test_key_123",
            "WORD_MCP_SERVER_URL": "http://custom:4000/mcp/",
            "NOTION_MCP_SERVER_URL": "https://custom.notion.com/mcp",
            "DATABASE_PATH": "/custom/path/db.sqlite",
            "LOG_LEVEL": "DEBUG",
        }

        with patch.dict(os.environ, env_vars):
            config = self.cli.load_environment_config()

            assert config["notion_api_key"] == "test_key_123"
            assert config["word_mcp_server_url"] == "http://custom:4000/mcp/"
            assert config["notion_mcp_server_url"] == "https://custom.notion.com/mcp"
            assert config["database_path"] == "/custom/path/db.sqlite"
            assert config["log_level"] == "DEBUG"

    def test_validate_input_path_valid_directory(self):
        """Test validation of valid input directory."""
        with tempfile.TemporaryDirectory() as temp_dir:
            assert self.cli.validate_input_path(temp_dir) is True

    def test_validate_input_path_nonexistent(self):
        """Test validation of nonexistent directory."""
        nonexistent_path = "/path/that/does/not/exist"
        assert self.cli.validate_input_path(nonexistent_path) is False

    def test_validate_input_path_file_not_directory(self):
        """Test validation when path is a file, not directory."""
        with tempfile.NamedTemporaryFile() as temp_file:
            assert self.cli.validate_input_path(temp_file.name) is False

    def test_validate_notion_page_id_valid_formats(self):
        """Test validation of valid Notion page ID formats."""
        valid_ids = [
            "12345678901234567890123456789012",  # 32 chars, no hyphens
            "12345678-1234-1234-1234-123456789012",  # UUID format with hyphens
            "abcdef12-3456-7890-abcd-ef1234567890",  # Mixed case hex
            "ABCDEF12-3456-7890-ABCD-EF1234567890",  # Uppercase hex
        ]

        for page_id in valid_ids:
            assert self.cli.validate_notion_page_id(page_id) is True

    def test_validate_notion_page_id_invalid_formats(self):
        """Test validation of invalid Notion page ID formats."""
        invalid_ids = [
            "123",  # Too short
            "12345678901234567890123456789012345",  # Too long
            "1234567890123456789012345678901g",  # Invalid character 'g'
            "12345678-1234-1234-1234-12345678901",  # Wrong length with hyphens
            "",  # Empty string
            "12345678-1234-1234-1234-123456789xyz",  # Invalid characters
        ]

        for page_id in invalid_ids:
            assert self.cli.validate_notion_page_id(page_id) is False

    def test_validate_required_environment_with_api_key(self):
        """Test environment validation when API key is present."""
        with patch.dict(os.environ, {"NOTION_API_KEY": "test_key"}):
            assert self.cli.validate_required_environment() is True

    def test_validate_required_environment_missing_api_key(self):
        """Test environment validation when API key is missing."""
        with patch.dict(os.environ, {}, clear=True):
            assert self.cli.validate_required_environment() is False

    def test_validate_inputs_all_valid(self):
        """Test input validation when all inputs are valid."""
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(os.environ, {"NOTION_API_KEY": "test_key"}):
                valid_page_id = "12345678901234567890123456789012"
                assert self.cli.validate_inputs(temp_dir, valid_page_id) is True

    def test_validate_inputs_invalid_path(self):
        """Test input validation with invalid path."""
        with patch.dict(os.environ, {"NOTION_API_KEY": "test_key"}):
            invalid_path = "/nonexistent/path"
            valid_page_id = "12345678901234567890123456789012"
            assert self.cli.validate_inputs(invalid_path, valid_page_id) is False

    def test_validate_inputs_invalid_page_id(self):
        """Test input validation with invalid page ID."""
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(os.environ, {"NOTION_API_KEY": "test_key"}):
                invalid_page_id = "invalid_id"
                assert self.cli.validate_inputs(temp_dir, invalid_page_id) is False

    def test_validate_inputs_missing_api_key(self):
        """Test input validation with missing API key."""
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(os.environ, {}, clear=True):
                valid_page_id = "12345678901234567890123456789012"
                assert self.cli.validate_inputs(temp_dir, valid_page_id) is False

    def test_create_config(self):
        """Test configuration creation."""
        input_path = "/test/path"
        notion_page_id = "12345678901234567890123456789012"

        env_vars = {"NOTION_API_KEY": "test_key", "LOG_LEVEL": "DEBUG"}

        with patch.dict(os.environ, env_vars):
            config = self.cli.create_config(input_path, notion_page_id)

            assert isinstance(config, CLIConfig)
            assert config.input_path == input_path
            assert config.notion_page_id == notion_page_id
            assert config.notion_api_key == "test_key"
            assert config.log_level == "DEBUG"


class TestCLICommand:
    """Test cases for the Click command interface."""

    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()

    def test_main_command_help(self):
        """Test that help command works."""
        result = self.runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "DOCX to Notion Indexer" in result.output
        assert "INPUT_PATH" in result.output
        assert "NOTION_PAGE_ID" in result.output

    def test_main_command_missing_arguments(self):
        """Test command with missing required arguments."""
        result = self.runner.invoke(main, [])
        assert result.exit_code != 0
        assert "Missing argument" in result.output

    def test_main_command_nonexistent_path(self):
        """Test command with nonexistent input path."""
        result = self.runner.invoke(
            main, ["/nonexistent/path", "12345678901234567890123456789012"]
        )
        assert result.exit_code != 0

    def test_main_command_valid_inputs_missing_api_key(self):
        """Test command with valid inputs but missing API key."""
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(os.environ, {}, clear=True):
                result = self.runner.invoke(
                    main, [temp_dir, "12345678901234567890123456789012"]
                )
                assert result.exit_code == 1
                assert "NOTION_API_KEY" in result.output

    def test_main_command_valid_inputs_with_api_key(self):
        """Test command with all valid inputs."""
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(os.environ, {"NOTION_API_KEY": "test_key"}):
                result = self.runner.invoke(
                    main, [temp_dir, "12345678901234567890123456789012"]
                )
                assert result.exit_code == 0
                assert "Configuration:" in result.output
                assert "CLI interface ready" in result.output

    def test_main_command_dry_run_flag(self):
        """Test command with dry run flag."""
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(os.environ, {"NOTION_API_KEY": "test_key"}):
                result = self.runner.invoke(
                    main, [temp_dir, "12345678901234567890123456789012", "--dry-run"]
                )
                assert result.exit_code == 0
                assert "Dry run mode" in result.output

    def test_main_command_custom_log_level(self):
        """Test command with custom log level."""
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(os.environ, {"NOTION_API_KEY": "test_key"}):
                result = self.runner.invoke(
                    main,
                    [
                        temp_dir,
                        "12345678901234567890123456789012",
                        "--log-level",
                        "DEBUG",
                    ],
                )
                assert result.exit_code == 0
                assert "Log Level: DEBUG" in result.output

    def test_main_command_custom_database_path(self):
        """Test command with custom database path."""
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(os.environ, {"NOTION_API_KEY": "test_key"}):
                custom_db_path = "/custom/path/db.sqlite"
                result = self.runner.invoke(
                    main,
                    [
                        temp_dir,
                        "12345678901234567890123456789012",
                        "--database-path",
                        custom_db_path,
                    ],
                )
                assert result.exit_code == 0
                assert f"Database Path: {custom_db_path}" in result.output


class TestCLIConfig:
    """Test cases for CLIConfig dataclass."""

    def test_cli_config_creation(self):
        """Test CLIConfig creation with all fields."""
        config = CLIConfig(
            input_path="/test/path",
            notion_page_id="12345678901234567890123456789012",
            notion_api_key="test_key",
            word_mcp_server_url="http://localhost:3000/mcp/",
            notion_mcp_server_url="https://mcp.notion.com/mcp",
            database_path="test.db",
            log_level="DEBUG",
        )

        assert config.input_path == "/test/path"
        assert config.notion_page_id == "12345678901234567890123456789012"
        assert config.notion_api_key == "test_key"
        assert config.word_mcp_server_url == "http://localhost:3000/mcp/"
        assert config.notion_mcp_server_url == "https://mcp.notion.com/mcp"
        assert config.database_path == "test.db"
        assert config.log_level == "DEBUG"

    def test_cli_config_defaults(self):
        """Test CLIConfig creation with default values."""
        config = CLIConfig(
            input_path="/test/path", notion_page_id="12345678901234567890123456789012"
        )

        assert config.input_path == "/test/path"
        assert config.notion_page_id == "12345678901234567890123456789012"
        assert config.notion_api_key is None
        assert config.word_mcp_server_url is None
        assert config.notion_mcp_server_url is None
        assert config.database_path is None
        assert config.log_level == "INFO"


class TestProgressTracking:
    """Test cases for progress tracking and user feedback functionality."""

    def setup_method(self):
        """Set up test fixtures."""
        self.cli = CLIInterface()

    def test_display_progress_zero_total(self):
        """Test progress display with zero total files."""
        with patch("click.echo") as mock_echo:
            self.cli.display_progress(0, 0)
            # Should be called twice: once for progress, once for newline (since 0 >= 0)
            assert mock_echo.call_count == 2
            # Get the first call's first argument
            first_call_args = (
                mock_echo.call_args_list[0].args[0]
                if mock_echo.call_args_list and mock_echo.call_args_list[0].args
                else ""
            )
            assert "0/0 (0.0%)" in first_call_args

    def test_display_progress_partial(self):
        """Test progress display with partial completion."""
        with patch("click.echo") as mock_echo:
            self.cli.display_progress(3, 10)
            mock_echo.assert_called()
            call_args = (
                mock_echo.call_args.args[0]
                if mock_echo.call_args and mock_echo.call_args.args
                else ""
            )
            assert "3/10 (30.0%)" in call_args
            assert "█" in call_args  # Progress bar should have filled sections
            assert "░" in call_args  # Progress bar should have empty sections

    def test_display_progress_complete(self):
        """Test progress display when complete."""
        with patch("click.echo") as mock_echo:
            self.cli.display_progress(10, 10)
            # This should be called twice - once for progress, once for newline when complete
            assert mock_echo.call_count >= 1
            # Get the first call's first argument
            call_args = (
                mock_echo.call_args_list[0].args[0]
                if mock_echo.call_args_list and mock_echo.call_args_list[0].args
                else ""
            )
            assert "10/10 (100.0%)" in call_args

    def test_display_progress_with_current_file(self):
        """Test progress display with current file name."""
        with patch("click.echo") as mock_echo:
            self.cli.display_progress(5, 10, "test_document.docx")
            mock_echo.assert_called()
            call_args = (
                mock_echo.call_args.args[0]
                if mock_echo.call_args and mock_echo.call_args.args
                else ""
            )
            assert "5/10 (50.0%)" in call_args
            assert "Processing: test_document.docx" in call_args

    def test_display_indexing_progress(self):
        """Test indexing progress display."""
        with patch("click.echo") as mock_echo:
            self.cli.display_indexing_progress(
                25, "/very/long/path/to/directory/structure"
            )
            mock_echo.assert_called()
            call_args = (
                mock_echo.call_args.args[0]
                if mock_echo.call_args.args
                else mock_echo.call_args.kwargs.get("text", "")
            )
            assert "25 files found" in call_args
            assert "Scanning:" in call_args

    def test_display_indexing_progress_long_path(self):
        """Test indexing progress with very long directory path."""
        long_path = "/very/long/path/to/directory/structure/that/exceeds/fifty/characters/in/length"
        with patch("click.echo") as mock_echo:
            self.cli.display_indexing_progress(10, long_path)
            mock_echo.assert_called()
            call_args = (
                mock_echo.call_args.args[0]
                if mock_echo.call_args.args
                else mock_echo.call_args.kwargs.get("text", "")
            )
            assert "..." in call_args  # Should truncate long paths

    def test_display_processing_summary_complete(self):
        """Test processing summary display with complete data."""
        summary = ProcessingSummary(
            total_files=100,
            completed=85,
            failed=5,
            skipped=10,
            pending=0,
            processing_time=120.5,
        )

        with patch("click.echo") as mock_echo:
            self.cli.display_processing_summary(summary)

            # Check that all summary information is displayed
            calls = []
            for call in mock_echo.call_args_list:
                if call.args:
                    calls.append(call.args[0])
                elif "text" in call.kwargs:
                    calls.append(call.kwargs["text"])
            summary_text = " ".join(calls)

            # Remove ANSI color codes for testing
            import re

            clean_text = re.sub(r"\x1b\[[0-9;]*m", "", summary_text)

            assert "Total Files Scanned: 100" in clean_text
            assert "Successfully Processed: 85" in clean_text
            assert "Failed: 5" in clean_text
            assert "Skipped (non-DOCX): 10" in clean_text
            assert "Pending: 0" in clean_text
            assert "120.50 seconds" in clean_text
            assert "Success Rate:" in clean_text

    def test_display_processing_summary_no_processing_time(self):
        """Test processing summary without processing time."""
        summary = ProcessingSummary(
            total_files=50,
            completed=40,
            failed=2,
            skipped=8,
            pending=0,
            processing_time=0,
        )

        with patch("click.echo") as mock_echo:
            self.cli.display_processing_summary(summary)

            calls = []
            for call in mock_echo.call_args_list:
                if call.args:
                    calls.append(call.args[0])
                elif "text" in call.kwargs:
                    calls.append(call.kwargs["text"])
            summary_text = " ".join(calls)

            assert "Total Files Scanned: 50" in summary_text
            assert "Total Processing Time:" not in summary_text

    def test_display_error_details_with_errors(self):
        """Test error details display with multiple errors."""
        errors = [
            {"file_path": "/path/to/file1.docx", "error_message": "Connection timeout"},
            {"file_path": "/path/to/file2.docx", "error_message": "Invalid format"},
        ]

        with patch("click.echo") as mock_echo:
            self.cli.display_error_details(errors)

            calls = []
            for call in mock_echo.call_args_list:
                if call.args:
                    calls.append(call.args[0])
                elif "text" in call.kwargs:
                    calls.append(call.kwargs["text"])
            error_text = " ".join(calls)

            assert "ERROR DETAILS:" in error_text
            assert "file1.docx" in error_text
            assert "Connection timeout" in error_text
            assert "file2.docx" in error_text
            assert "Invalid format" in error_text

    def test_display_error_details_no_errors(self):
        """Test error details display with no errors."""
        with patch("click.echo") as mock_echo:
            self.cli.display_error_details([])
            mock_echo.assert_not_called()

    def test_prompt_continue_yes(self):
        """Test continue prompt with yes response."""
        with patch("click.confirm", return_value=True) as mock_confirm:
            result = self.cli.prompt_continue("Continue processing?")
            assert result is True
            mock_confirm.assert_called_once_with("Continue processing?")

    def test_prompt_continue_no(self):
        """Test continue prompt with no response."""
        with patch("click.confirm", return_value=False) as mock_confirm:
            result = self.cli.prompt_continue("Continue processing?")
            assert result is False
            mock_confirm.assert_called_once_with("Continue processing?")

    def test_display_status_update_info(self):
        """Test status update display with info level."""
        with patch("click.echo") as mock_echo:
            self.cli.display_status_update("Processing started", "info")
            mock_echo.assert_called()
            call_args = (
                mock_echo.call_args.args[0]
                if mock_echo.call_args.args
                else mock_echo.call_args.kwargs.get("text", "")
            )
            assert "Processing started" in call_args
            assert "[" in call_args  # Should include timestamp

    def test_display_status_update_success(self):
        """Test status update display with success level."""
        with patch("click.echo") as mock_echo:
            self.cli.display_status_update("File processed successfully", "success")
            mock_echo.assert_called()
            call_args = (
                mock_echo.call_args.args[0]
                if mock_echo.call_args.args
                else mock_echo.call_args.kwargs.get("text", "")
            )
            assert "File processed successfully" in call_args

    def test_display_status_update_error(self):
        """Test status update display with error level."""
        with patch("click.echo") as mock_echo:
            self.cli.display_status_update("Processing failed", "error")
            mock_echo.assert_called()
            call_args = (
                mock_echo.call_args.args[0]
                if mock_echo.call_args.args
                else mock_echo.call_args.kwargs.get("text", "")
            )
            assert "Processing failed" in call_args

    def test_display_file_processing_start(self):
        """Test file processing start display."""
        with patch("click.echo") as mock_echo:
            self.cli.display_file_processing_start("/path/to/document.docx", 5, 20)
            mock_echo.assert_called()
            call_args = (
                mock_echo.call_args.args[0]
                if mock_echo.call_args.args
                else mock_echo.call_args.kwargs.get("text", "")
            )
            assert "Processing file 5/20" in call_args
            assert "document.docx" in call_args

    def test_display_file_processing_result_success(self):
        """Test file processing result display for success."""
        with patch("click.echo") as mock_echo:
            self.cli.display_file_processing_result("/path/to/document.docx", True)
            mock_echo.assert_called()
            call_args = (
                mock_echo.call_args.args[0]
                if mock_echo.call_args.args
                else mock_echo.call_args.kwargs.get("text", "")
            )
            assert "✓ Successfully processed" in call_args
            assert "document.docx" in call_args

    def test_display_file_processing_result_failure(self):
        """Test file processing result display for failure."""
        with patch("click.echo") as mock_echo:
            self.cli.display_file_processing_result(
                "/path/to/document.docx", False, "Network connection failed"
            )
            mock_echo.assert_called()
            call_args = (
                mock_echo.call_args.args[0]
                if mock_echo.call_args.args
                else mock_echo.call_args.kwargs.get("text", "")
            )
            assert "✗ Failed to process" in call_args
            assert "document.docx" in call_args
            assert "Network connection failed" in call_args

    def test_display_file_processing_result_failure_no_error_msg(self):
        """Test file processing result display for failure without error message."""
        with patch("click.echo") as mock_echo:
            self.cli.display_file_processing_result("/path/to/document.docx", False)
            mock_echo.assert_called()
            call_args = (
                mock_echo.call_args.args[0]
                if mock_echo.call_args.args
                else mock_echo.call_args.kwargs.get("text", "")
            )
            assert "✗ Failed to process" in call_args
            assert "document.docx" in call_args


class TestProcessingSummary:
    """Test cases for ProcessingSummary dataclass."""

    def test_processing_summary_creation(self):
        """Test ProcessingSummary creation with all fields."""
        summary = ProcessingSummary(
            total_files=100,
            completed=85,
            failed=5,
            skipped=10,
            pending=0,
            processing_time=120.5,
        )

        assert summary.total_files == 100
        assert summary.completed == 85
        assert summary.failed == 5
        assert summary.skipped == 10
        assert summary.pending == 0
        assert summary.processing_time == 120.5
