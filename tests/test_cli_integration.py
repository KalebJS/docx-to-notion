"""
Integration tests for CLI workflow and progress reporting.
"""

import os
import tempfile
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, call
from click.testing import CliRunner

from src.cli.interface import CLIInterface, ProcessingSummary, main


class TestCLIWorkflowIntegration:
    """Integration tests for complete CLI workflow."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.cli = CLIInterface()
        self.runner = CliRunner()
    
    def create_test_directory_structure(self, base_dir: str) -> None:
        """Create a test directory structure with DOCX and other files."""
        # Create subdirectories
        (Path(base_dir) / "documents").mkdir()
        (Path(base_dir) / "documents" / "reports").mkdir()
        (Path(base_dir) / "images").mkdir()
        
        # Create DOCX files
        (Path(base_dir) / "document1.docx").touch()
        (Path(base_dir) / "document2.docx").touch()
        (Path(base_dir) / "documents" / "report1.docx").touch()
        (Path(base_dir) / "documents" / "reports" / "annual_report.docx").touch()
        
        # Create non-DOCX files
        (Path(base_dir) / "readme.txt").touch()
        (Path(base_dir) / "images" / "photo.jpg").touch()
        (Path(base_dir) / "data.csv").touch()
    
    def test_complete_cli_workflow_dry_run(self):
        """Test complete CLI workflow in dry run mode."""
        with tempfile.TemporaryDirectory() as temp_dir:
            self.create_test_directory_structure(temp_dir)
            
            with patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'}):
                result = self.runner.invoke(main, [
                    temp_dir,
                    '12345678901234567890123456789012',
                    '--dry-run',
                    '--log-level', 'INFO'
                ])
                
                assert result.exit_code == 0
                assert 'Configuration:' in result.output
                assert 'Dry run mode' in result.output
                assert temp_dir in result.output
    
    def test_cli_workflow_with_custom_options(self):
        """Test CLI workflow with custom database path and log level."""
        with tempfile.TemporaryDirectory() as temp_dir:
            self.create_test_directory_structure(temp_dir)
            custom_db = os.path.join(temp_dir, 'custom.db')
            
            with patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'}):
                result = self.runner.invoke(main, [
                    temp_dir,
                    '12345678901234567890123456789012',
                    '--database-path', custom_db,
                    '--log-level', 'DEBUG'
                ])
                
                assert result.exit_code == 0
                assert f'Database Path: {custom_db}' in result.output
                assert 'Log Level: DEBUG' in result.output
    
    def test_cli_error_handling_invalid_inputs(self):
        """Test CLI error handling with various invalid inputs."""
        # Test with nonexistent directory
        result = self.runner.invoke(main, [
            '/nonexistent/directory',
            '12345678901234567890123456789012'
        ])
        assert result.exit_code != 0
        
        # Test with invalid Notion page ID
        with tempfile.TemporaryDirectory() as temp_dir:
            result = self.runner.invoke(main, [
                temp_dir,
                'invalid_page_id'
            ])
            assert result.exit_code == 1
            assert 'Invalid Notion page ID format' in result.output
    
    def test_cli_missing_environment_variables(self):
        """Test CLI behavior when required environment variables are missing."""
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(os.environ, {}, clear=True):
                result = self.runner.invoke(main, [
                    temp_dir,
                    '12345678901234567890123456789012'
                ])
                
                assert result.exit_code == 1
                assert 'NOTION_API_KEY' in result.output


class TestProgressReportingIntegration:
    """Integration tests for progress reporting functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.cli = CLIInterface()
    
    def test_progress_tracking_sequence(self):
        """Test a complete progress tracking sequence."""
        with patch('click.echo') as mock_echo:
            # Simulate indexing progress
            self.cli.display_indexing_progress(10, "/test/directory")
            self.cli.display_indexing_progress(25, "/test/directory/subdirectory")
            
            # Simulate processing progress
            total_files = 5
            for i in range(1, total_files + 1):
                file_path = f"/test/file{i}.docx"
                
                # Start processing file
                self.cli.display_file_processing_start(file_path, i, total_files)
                
                # Show progress
                self.cli.display_progress(i - 1, total_files, f"file{i}.docx")
                
                # Show result (simulate success for most, failure for one)
                success = i != 3  # Simulate failure on file 3
                error_msg = "Network timeout" if not success else None
                self.cli.display_file_processing_result(file_path, success, error_msg)
                
                # Update progress after completion
                self.cli.display_progress(i, total_files)
            
            # Display final summary
            summary = ProcessingSummary(
                total_files=7,  # Including non-DOCX files
                completed=4,
                failed=1,
                skipped=2,
                pending=0,
                processing_time=45.2
            )
            self.cli.display_processing_summary(summary)
            
            # Verify that echo was called multiple times
            assert mock_echo.call_count > 10
    
    def test_error_reporting_integration(self):
        """Test error reporting integration."""
        errors = [
            {
                "file_path": "/test/documents/report1.docx",
                "error_message": "Failed to connect to Notion API"
            },
            {
                "file_path": "/test/documents/report2.docx", 
                "error_message": "Document parsing failed"
            }
        ]
        
        with patch('click.echo') as mock_echo:
            # Display processing summary with errors
            summary = ProcessingSummary(
                total_files=10,
                completed=8,
                failed=2,
                skipped=0,
                pending=0,
                processing_time=30.0
            )
            
            self.cli.display_processing_summary(summary)
            self.cli.display_error_details(errors)
            
            # Verify error details were displayed
            calls = []
            for call in mock_echo.call_args_list:
                if call.args:
                    calls.append(call.args[0])
                elif 'text' in call.kwargs:
                    calls.append(call.kwargs['text'])
            error_text = " ".join(calls)
            
            assert "ERROR DETAILS:" in error_text
            assert "report1.docx" in error_text
            assert "Failed to connect to Notion API" in error_text
            assert "report2.docx" in error_text
            assert "Document parsing failed" in error_text
    
    def test_user_interaction_integration(self):
        """Test user interaction integration."""
        with patch('click.confirm') as mock_confirm:
            # Test continue prompt
            mock_confirm.return_value = True
            result = self.cli.prompt_continue("5 files failed. Continue with remaining files?")
            assert result is True
            
            mock_confirm.return_value = False
            result = self.cli.prompt_continue("Processing will take a long time. Continue?")
            assert result is False
    
    def test_logging_integration(self):
        """Test logging integration with progress reporting."""
        with patch('click.echo') as mock_echo:
            # Test different status levels
            self.cli.display_status_update("Starting indexer", "info")
            self.cli.display_status_update("File processed successfully", "success")
            self.cli.display_status_update("Rate limit reached, retrying", "warning")
            self.cli.display_status_update("Critical error occurred", "error")
            
            # Verify all status updates were displayed
            assert mock_echo.call_count == 4
            
            # Check that logger was called (indirectly through display_status_update)
            calls = []
            for call in mock_echo.call_args_list:
                if call.args:
                    calls.append(call.args[0])
                elif 'text' in call.kwargs:
                    calls.append(call.kwargs['text'])
            status_text = " ".join(calls)
            
            assert "Starting indexer" in status_text
            assert "File processed successfully" in status_text
            assert "Rate limit reached" in status_text
            assert "Critical error occurred" in status_text


