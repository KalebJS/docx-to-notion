"""CLI execution logic for DOCX to Notion migration."""

import argparse
import sys
from pathlib import Path

from docx_to_notion.utils.config_manager import ConfigManager
from docx_to_notion.orchestrator import MigrationOrchestrator
from docx_to_notion.models.tracking import MigrationReport


def run_migration(args: argparse.Namespace) -> int:
    """
    Execute the migration process.
    
    Args:
        args: Parsed command-line arguments
        
    Returns:
        Exit code (0 for success, 1 for failure)
    """
    try:
        print("=" * 60)
        print("DOCX to Notion Migration Tool")
        print("=" * 60)
        print()
        
        # Load configuration
        print("Loading configuration...")
        config_manager = ConfigManager(config_path=args.config)
        config = config_manager.load_config()
        
        # Override config with command-line arguments if provided
        if args.batch_size is not None:
            config.batch_size = args.batch_size
        if args.retry_limit is not None:
            config.retry_limit = args.retry_limit
        
        # Set source folder from command-line argument
        config.source_folder = str(Path(args.source).resolve())
        
        # Validate configuration
        print("Validating configuration...")
        if not config_manager.validate_config(config):
            print("Error: Invalid configuration", file=sys.stderr)
            return 1
        
        print(f"✓ Configuration loaded successfully")
        print(f"  Source folder: {config.source_folder}")
        print(f"  Batch size: {config.batch_size}")
        print(f"  Retry limit: {config.retry_limit}")
        print()
        
        # Create orchestrator
        print("Initializing migration orchestrator...")
        orchestrator = MigrationOrchestrator(config)
        print("✓ Orchestrator initialized")
        print()
        
        # Run migration
        print("Starting migration...")
        print("-" * 60)
        report = orchestrator.run()
        print("-" * 60)
        print()
        
        # Display final report
        print_migration_report(report)
        
        # Return appropriate exit code
        if report.failed > 0:
            print()
            print("⚠ Migration completed with errors")
            return 1
        else:
            print()
            print("✓ Migration completed successfully!")
            return 0
            
    except KeyboardInterrupt:
        print()
        print()
        print("Migration interrupted by user")
        print("Note: Partial progress has been saved to Notion")
        return 130  # Standard exit code for SIGINT
        
    except Exception as e:
        print()
        print(f"Error: Migration failed: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


def print_migration_report(report: MigrationReport) -> None:
    """
    Print the migration report in a formatted way.
    
    Args:
        report: MigrationReport object
    """
    print("=" * 60)
    print("MIGRATION REPORT")
    print("=" * 60)
    print()
    
    # Summary statistics
    print(f"Total files:      {report.total_files}")
    print(f"Successful:       {report.successful} ({_percentage(report.successful, report.total_files)}%)")
    print(f"Failed:           {report.failed} ({_percentage(report.failed, report.total_files)}%)")
    print(f"Skipped:          {report.skipped} ({_percentage(report.skipped, report.total_files)}%)")
    print()
    
    # Duration
    duration_minutes = report.duration_seconds / 60
    if duration_minutes < 1:
        print(f"Duration:         {report.duration_seconds:.1f} seconds")
    else:
        print(f"Duration:         {duration_minutes:.1f} minutes ({report.duration_seconds:.1f} seconds)")
    print()
    
    # Failed files details
    if report.failed_files:
        print("Failed Files:")
        print("-" * 60)
        for file_path, error_message in report.failed_files:
            print(f"  • {file_path}")
            print(f"    Error: {error_message}")
            print()


def _percentage(count: int, total: int) -> str:
    """Calculate percentage and format as string."""
    if total == 0:
        return "0.0"
    return f"{(count / total * 100):.1f}"
