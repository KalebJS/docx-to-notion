"""
Main application runner for DOCX to Notion Indexer.

This module provides the ApplicationRunner class that coordinates all services
and workflows with proper error handling and graceful shutdown capabilities.
"""

import asyncio
import signal
import sys
import logging
from pathlib import Path
from typing import Optional

from .services.indexer import IndexerService
from .services.processor import ProcessorService
from .services.orchestrator import AssistantOrchestrator
from .services.mcp_client import MCPClientManager
from .services.database import DatabaseManager


logger = logging.getLogger(__name__)


class ApplicationRunner:
    """
    Main application runner that coordinates all services and workflows.
    
    This class manages the complete application lifecycle including initialization,
    workflow execution, error handling, and graceful shutdown.
    """
    
    def __init__(self):
        """Initialize the application runner."""
        self.cli_interface = None
        self.indexer_service: Optional[IndexerService] = None
        self.processor_service: Optional[ProcessorService] = None
        self.database_manager: Optional[DatabaseManager] = None
        self.mcp_client_manager: Optional[MCPClientManager] = None
        self.assistant_orchestrator: Optional[AssistantOrchestrator] = None
        
        self._shutdown_requested = False
        self._setup_signal_handlers()
    
    def _setup_signal_handlers(self) -> None:
        """Set up signal handlers for graceful shutdown."""
        def signal_handler(signum, frame):
            logger.info(f"Received signal {signum}, initiating graceful shutdown...")
            self._shutdown_requested = True
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    async def initialize_services(self, config) -> bool:
        """
        Initialize all application services.
        
        Args:
            config: Configuration object from CLI interface
            
        Returns:
            True if initialization successful, False otherwise
        """
        try:
            logger.info("Initializing application services...")
            
            # Initialize database manager
            self.database_manager = DatabaseManager(config.database_path)
            self.database_manager.initialize_database()
            logger.info("✓ Database manager initialized")
            
            # Initialize indexer service
            self.indexer_service = IndexerService(config.database_path)
            self.indexer_service.initialize()
            logger.info("✓ Indexer service initialized")
            
            # Initialize MCP client manager
            self.mcp_client_manager = MCPClientManager()
            await self.mcp_client_manager.initialize_client()
            logger.info("✓ MCP client manager initialized")
            
            # Test MCP connections
            if not await self.mcp_client_manager.test_connections():
                logger.error("MCP server connections failed")
                return False
            logger.info("✓ MCP server connections verified")
            
            # Initialize assistant orchestrator
            self.assistant_orchestrator = AssistantOrchestrator(self.mcp_client_manager)
            logger.info("✓ Assistant orchestrator initialized")
            
            # Initialize processor service
            self.processor_service = ProcessorService(
                self.database_manager,
                self.mcp_client_manager,
                self.assistant_orchestrator
            )
            logger.info("✓ Processor service initialized")
            
            logger.info("All services initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Service initialization failed: {e}")
            return False
    
    async def run_indexing_workflow(self, input_path: str) -> bool:
        """
        Run the directory indexing workflow.
        
        Args:
            input_path: Path to directory to index
            
        Returns:
            True if indexing successful, False otherwise
        """
        try:
            self.cli_interface.display_status_update("Starting directory indexing...", "info")
            
            # Run indexing with progress updates
            indexing_result = self.indexer_service.index_directory(input_path)
            
            if not indexing_result["success"]:
                self.cli_interface.display_status_update("Directory indexing failed", "error")
                return False
            
            # Display indexing results
            self.cli_interface.display_status_update(
                f"Indexing completed: {indexing_result['files_discovered']} files found, "
                f"{indexing_result['docx_files']} DOCX files ready for processing",
                "success"
            )
            
            return True
            
        except Exception as e:
            logger.error(f"Indexing workflow failed: {e}")
            self.cli_interface.display_status_update(f"Indexing failed: {e}", "error")
            return False
    
    async def run_processing_workflow(self) -> bool:
        """
        Run the document processing workflow.
        
        Returns:
            True if processing completed successfully, False otherwise
        """
        try:
            # Get processing status
            status = self.indexer_service.get_indexing_status()
            pending_docx = status.get('docx_files', {}).get('pending', 0)
            
            if pending_docx == 0:
                self.cli_interface.display_status_update("No DOCX files to process", "info")
                return True
            
            self.cli_interface.display_status_update(
                f"Starting processing of {pending_docx} DOCX files...", "info"
            )
            
            processed_count = 0
            successful_count = 0
            failed_count = 0
            
            # Process documents one by one
            while not self._shutdown_requested:
                # Check if there are more documents to process
                result = await self.processor_service.process_next_document()
                
                if result is None:
                    # No more documents to process
                    break
                
                processed_count += 1
                
                if result.success:
                    successful_count += 1
                    self.cli_interface.display_file_processing_result(
                        result.notion_page_id or "unknown", True
                    )
                else:
                    failed_count += 1
                    self.cli_interface.display_file_processing_result(
                        "unknown", False, result.error_message
                    )
                
                # Update progress
                self.cli_interface.display_progress(processed_count, pending_docx)
                
                # Check for shutdown request
                if self._shutdown_requested:
                    logger.info("Shutdown requested, stopping processing...")
                    break
            
            # Display final results
            self.cli_interface.display_status_update(
                f"Processing completed: {successful_count} successful, {failed_count} failed",
                "success" if failed_count == 0 else "warning"
            )
            
            return True
            
        except Exception as e:
            logger.error(f"Processing workflow failed: {e}")
            self.cli_interface.display_status_update(f"Processing failed: {e}", "error")
            return False
    
    async def run_complete_workflow(self, input_path: str, notion_page_id: str) -> bool:
        """
        Run the complete workflow from indexing to processing.
        
        Args:
            input_path: Directory path to scan and process
            notion_page_id: Target Notion page ID
            
        Returns:
            True if workflow completed successfully, False otherwise
        """
        try:
            # Set the root parent ID for the processor service
            if self.processor_service:
                self.processor_service._get_root_parent_id = lambda: notion_page_id
            
            # Run indexing workflow
            if not await self.run_indexing_workflow(input_path):
                return False
            
            # Check if user wants to continue with processing
            if not self.cli_interface.prompt_continue("Proceed with document processing?"):
                self.cli_interface.display_status_update("Processing cancelled by user", "info")
                return True
            
            # Run processing workflow
            if not await self.run_processing_workflow():
                return False
            
            # Display final summary
            await self._display_final_summary()
            
            return True
            
        except Exception as e:
            logger.error(f"Complete workflow failed: {e}")
            self.cli_interface.display_status_update(f"Workflow failed: {e}", "error")
            return False
    
    async def _display_final_summary(self) -> None:
        """Display comprehensive final summary of processing results."""
        try:
            if self.processor_service:
                status = self.processor_service.get_comprehensive_status()
                
                if 'error' not in status:
                    db_summary = status['database_summary']
                    
                    # Create summary object for CLI display
                    from .cli.interface import ProcessingSummary
                    summary = ProcessingSummary(
                        total_files=db_summary['total_files'],
                        completed=db_summary['docx_files']['completed'],
                        failed=db_summary['docx_files']['failed'],
                        skipped=db_summary['other_files']['total'],
                        pending=db_summary['docx_files']['pending'],
                        processing_time=0.0  # Could be tracked if needed
                    )
                    
                    self.cli_interface.display_processing_summary(summary)
                else:
                    self.cli_interface.display_status_update(
                        f"Could not generate summary: {status['error']}", "warning"
                    )
        except Exception as e:
            logger.error(f"Failed to display final summary: {e}")
    
    async def cleanup_services(self) -> None:
        """Clean up all services and resources."""
        try:
            logger.info("Cleaning up application services...")
            
            if self.mcp_client_manager:
                await self.mcp_client_manager.cleanup_connections()
                logger.info("✓ MCP client manager cleaned up")
            
            if self.indexer_service:
                self.indexer_service.cleanup()
                logger.info("✓ Indexer service cleaned up")
            
            if self.database_manager:
                self.database_manager.close_connection()
                logger.info("✓ Database manager cleaned up")
            
            logger.info("All services cleaned up successfully")
            
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
    
    async def run_application(self, input_path: str, notion_page_id: str, config) -> int:
        """
        Run the complete application workflow.
        
        Args:
            input_path: Directory path to scan and process
            notion_page_id: Target Notion page ID
            config: Configuration object from CLI
            
        Returns:
            Exit code (0 for success, 1 for failure)
        """
        try:
            # Import CLI interface here to avoid circular imports
            from .cli.interface import CLIInterface
            
            # Initialize CLI interface
            self.cli_interface = CLIInterface()
            self.cli_interface.config = config
            
            # Initialize services
            if not await self.initialize_services(config):
                self.cli_interface.display_status_update("Service initialization failed", "error")
                return 1
            
            # Run complete workflow
            success = await self.run_complete_workflow(input_path, notion_page_id)
            
            return 0 if success else 1
            
        except KeyboardInterrupt:
            logger.info("Application interrupted by user")
            if self.cli_interface:
                self.cli_interface.display_status_update("Application interrupted by user", "warning")
            return 1
        except Exception as e:
            logger.error(f"Application failed: {e}")
            if self.cli_interface:
                self.cli_interface.display_status_update(f"Application failed: {e}", "error")
            return 1
        finally:
            await self.cleanup_services()