class TestCLIConfigurationIntegration:
    """Integration tests for CLI configuration management."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.cli = CLIInterface()
    
    def test_environment_override_integration(self):
        """Test environment variable override integration."""
        base_env = {
            'NOTION_API_KEY': 'base_key',
            'LOG_LEVEL': 'INFO',
            'DATABASE_PATH': 'base.db'
        }
        
        with patch.dict(os.environ, base_env):
            # Test that CLI options override environment
            with patch.dict(os.environ, {'LOG_LEVEL': 'DEBUG', 'DATABASE_PATH': 'override.db'}):
                config = self.cli.load_environment_config()
                
                assert config['log_level'] == 'DEBUG'
                assert config['database_path'] == 'override.db'
                assert config['notion_api_key'] == 'base_key'  # Not overridden
    
    def test_configuration_validation_integration(self):
        """Test complete configuration validation integration."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create valid configuration
            valid_env = {
                'NOTION_API_KEY': 'valid_key_12345',
                'WORD_MCP_SERVER_URL': 'http://localhost:3000/mcp/',
                'NOTION_MCP_SERVER_URL': 'https://mcp.notion.com/mcp'
            }
            
            with patch.dict(os.environ, valid_env):
                # Test valid inputs
                assert self.cli.validate_inputs(temp_dir, '12345678901234567890123456789012') is True
                
                # Test configuration creation
                config = self.cli.create_config(temp_dir, '12345678901234567890123456789012')
                
                assert config.input_path == temp_dir
                assert config.notion_page_id == '12345678901234567890123456789012'
                assert config.notion_api_key == 'valid_key_12345'
                assert config.word_mcp_server_url == 'http://localhost:3000/mcp/'
                assert config.notion_mcp_server_url == 'https://mcp.notion.com/mcp'
    
    def test_display_configuration_integration(self):
        """Test configuration display integration."""
        config = self.cli.create_config(
            "/test/input/path",
            "12345678901234567890123456789012"
        )
        
        with patch('click.echo') as mock_echo:
            self.cli.display_configuration(config)
            
            # Verify configuration was displayed
            calls = []
            for call in mock_echo.call_args_list:
                if call.args:
                    calls.append(call.args[0])
                elif 'text' in call.kwargs:
                    calls.append(call.kwargs['text'])
            config_text = " ".join(calls)
            
            assert "Configuration:" in config_text
            assert "/test/input/path" in config_text
            assert "12345678901234567890123456789012" in config_text