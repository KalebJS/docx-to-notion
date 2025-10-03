"""Command-line interface for DOCX to Notion migration tool."""

import argparse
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
  # Basic usage with environment variables
  docx-to-notion --source /path/to/docs

  # With config file
  docx-to-notion --source /path/to/docs --config config.json

  # With custom batch size and retry limit
  docx-to-notion --source /path/to/docs --batch-size 20 --retry-limit 5
        """,
    )

    # Required arguments
    parser.add_argument(
        "--source",
        type=str,
        required=True,
        help="Path to the source folder containing DOCX files",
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

    return parser


def validate_arguments(args: argparse.Namespace) -> None:
    """Validate parsed arguments."""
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
    
    # Validate arguments
    validate_arguments(args)
    
    # Import here to avoid circular imports and allow argument validation first
    from docx_to_notion.cli import run_migration
    
    # Run the migration
    sys.exit(run_migration(args))


if __name__ == "__main__":
    main()
