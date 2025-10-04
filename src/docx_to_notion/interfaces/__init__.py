"""Shared interfaces for CLI and TUI."""

from docx_to_notion.interfaces.output_formatter import OutputFormatter
from docx_to_notion.interfaces.migration_runner import MigrationRunner

__all__ = ["OutputFormatter", "MigrationRunner"]
