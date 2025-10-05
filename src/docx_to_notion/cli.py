"""CLI execution logic for DOCX to Notion migration."""

import argparse
import logging
import sys
from pathlib import Path

from docx_to_notion.utils.config_manager import ConfigManager
from docx_to_notion.utils.logger import setup_logging
from docx_to_notion.interfaces.migration_runner import MigrationRunner
from docx_to_notion.interfaces.output_formatter import OutputFormatter
from docx_to_notion.models.tracking import HierarchicalMigrationReport


logger = logging.getLogger(__name__)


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
        
        # Load hierarchical configuration
        print("Loading configuration...")
        config_manager = ConfigManager(config_path=args.config)
        config = config_manager.load_hierarchical_config()
        
        # Override config with command-line arguments if provided
        if args.batch_size is not None:
            config.batch_size = args.batch_size
        if args.retry_limit is not None:
            config.retry_limit = args.retry_limit
        
        # Set source folder and root page ID from command-line arguments
        config.source_folder = str(Path(args.source).resolve())
        config.root_page_id = args.root_page_id
        
        # Set preserve_root_title from command-line argument (default is True)
        config.preserve_root_title = args.preserve_root_title if hasattr(args, 'preserve_root_title') else True
        
        # Set AI optimization settings from command-line arguments if provided
        if hasattr(args, 'enable_ai_optimization') and args.enable_ai_optimization:
            config.enable_ai_optimization = True
        if hasattr(args, 'openrouter_api_key') and args.openrouter_api_key:
            config.openrouter_api_key = args.openrouter_api_key
        
        # Validate configuration (hierarchical config validates itself)
        print("Validating configuration...")
        try:
            config.validate()
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            logger.error(f"Configuration validation failed: {e}")
            return 1
        
        # Setup logging after config is loaded
        log_dir = Path(config.source_folder) / ".docx_to_notion_logs"
        setup_logging(
            log_level=config.log_level,
            log_dir=str(log_dir)
        )
        
        logger.info("=" * 60)
        logger.info("DOCX to Notion Migration Tool - Starting")
        logger.info("=" * 60)
        logger.info(f"Configuration loaded from: {args.config if args.config else 'environment variables'}")
        logger.info(f"Source folder: {config.source_folder}")
        logger.info(f"Root page ID: {config.root_page_id}")
        logger.info(f"Preserve root title: {config.preserve_root_title}")
        logger.info(f"Batch size: {config.batch_size}")
        logger.info(f"Retry limit: {config.retry_limit}")
        logger.info(f"Log level: {config.log_level}")
        logger.info(f"AI optimization: {'enabled' if config.enable_ai_optimization else 'disabled'}")
        if config.enable_ai_optimization:
            logger.info(f"AI model: {config.ai_model}")
            logger.info(f"AI timeout: {config.ai_optimization_timeout}s")
        
        print(f"✓ Configuration loaded successfully")
        print(f"  Source folder: {config.source_folder}")
        print(f"  Root page ID: {config.root_page_id}")
        print(f"  Preserve root title: {config.preserve_root_title}")
        print(f"  Batch size: {config.batch_size}")
        print(f"  Retry limit: {config.retry_limit}")
        print(f"  Log level: {config.log_level}")
        print(f"  AI optimization: {'enabled' if config.enable_ai_optimization else 'disabled'}")
        if config.enable_ai_optimization:
            print(f"  AI model: {config.ai_model}")
            print(f"  AI timeout: {config.ai_optimization_timeout}s")
        print()
        
        # Create migration runner with log callback
        def log_callback(message: str, level: str) -> None:
            """Callback to write log messages to logger."""
            log_level = getattr(logging, level, logging.INFO)
            logger.log(log_level, message)
        
        runner = MigrationRunner(
            config=config,
            log_callback=log_callback
        )
        
        # Validate root page accessibility
        print("Initializing hierarchical migration orchestrator...")
        print("Validating root page accessibility...")
        try:
            runner.validate_root_page()
            print("✓ Hierarchical orchestrator initialized")
            print("✓ Root page is accessible")
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        print()
        
        # Run migration
        print("Starting migration...")
        print("-" * 60)
        report = runner.run()
        print("-" * 60)
        print()
        
        # Display final report
        print(OutputFormatter.format_report(report))
        
        # Log final status
        if report.failed_documents > 0:
            logger.warning(f"Migration completed with {report.failed_documents} errors")
        else:
            logger.info("Migration completed successfully")
        
        # Return appropriate exit code
        if report.failed_documents > 0:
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
        logger.warning("Migration interrupted by user (KeyboardInterrupt)")
        return 130  # Standard exit code for SIGINT
        
    except Exception as e:
        print()
        print(f"Error: Migration failed: {e}", file=sys.stderr)
        logger.error(f"Migration failed with exception: {e}", exc_info=True)
        import traceback
        traceback.print_exc()
        return 1



