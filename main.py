"""
Main entry point for the DOCX to Notion Indexer application.

This module provides the main entry point that delegates to the CLI interface
for argument parsing and user interaction.
"""

import sys

from src.cli.interface import main as cli_main


def main():
    """
    Main entry point for the DOCX to Notion Indexer application.
    
    This function serves as the primary entry point and delegates to the
    CLI interface for argument parsing and user interaction.
    """
    try:
        # Use the CLI main function which handles argument parsing
        cli_main()
    except KeyboardInterrupt:
        print("\nApplication interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"Application failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
