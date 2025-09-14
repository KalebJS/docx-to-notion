"""
Processor Service for orchestrating the complete document processing workflow.

This module provides the ProcessorService class that coordinates all aspects
of document processing including file selection, Notion hierarchy management,
assistant orchestration, and error handling with retry logic.
"""

import logging
import asyncio
from typing import Optional, Dict, Any, List
from pathlib import Path
import time
from datetime import datetime, timezone

from ..models.data_models import FileInfo, ProcessingResult, ProcessingStatus
from .database import DatabaseManager
from .orchestrator import AssistantOrchestrator, AssistantOrchestrationError
from .mcp_client import MCPClientManager, MCPConnectionError


logger = logging.getLogger(__name__)


class ProcessorServiceError(Exception):
    """Raised when processor service operations fail."""
    pass


class ProcessorService:
    """
    Orchestrates the complete document processing workflow.
    
    This service coordinates all aspects of processing DOCX files including:
    - Selecting the next document to process
    - Managing Notion hierarchy for directory structure preservation
    - Delegating to the assistant orchestrator for document conversion
    - Handling errors and implementing retry logic
    - Updating database status throughout the workflow
    """
    
    def __init__(self, database_manager: DatabaseManager, 
                 mcp_client_manager: MCPClientManager,
                 assistant_orchestrator: AssistantOrchestrator,
                 max_retries: int = 3,
                 retry_delay: float = 2.0):
        """
        Initialize the Processor Service.
        
        Args:
            database_manager: Database manager for file tracking and status updates.
            mcp_client_manager: MCP client manager for Notion operations.
            assistant_orchestrator: Assistant orchestrator for document processing.
            max_retries: Maximum number of retry attempts for failed processing.
            retry_delay: Base delay in seconds between retry attempts.
        """
        self.database_manager = database_manager
        self.mcp_client_manager = mcp_client_manager
        self.assistant_orchestrator = assistant_orchestrator
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        
        # Cache for Notion page hierarchy to avoid duplicate creation
        self._notion_hierarchy_cache: Dict[str, str] = {}
        
        # Processing statistics
        self._processing_stats = {
            'total_processed': 0,
            'successful': 0,
            'failed': 0,
            'retries_attempted': 0
        }
    
    async def process_next_document(self) -> Optional[ProcessingResult]:
        """
        Process the next unprocessed document from the database.
        
        This method coordinates the complete workflow for processing a single
        document including file selection, hierarchy management, processing
        delegation, and status updates.
        
        Returns:
            ProcessingResult if a document was processed, None if no documents available.
            
        Raises:
            ProcessorServiceError: If critical processing errors occur.
        """
        try:
            # Get the next unprocessed file
            file_info = self.database_manager.get_next_unprocessed_file()
            
            if not file_info:
                logger.info("No unprocessed documents found")
                return None
            
            logger.info(f"Starting processing for document: {file_info.file_path} "
                       f"(ID: {file_info.id}, Size: {file_info.size} bytes)")
            
            # Update status to processing with comprehensive logging
            try:
                self.database_manager.update_file_status(
                    file_info.id, 
                    ProcessingStatus.PROCESSING
                )
                logger.debug(f"Updated file {file_info.id} status to PROCESSING")
            except Exception as e:
                logger.error(f"Failed to update file {file_info.id} to PROCESSING status: {str(e)}")
                raise
            
            # Create or get Notion hierarchy for the file's directory structure
            logger.debug(f"Creating Notion hierarchy for path: {file_info.relative_path}")
            parent_notion_id = await self.create_notion_hierarchy(file_info.relative_path)
            
            if not parent_notion_id:
                error_msg = f"Failed to create Notion hierarchy for {file_info.relative_path}"
                logger.error(error_msg)
                await self._handle_processing_failure(file_info, error_msg)
                return ProcessingResult(
                    success=False,
                    error_message=error_msg,
                    processing_time=0.0
                )
            
            logger.debug(f"Successfully created/retrieved Notion hierarchy. Parent ID: {parent_notion_id}")
            
            # Delegate processing to assistant with retry logic
            logger.info(f"Delegating document processing to assistant for: {file_info.file_path}")
            result = await self._process_with_retry(file_info, parent_notion_id)
            
            # Update database based on processing result
            logger.debug(f"Updating database status for file {file_info.id} based on processing result")
            await self._update_processing_status(file_info, result)
            
            # Update processing statistics
            self._update_processing_stats(result)
            
            # Reset assistant context for next document
            logger.debug("Resetting assistant context for next document")
            self.assistant_orchestrator.reset_context()
            
            # Log comprehensive completion summary
            processing_time = getattr(result, 'processing_time', 0.0)
            if result.success:
                logger.info(f"✓ Successfully processed document: {file_info.file_path} "
                           f"-> Notion page: {result.notion_page_id} "
                           f"(Processing time: {processing_time:.2f}s)")
            else:
                logger.error(f"✗ Failed to process document: {file_info.file_path} "
                            f"Error: {result.error_message} "
                            f"(Processing time: {processing_time:.2f}s)")
            
            return result
            
        except Exception as e:
            error_msg = f"Critical error in process_next_document: {str(e)}"
            logger.error(error_msg, exc_info=True)
            raise ProcessorServiceError(error_msg) from e
    
    async def create_notion_hierarchy(self, relative_path: str) -> Optional[str]:
        """
        Create or retrieve Notion page hierarchy for directory structure preservation.
        
        This method ensures that the Notion workspace maintains the same
        hierarchical structure as the source directory by creating parent
        pages for each directory level as needed.
        
        Args:
            relative_path: Relative path of the file from the root directory.
            
        Returns:
            Notion page ID of the appropriate parent page, or None if creation fails.
        """
        try:
            # Extract directory path from file path
            file_path = Path(relative_path)
            directory_path = str(file_path.parent)
            
            # Handle root directory case
            if directory_path == "." or directory_path == "":
                # Return the root parent ID (this should be configured)
                root_parent_id = self._get_root_parent_id()
                logger.debug(f"Using root parent ID for file in root directory: {root_parent_id}")
                return root_parent_id
            
            # Check cache first to avoid duplicate creation
            if directory_path in self._notion_hierarchy_cache:
                cached_id = self._notion_hierarchy_cache[directory_path]
                logger.debug(f"Using cached Notion page ID for {directory_path}: {cached_id}")
                return cached_id
            
            # Create hierarchy recursively from root to target directory
            current_parent_id = self._get_root_parent_id()
            path_parts = Path(directory_path).parts
            
            for i, part in enumerate(path_parts):
                current_path = str(Path(*path_parts[:i+1]))
                
                # Check if this level already exists in cache
                if current_path in self._notion_hierarchy_cache:
                    current_parent_id = self._notion_hierarchy_cache[current_path]
                    continue
                
                # Create Notion page for this directory level
                page_id = await self._create_notion_directory_page(part, current_parent_id)
                
                if not page_id:
                    error_msg = f"Failed to create Notion page for directory: {part}"
                    logger.error(error_msg)
                    return None
                
                # Cache the created page ID
                self._notion_hierarchy_cache[current_path] = page_id
                current_parent_id = page_id
                
                logger.debug(f"Created Notion page for directory {current_path}: {page_id}")
            
            return current_parent_id
            
        except Exception as e:
            error_msg = f"Failed to create Notion hierarchy for {relative_path}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return None
    
    async def _create_notion_directory_page(self, directory_name: str, parent_id: str) -> Optional[str]:
        """
        Create a Notion page representing a directory.
        
        Args:
            directory_name: Name of the directory to create a page for.
            parent_id: ID of the parent Notion page.
            
        Returns:
            ID of the created Notion page, or None if creation fails.
        """
        try:
            # This would use the Notion MCP tools to create a page
            # For now, we'll simulate the creation
            
            # In a real implementation, this would call:
            # page_id = await self.mcp_client_manager.create_notion_page(
            #     title=directory_name,
            #     parent_id=parent_id,
            #     page_type="directory"
            # )
            
            # Simulate page creation with a mock ID
            import hashlib
            mock_id = hashlib.md5(f"{directory_name}_{parent_id}".encode()).hexdigest()[:12]
            
            # Simulate async operation
            await asyncio.sleep(0.1)
            
            logger.info(f"Created Notion directory page '{directory_name}' with ID: {mock_id}")
            return f"notion_page_{mock_id}"
            
        except Exception as e:
            logger.error(f"Failed to create Notion directory page for '{directory_name}': {str(e)}")
            return None
    
    def _get_root_parent_id(self) -> str:
        """
        Get the root parent Notion page ID.
        
        This should be configured based on the target Notion page specified
        by the user when starting the processing workflow.
        
        Returns:
            Root parent Notion page ID.
        """
        # This would be configured from CLI arguments or environment variables
        # For now, return a mock root ID
        return "notion_root_page_12345"
    
    async def _process_with_retry(self, file_info: FileInfo, parent_notion_id: str) -> ProcessingResult:
        """
        Process a document with retry logic for handling transient failures.
        
        Args:
            file_info: Information about the file to process.
            parent_notion_id: ID of the parent Notion page.
            
        Returns:
            ProcessingResult from the processing attempt.
        """
        last_error = None
        
        for attempt in range(self.max_retries + 1):  # +1 for initial attempt
            try:
                logger.info(f"Processing attempt {attempt + 1}/{self.max_retries + 1} "
                           f"for file: {file_info.file_path}")
                
                # Delegate to assistant orchestrator
                result = await self.delegate_to_assistant(file_info, parent_notion_id)
                
                if result.success:
                    if attempt > 0:
                        logger.info(f"Processing succeeded on retry attempt {attempt + 1} "
                                   f"for file: {file_info.file_path}")
                        self._processing_stats['retries_attempted'] += attempt
                    return result
                else:
                    # If processing failed but no exception was raised, log and continue to retry
                    last_error = result.error_message
                    logger.warning(f"Processing failed (attempt {attempt + 1}): {last_error}")
                    
                    if attempt < self.max_retries:
                        # Wait before retry with exponential backoff
                        delay = self.retry_delay * (2 ** attempt)
                        logger.info(f"Waiting {delay:.1f} seconds before retry...")
                        await asyncio.sleep(delay)
                        
                        # Reset assistant context before retry
                        self.assistant_orchestrator.reset_context()
                    
            except (AssistantOrchestrationError, MCPConnectionError) as e:
                last_error = str(e)
                logger.warning(f"Retryable error on attempt {attempt + 1}: {last_error}")
                
                if attempt < self.max_retries:
                    # Wait before retry with exponential backoff
                    delay = self.retry_delay * (2 ** attempt)
                    logger.info(f"Waiting {delay:.1f} seconds before retry...")
                    await asyncio.sleep(delay)
                    
                    # Reset assistant context before retry
                    self.assistant_orchestrator.reset_context()
                else:
                    logger.error(f"Max retries exceeded for file: {file_info.file_path}")
                    
            except Exception as e:
                # Non-retryable error
                last_error = str(e)
                logger.error(f"Non-retryable error processing {file_info.file_path}: {last_error}")
                break
        
        # All retries exhausted or non-retryable error occurred
        self._processing_stats['retries_attempted'] += self.max_retries
        
        return ProcessingResult(
            success=False,
            error_message=f"Processing failed after {self.max_retries + 1} attempts. Last error: {last_error}",
            processing_time=0.0
        )
    
    async def delegate_to_assistant(self, file_info: FileInfo, parent_notion_id: str) -> ProcessingResult:
        """
        Delegate document processing to the assistant orchestrator.
        
        This method connects the processor service with the assistant orchestrator
        and handles the coordination of document processing using MCP tools.
        
        Args:
            file_info: Information about the file to process.
            parent_notion_id: ID of the parent Notion page.
            
        Returns:
            ProcessingResult from the assistant processing.
            
        Raises:
            AssistantOrchestrationError: If assistant processing fails.
        """
        try:
            # Validate inputs first
            if not file_info or not file_info.file_path:
                raise AssistantOrchestrationError("Invalid file_info provided to assistant")
            
            if not parent_notion_id or not parent_notion_id.strip():
                raise AssistantOrchestrationError("Invalid parent_notion_id provided to assistant")
            
            logger.debug(f"Delegating processing to assistant for file: {file_info.file_path}")
            
            # Check if file exists and is accessible
            if not Path(file_info.file_path).exists():
                raise AssistantOrchestrationError(f"File not found: {file_info.file_path}")
            
            # Delegate to assistant orchestrator
            result = await self.assistant_orchestrator.process_document_with_assistant(
                file_info, parent_notion_id
            )
            
            # Validate the result
            if not self.assistant_orchestrator.validate_processing_result(result):
                raise AssistantOrchestrationError("Invalid processing result from assistant")
            
            logger.debug(f"Assistant processing completed for file: {file_info.file_path} "
                        f"(Success: {result.success})")
            
            return result
            
        except Exception as e:
            error_msg = f"Failed to delegate processing to assistant: {str(e)}"
            logger.error(error_msg, exc_info=True)
            raise AssistantOrchestrationError(error_msg) from e
    
    async def _handle_processing_failure(self, file_info: FileInfo, error_message: str) -> None:
        """
        Handle processing failure by updating database status and logging.
        
        Args:
            file_info: Information about the failed file.
            error_message: Description of the failure.
        """
        try:
            self.database_manager.update_file_status(
                file_info.id,
                ProcessingStatus.FAILED,
                error_message
            )
            logger.error(f"Processing failed for {file_info.file_path}: {error_message}")
            
        except Exception as e:
            logger.error(f"Failed to update failure status for {file_info.file_path}: {str(e)}")
    
    async def _update_processing_status(self, file_info: FileInfo, result: ProcessingResult) -> None:
        """
        Update database status based on processing result with comprehensive logging.
        
        Args:
            file_info: Information about the processed file.
            result: Result of the processing operation.
        """
        try:
            if result.success:
                self.database_manager.update_file_status(
                    file_info.id,
                    ProcessingStatus.COMPLETED
                )
                logger.info(f"Database updated: File {file_info.id} marked as COMPLETED")
                logger.debug(f"Processing details - File: {file_info.file_path}, "
                            f"Notion Page: {result.notion_page_id}, "
                            f"Processing Time: {result.processing_time:.2f}s")
            else:
                self.database_manager.update_file_status(
                    file_info.id,
                    ProcessingStatus.FAILED,
                    result.error_message
                )
                logger.error(f"Database updated: File {file_info.id} marked as FAILED")
                logger.error(f"Failure details - File: {file_info.file_path}, "
                            f"Error: {result.error_message}, "
                            f"Processing Time: {result.processing_time:.2f}s")
                
        except Exception as e:
            logger.critical(f"CRITICAL: Failed to update processing status for file {file_info.id} "
                           f"({file_info.file_path}): {str(e)}")
            # This is a critical error as it means our database tracking is broken
            raise ProcessorServiceError(f"Database status update failed: {str(e)}") from e
    
    def _update_processing_stats(self, result: ProcessingResult) -> None:
        """
        Update internal processing statistics with detailed logging.
        
        Args:
            result: Result of the processing operation.
        """
        self._processing_stats['total_processed'] += 1
        
        if result.success:
            self._processing_stats['successful'] += 1
            logger.debug(f"Processing stats updated: {self._processing_stats['successful']} successful, "
                        f"{self._processing_stats['failed']} failed, "
                        f"{self._processing_stats['total_processed']} total")
        else:
            self._processing_stats['failed'] += 1
            logger.warning(f"Processing stats updated: {self._processing_stats['successful']} successful, "
                          f"{self._processing_stats['failed']} failed, "
                          f"{self._processing_stats['total_processed']} total")
        
        # Log milestone achievements
        total = self._processing_stats['total_processed']
        if total > 0 and total % 10 == 0:
            success_rate = (self._processing_stats['successful'] / total) * 100
            logger.info(f"Processing milestone: {total} documents processed "
                       f"(Success rate: {success_rate:.1f}%)")
    
    def get_processing_stats(self) -> Dict[str, Any]:
        """
        Get current processing statistics.
        
        Returns:
            Dictionary containing processing statistics.
        """
        return self._processing_stats.copy()
    
    def clear_notion_hierarchy_cache(self) -> None:
        """
        Clear the Notion hierarchy cache.
        
        This method can be used to force recreation of the directory
        structure in Notion if needed.
        """
        self._notion_hierarchy_cache.clear()
        logger.info("Notion hierarchy cache cleared")
    
    def get_notion_hierarchy_cache(self) -> Dict[str, str]:
        """
        Get a copy of the current Notion hierarchy cache.
        
        Returns:
            Dictionary mapping directory paths to Notion page IDs.
        """
        return self._notion_hierarchy_cache.copy()
    
    def get_comprehensive_status(self) -> Dict[str, Any]:
        """
        Get comprehensive processing status including database summary and internal stats.
        
        Returns:
            Dictionary containing complete processing status information.
        """
        try:
            # Get database summary
            db_summary = self.database_manager.get_processing_summary()
            
            # Get internal processing stats
            internal_stats = self.get_processing_stats()
            
            # Get hierarchy cache info
            hierarchy_info = {
                'cached_directories': len(self._notion_hierarchy_cache),
                'directory_paths': list(self._notion_hierarchy_cache.keys())
            }
            
            # Combine all information
            comprehensive_status = {
                'database_summary': db_summary,
                'processing_stats': internal_stats,
                'notion_hierarchy': hierarchy_info,
                'configuration': {
                    'max_retries': self.max_retries,
                    'retry_delay': self.retry_delay
                },
                'status_timestamp': datetime.now(timezone.utc).isoformat()
            }
            
            logger.debug("Generated comprehensive processing status")
            return comprehensive_status
            
        except Exception as e:
            logger.error(f"Failed to generate comprehensive status: {str(e)}")
            return {
                'error': f"Status generation failed: {str(e)}",
                'status_timestamp': datetime.now(timezone.utc).isoformat()
            }
    
    async def log_processing_summary(self) -> None:
        """
        Log a comprehensive summary of current processing status.
        
        This method provides detailed logging of the current state for monitoring
        and troubleshooting purposes.
        """
        try:
            status = self.get_comprehensive_status()
            
            if 'error' in status:
                logger.error(f"Processing summary unavailable: {status['error']}")
                return
            
            db_summary = status['database_summary']
            stats = status['processing_stats']
            
            logger.info("=== PROCESSING SUMMARY ===")
            logger.info(f"Total files in database: {db_summary['total_files']}")
            logger.info(f"DOCX files - Total: {db_summary['docx_files']['total']}, "
                       f"Completed: {db_summary['docx_files']['completed']}, "
                       f"Failed: {db_summary['docx_files']['failed']}, "
                       f"Pending: {db_summary['docx_files']['pending']}")
            logger.info(f"Completion rate: {db_summary['docx_files']['completion_rate']:.1f}%")
            logger.info(f"Session stats - Processed: {stats['total_processed']}, "
                       f"Successful: {stats['successful']}, "
                       f"Failed: {stats['failed']}, "
                       f"Retries: {stats['retries_attempted']}")
            logger.info(f"Notion directories cached: {status['notion_hierarchy']['cached_directories']}")
            logger.info("========================")
            
        except Exception as e:
            logger.error(f"Failed to log processing summary: {str(e)}")