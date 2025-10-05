"""Command-line interface for DOCX to Notion migration tool."""

import argparse
import re
import sys
from pathlib import Path


def create_parser() -> argparse.ArgumentParser:
    """Create and configure the argument parser."""
    parser = argparse.ArgumentParser(
        prog="docx-to-notion",
        description="Migrate DOCX files to Notion pages while preserving folder hierarchy",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Launch interactive TUI mode
  docx-to-notion --tui

  # Basic usage with root page ID and source folder
  docx-to-notion --root-page-id a1b2c3d4e5f6789012345678901234ab --source /path/to/docs

  # Using environment variables (ROOT_PAGE_ID and SOURCE_FOLDER in .env file)
  docx-to-notion

  # With config file
  docx-to-notion --root-page-id a1b2c3d4e5f6789012345678901234ab --source /path/to/docs --config config.json

  # Preserve existing root page title
  docx-to-notion --root-page-id a1b2c3d4e5f6789012345678901234ab --source /path/to/docs --preserve-root-title

  # With custom batch size and retry limit
  docx-to-notion --root-page-id a1b2c3d4e5f6789012345678901234ab --source /path/to/docs --batch-size 20 --retry-limit 5
        """,
    )

    # Optional arguments (can be provided via environment variables)
    parser.add_argument(
        "--root-page-id",
        type=str,
        default=None,
        help="Notion page ID to use as the root of the hierarchy (can also be set via ROOT_PAGE_ID env var)",
    )

    parser.add_argument(
        "--source",
        type=str,
        default=None,
        help="Path to the source folder containing DOCX files (can also be set via SOURCE_FOLDER env var)",
    )

    # Optional arguments
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to configuration file (JSON format)",
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=None,
        help="Number of files to process in each batch (default: 10)",
    )

    parser.add_argument(
        "--retry-limit",
        type=int,
        default=None,
        help="Maximum number of retry attempts for failed operations (default: 3)",
    )

    parser.add_argument(
        "--preserve-root-title",
        action="store_true",
        help="Preserve the existing title of the root page (default: True)",
    )

    parser.add_argument(
        "--enable-ai-optimization",
        action="store_true",
        help="Enable AI-powered markdown optimization using OpenRouter (default: False)",
    )

    parser.add_argument(
        "--openrouter-api-key",
        type=str,
        default=None,
        help="OpenRouter API key for AI optimization (can also be set via OPENROUTER_API_KEY env var)",
    )

    parser.add_argument(
        "--tui",
        action="store_true",
        help="Launch interactive TUI mode instead of CLI",
    )

    return parser


def _is_valid_notion_page_id(page_id: str) -> bool:
    """Validate Notion page ID format.
    
    Notion page IDs are 32-character hexadecimal strings, sometimes with hyphens.
    Valid formats:
    - 32 hex characters: "a1b2c3d4e5f6789012345678901234ab"
    - With hyphens: "a1b2c3d4-e5f6-7890-1234-5678901234ab"
    
    Args:
        page_id: Page ID to validate
        
    Returns:
        True if page ID format is valid
    """
    if not page_id:
        return False
    
    # Remove hyphens for validation
    clean_id = page_id.replace("-", "")
    
    # Check if it's exactly 32 hexadecimal characters
    if len(clean_id) != 32:
        return False
    
    # Check if all characters are hexadecimal
    return re.match(r"^[0-9a-fA-F]{32}$", clean_id) is not None


def validate_arguments(args: argparse.Namespace) -> None:
    """Validate parsed arguments."""
    import os
    import re
    from dotenv import load_dotenv
    
    # Load environment variables
    load_dotenv()
    
    # If root page ID not provided via CLI, try to get from environment
    if not args.root_page_id:
        args.root_page_id = os.getenv("ROOT_PAGE_ID")
        if not args.root_page_id:
            print("Error: Root page ID must be provided via --root-page-id argument or ROOT_PAGE_ID environment variable", file=sys.stderr)
            sys.exit(1)
    
    # Validate root page ID format
    if not _is_valid_notion_page_id(args.root_page_id):
        print(
            f"Error: Invalid root page ID format: {args.root_page_id}. "
            "Must be a 32-character hexadecimal string (with or without hyphens)",
            file=sys.stderr
        )
        sys.exit(1)
    
    # If source not provided via CLI, try to get from environment
    if not args.source:
        args.source = os.getenv("SOURCE_FOLDER")
        if not args.source:
            print("Error: Source folder must be provided via --source argument or SOURCE_FOLDER environment variable", file=sys.stderr)
            sys.exit(1)
    
    # Check if source folder exists
    source_path = Path(args.source)
    if not source_path.exists():
        print(f"Error: Source folder does not exist: {args.source}", file=sys.stderr)
        sys.exit(1)

    if not source_path.is_dir():
        print(f"Error: Source path is not a directory: {args.source}", file=sys.stderr)
        sys.exit(1)

    # Check if config file exists (if provided)
    if args.config:
        config_path = Path(args.config)
        if not config_path.exists():
            print(f"Error: Config file does not exist: {args.config}", file=sys.stderr)
            sys.exit(1)

    # Validate batch size
    if args.batch_size is not None and args.batch_size < 1:
        print("Error: Batch size must be at least 1", file=sys.stderr)
        sys.exit(1)

    # Validate retry limit
    if args.retry_limit is not None and args.retry_limit < 0:
        print("Error: Retry limit must be non-negative", file=sys.stderr)
        sys.exit(1)


def main():
    """Main entry point for the CLI."""
    parser = create_parser()
    args = parser.parse_args()
    
    # Launch TUI if flag is set
    if args.tui:
        from docx_to_notion.tui.app import DocxToNotionTUI
        app = DocxToNotionTUI()
        app.run()
        return
    
    # Validate arguments
    validate_arguments(args)
    
    # Import here to avoid circular imports and allow argument validation first
    from docx_to_notion.cli import run_migration
    
    # Run the migration
    sys.exit(run_migration(args))


if __name__ == "__main__":
    main()
