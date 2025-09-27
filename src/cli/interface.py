"""
CLI Interface for DOCX to Notion Indexer

This module provides the command-line interface for the DOCX to Notion indexer,
including argument parsing, validation, and user interaction.
"""

import asyncio
import logging
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import click

from ..config.config_manager import ApplicationConfig, ConfigurationManager
from ..config.env_validator import EnvironmentValidator


@dataclass
class CLIConfig:
    """Configuration loaded from environment variables and CLI arguments."""

    input_path: str
    notion_page_id: str
    notion_api_key: str
    word_mcp_server_url: str
    notion_mcp_server_url: str
    database_path: str
    openrouter_api_key: str
    openrouter_base_url: str
    log_level: str = "INFO"
    dry_run: bool = False
    debug: bool = False


@dataclass
class ProcessingSummary:
    """Summary of processing results."""

    total_files: int
    completed: int
    failed: int
    skipped: int
    pending: int
    processing_time: float


class CLIInterface:
    """Command-line interface for the DOCX to Notion indexer."""

    def __init__(self):
        self.config: CLIConfig
        self.logger = self._setup_logging()

    def _setup_logging(self, level: str = "INFO") -> logging.Logger:
        """Set up logging configuration."""
        logger = logging.getLogger("docx_notion_indexer")
        logger.setLevel(getattr(logging, level.upper()))

        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)

        return logger

    def load_configuration(self, config_file: str | None = None) -> ApplicationConfig:
        """
        Load configuration from file and environment variables.

        Args:
            config_file: Optional path to configuration file

        Returns:
            Complete application configuration
        """
        config_manager = ConfigurationManager(config_file)
        return config_manager.load_configuration()

    def validate_input_path(self, input_path: str) -> bool:
        """
        Validate that the input directory exists and is accessible.

        Args:
            input_path: Path to the directory to scan

        Returns:
            True if valid, False otherwise
        """
        path = Path(input_path)

        if not path.exists():
            click.echo(
                f"Error: Input directory '{input_path}' does not exist.", err=True
            )
            return False

        if not path.is_dir():
            click.echo(f"Error: '{input_path}' is not a directory.", err=True)
            return False

        if not os.access(path, os.R_OK):
            click.echo(
                f"Error: No read permission for directory '{input_path}'.", err=True
            )
            return False

        return True

    def validate_notion_page_id(self, notion_page_id: str) -> bool:
        """
        Validate Notion page ID format.

        Args:
            notion_page_id: The Notion page ID to validate

        Returns:
            True if valid format, False otherwise
        """
        # Remove hyphens and check if it's a valid UUID format
        cleaned_id = notion_page_id.replace("-", "")

        if len(cleaned_id) != 32:
            click.echo(
                "Error: Invalid Notion page ID format. "
                + f"Expected 32 characters (without hyphens), got {len(cleaned_id)}.",
                err=True,
            )
            return False

        if not all(c in "0123456789abcdefABCDEF" for c in cleaned_id):
            click.echo(
                "Error: Notion page ID contains invalid characters. "
                + "Only hexadecimal characters are allowed.",
                err=True,
            )
            return False

        return True

    def validate_environment(self) -> bool:
        """
        Validate environment variables using the environment validator.

        Returns:
            True if all environment variables are valid, False otherwise
        """
        validator = EnvironmentValidator()
        results = validator.validate_all()

        if validator.has_errors():
            click.echo("Environment validation failed:", err=True)
            for error in validator.get_errors():
                click.echo(f"  {error.variable}: {error.message}", err=True)
            return False

        if validator.has_warnings():
            click.echo("Environment validation warnings:", err=True)
            for warning in validator.get_warnings():
                click.echo(f"  {warning.variable}: {warning.message}", err=True)

        return True

    def validate_inputs(self, input_path: str, notion_page_id: str) -> bool:
        """
        Validate all CLI inputs and environment configuration.

        Args:
            input_path: Path to the directory to scan
            notion_page_id: Target Notion page ID

        Returns:
            True if all inputs are valid, False otherwise
        """
        valid = True

        # Validate input path
        if not self.validate_input_path(input_path):
            valid = False

        # Validate Notion page ID
        if not self.validate_notion_page_id(notion_page_id):
            valid = False

        # Validate environment variables
        if not self.validate_environment():
            valid = False

        return valid

    def create_config(
        self, input_path: str, notion_page_id: str, config_file: str | None = None
    ) -> ApplicationConfig:
        """
        Create configuration object from CLI arguments, file, and environment.

        Args:
            input_path: Path to the directory to scan
            notion_page_id: Target Notion page ID
            config_file: Optional path to configuration file

        Returns:
            ApplicationConfig object with all configuration
        """
        config = self.load_configuration(config_file)

        # Set runtime parameters
        config.input_path = input_path
        config.notion_page_id = notion_page_id

        # Update logging level
        self.logger = self._setup_logging(config.log_level.value)

        return config

    def load_environment_config(self) -> dict[str, Any]:
        """
        Load configuration from environment variables.

        Returns:
            Dictionary of configuration values from environment
        """
        env_config = {}
        
        # Load common environment variables
        if notion_api_key := os.environ.get("NOTION_API_KEY"):
            env_config["notion_api_key"] = notion_api_key
        if word_mcp_url := os.environ.get("WORD_MCP_SERVER_URL"):
            env_config["word_mcp_server_url"] = word_mcp_url
        if notion_mcp_url := os.environ.get("NOTION_MCP_SERVER_URL"):
            env_config["notion_mcp_server_url"] = notion_mcp_url
        if database_path := os.environ.get("DATABASE_PATH"):
            env_config["database_path"] = database_path
        if openrouter_api_key := os.environ.get("OPENROUTER_API_KEY"):
            env_config["openrouter_api_key"] = openrouter_api_key
        if openrouter_base_url := os.environ.get("OPENROUTER_BASE_URL"):
            env_config["openrouter_base_url"] = openrouter_base_url
        if log_level := os.environ.get("LOG_LEVEL"):
            env_config["log_level"] = log_level
            
        return env_config

    def validate_required_environment(self) -> bool:
        """
        Validate that required environment variables are present.

        Returns:
            True if all required variables are present, False otherwise
        """
        required_vars = ["NOTION_API_KEY", "OPENROUTER_API_KEY", "OPENROUTER_BASE_URL"]
        missing_vars = []
        
        for var in required_vars:
            if not os.environ.get(var):
                missing_vars.append(var)
        
        if missing_vars:
            click.echo("Missing required environment variables:", err=True)
            for var in missing_vars:
                click.echo(f"  {var}", err=True)
            return False
            
        return True

    def display_configuration(self, config: ApplicationConfig) -> None:
        """Display the current configuration to the user."""
        click.echo("Configuration:")
        click.echo(f"  Input Directory: {config.input_path}")
        click.echo(f"  Target Notion Page: {config.notion_page_id}")
        click.echo(f"  Database Path: {config.database.path}")
        click.echo(f"  Log Level: {config.log_level.value}")
        click.echo(f"  Debug Mode: {config.debug}")

        # Display MCP servers
        if config.mcp_servers:
            click.echo("  MCP Servers:")
            for name, server in config.mcp_servers.items():
                status = "enabled" if server.enabled else "disabled"
                click.echo(f"    {name}: {server.url} ({status})")

        click.echo()

    def display_progress(
        self, current: int, total: int, current_file: str | None = None
    ) -> None:
        """
        Display current processing progress.

        Args:
            current: Number of files processed so far
            total: Total number of files to process
            current_file: Name of the file currently being processed
        """
        if total == 0:
            percentage = 0
        else:
            percentage = (current / total) * 100

        # Create progress bar
        bar_length = 30
        filled_length = int(bar_length * current // total) if total > 0 else 0
        bar = "█" * filled_length + "░" * (bar_length - filled_length)

        progress_text = f"Progress: [{bar}] {current}/{total} ({percentage:.1f}%)"

        if current_file:
            progress_text += f" - Processing: {current_file}"

        # Use \r to overwrite the previous line
        click.echo(f"\r{progress_text}", nl=False)

        # Add newline when complete
        if current >= total:
            click.echo()

    def display_indexing_progress(self, files_found: int, current_dir: str) -> None:
        """
        Display progress during directory indexing.

        Args:
            files_found: Number of files found so far
            current_dir: Current directory being scanned
        """
        # Truncate long directory paths for display
        display_dir = current_dir
        if len(display_dir) > 50:
            display_dir = "..." + display_dir[-47:]

        click.echo(
            f"\rIndexing: {files_found} files found - Scanning: {display_dir}", nl=False
        )

    def display_processing_summary(self, summary: ProcessingSummary) -> None:
        """
        Display final processing summary.

        Args:
            summary: ProcessingSummary object with results
        """
        click.echo("\n" + "=" * 60)
        click.echo("PROCESSING SUMMARY")
        click.echo("=" * 60)

        click.echo(f"Total Files Scanned: {summary.total_files}")
        click.echo(
            f"Successfully Processed: {click.style(str(summary.completed), fg='green')}"
        )
        click.echo(f"Failed: {click.style(str(summary.failed), fg='red')}")
        click.echo(
            f"Skipped (non-DOCX): {click.style(str(summary.skipped), fg='yellow')}"
        )
        click.echo(f"Pending: {summary.pending}")

        if summary.processing_time > 0:
            click.echo(f"Total Processing Time: {summary.processing_time:.2f} seconds")

            if summary.completed > 0:
                avg_time = summary.processing_time / summary.completed
                click.echo(f"Average Time per File: {avg_time:.2f} seconds")

        # Calculate success rate
        processed_files = summary.completed + summary.failed
        if processed_files > 0:
            success_rate = (summary.completed / processed_files) * 100
            color = (
                "green"
                if success_rate >= 90
                else "yellow"
                if success_rate >= 70
                else "red"
            )
            click.echo(f"Success Rate: {click.style(f'{success_rate:.1f}%', fg=color)}")

        click.echo("=" * 60)

    def display_error_details(self, errors: list[dict[str, Any]]) -> None:
        """
        Display detailed error information.

        Args:
            errors: List of error dictionaries with file_path and error_message
        """
        if not errors:
            return

        click.echo("\nERROR DETAILS:")
        click.echo("-" * 40)

        for i, error in enumerate(errors, 1):
            click.echo(f"{i}. File: {error.get('file_path', 'Unknown')}")
            click.echo(f"   Error: {error.get('error_message', 'Unknown error')}")
            click.echo()

    def prompt_continue(self, message: str) -> bool:
        """
        Prompt user to continue with an operation.

        Args:
            message: Message to display to user

        Returns:
            True if user wants to continue, False otherwise
        """
        return click.confirm(message)

    def display_status_update(self, message: str, status: str = "info") -> None:
        """
        Display a status update with appropriate styling.

        Args:
            message: Status message to display
            status: Type of status (info, success, warning, error)
        """
        colors = {
            "info": "blue",
            "success": "green",
            "warning": "yellow",
            "error": "red",
        }

        color = colors.get(status, "white")
        timestamp = time.strftime("%H:%M:%S")

        click.echo(f"[{timestamp}] {click.style(message, fg=color)}")

        # Also log to logger
        log_levels = {
            "info": logging.INFO,
            "success": logging.INFO,
            "warning": logging.WARNING,
            "error": logging.ERROR,
        }

        self.logger.log(log_levels.get(status, logging.INFO), message)

    def display_file_processing_start(
        self, file_path: str, current: int, total: int
    ) -> None:
        """
        Display when starting to process a specific file.

        Args:
            file_path: Path of the file being processed
            current: Current file number
            total: Total number of files
        """
        # Get just the filename for cleaner display
        filename = Path(file_path).name
        self.display_status_update(
            f"Processing file {current}/{total}: {filename}", "info"
        )

    def display_file_processing_result(
        self, file_path: str, success: bool, error_msg: str | None = None
    ) -> None:
        """
        Display the result of processing a specific file.

        Args:
            file_path: Path of the processed file
            success: Whether processing was successful
            error_msg: Error message if processing failed
        """
        filename = Path(file_path).name

        if success:
            self.display_status_update(
                f"✓ Successfully processed: {filename}", "success"
            )
        else:
            error_text = f"✗ Failed to process: {filename}"
            if error_msg:
                error_text += f" - {error_msg}"
            self.display_status_update(error_text, "error")


@click.command()
@click.argument(
    "input_path", type=click.Path(exists=True, file_okay=False, dir_okay=True)
)
@click.argument("notion_page_id", type=str)
@click.option(
    "--log-level",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"], case_sensitive=False),
    default="INFO",
    help="Set the logging level (default: INFO)",
)
@click.option(
    "--config",
    type=click.Path(exists=True),
    help="Path to configuration file (YAML or JSON)",
)
@click.option(
    "--database-path",
    type=click.Path(),
    help="Path to SQLite database file (default: indexer.db)",
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Show what would be processed without actually doing it",
)
@click.option(
    "--validate-env", is_flag=True, help="Validate environment variables and exit"
)
@click.help_option("--help", "-h")
def main(
    input_path: str,
    notion_page_id: str,
    log_level: str,
    config: str | None,
    database_path: str | None,
    dry_run: bool,
    validate_env: bool,
):
    """
    DOCX to Notion Indexer

    Scans INPUT_PATH for DOCX files and creates corresponding Notion pages
    under the specified NOTION_PAGE_ID while preserving directory structure.

    INPUT_PATH: Directory to scan for DOCX files
    NOTION_PAGE_ID: Target Notion page ID (parent for created pages)

    Environment Variables:
    - NOTION_API_KEY: Required Notion integration token
    - WORD_MCP_SERVER_URL: Word MCP server URL (default: http://localhost:3000/mcp/)
    - NOTION_MCP_SERVER_URL: Notion MCP server URL (default: https://mcp.notion.com/mcp)
    - DATABASE_PATH: SQLite database path (default: indexer.db)
    - LOG_LEVEL: Logging level (default: INFO)

    Configuration File:
    Use --config to specify a YAML or JSON configuration file with advanced settings.
    """
    cli = CLIInterface()

    # Handle validation-only mode
    if validate_env:
        validator = EnvironmentValidator()
        _ = validator.validate_all()
        validator.print_validation_report()
        sys.exit(0 if not validator.has_errors() else 1)

    # Override environment config with CLI options
    if database_path:
        os.environ["DATABASE_PATH"] = database_path
    if log_level:
        os.environ["LOG_LEVEL"] = log_level.upper()

    # Validate inputs
    if not cli.validate_inputs(input_path, notion_page_id):
        sys.exit(1)

    # Create configuration
    try:
        app_config = cli.create_config(input_path, notion_page_id, config)
        cli.config = app_config
    except Exception as e:
        click.echo(f"Configuration error: {e}", err=True)
        sys.exit(1)

    # Display configuration
    cli.display_configuration(app_config)

    if dry_run:
        click.echo("Dry run mode - no actual processing will occur.")
        click.echo(
            "This would scan the directory and show what files would be processed."
        )
        return

    # Run the complete application workflow
    try:
        # Import here to avoid circular imports
        from ..main_runner import ApplicationRunner

        # Create and run application
        app_runner = ApplicationRunner()
        exit_code = asyncio.run(
            app_runner.run_application(input_path, notion_page_id, app_config)
        )

        if exit_code != 0:
            sys.exit(exit_code)

    except Exception as e:
        cli.logger.error(f"Application execution failed: {e}")
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
