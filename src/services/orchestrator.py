"""
Assistant Orchestrator for coordinating document processing with AI assistant.

This module provides the AssistantOrchestrator class that manages interactions
with AI assistants, coordinates MCP tool usage, and handles document processing
workflows while managing context and memory constraints.
"""

import asyncio
import logging
import time
from datetime import datetime
from typing import Any

from langgraph.graph.state import CompiledStateGraph

from src.services.agent import AgentChain

from ..models.data_models import FileInfo, ProcessingResult

logger = logging.getLogger(__name__)


class AssistantOrchestrationError(Exception):
    """Raised when assistant orchestration fails."""

    pass


class AssistantOrchestrator:
    """
    Coordinates with AI assistant to process documents using MCP tools.

    This class manages the interaction between AI assistants and MCP tools,
    handles prompt generation, processes assistant responses, and manages
    context reset between document processing sessions.
    """

    def __init__(self, agent: AgentChain):
        """
        Initialize the Assistant Orchestrator.

        Args:
            mcp_client_manager: Initialized MCP client manager for tool access.
        """
        self._conversation_context: list[Any] = []
        self._processing_start_time: float | None = None
        self._agent: AgentChain = agent

    async def process_document_with_assistant(self, file_info: FileInfo, parent_notion_id: str) -> ProcessingResult:
        """
        Coordinate the complete document processing workflow with the AI assistant.

        This method orchestrates the entire process of converting a DOCX file to a Notion page
        by providing the assistant with appropriate tools and handling the response.

        Args:
            file_info: Information about the file to be processed.
            parent_notion_id: ID of the parent Notion page.

        Returns:
            ProcessingResult containing the outcome of the processing attempt.
        """
        self._processing_start_time = time.time()

        try:
            # Validate input parameters
            if not file_info or not file_info.file_path:
                return ProcessingResult(
                    success=False,
                    error_message="Invalid file_info provided",
                    processing_time=self._get_processing_time(),
                )

            if not parent_notion_id or not parent_notion_id.strip():
                return ProcessingResult(
                    success=False,
                    error_message="Invalid parent_notion_id provided",
                    processing_time=self._get_processing_time(),
                )

            logger.info(f"Starting assistant processing for file: {file_info.file_path}")

            # Process the document with error handling and validation
            result = await self._process_with_error_handling(file_info, parent_notion_id)

            # Validate the result before returning
            if not self.validate_processing_result(result):
                logger.error(f"Invalid processing result for {file_info.file_path}")
                return ProcessingResult(
                    success=False,
                    error_message="Processing result validation failed",
                    processing_time=self._get_processing_time(),
                )

            return result

        except Exception as e:
            error_msg = f"Assistant orchestration failed for {file_info.file_path}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return ProcessingResult(
                success=False,
                error_message=error_msg,
                processing_time=self._get_processing_time(),
            )

    async def _process_with_error_handling(self, file_info: FileInfo, parent_notion_id: str) -> ProcessingResult:
        """
        Process document with comprehensive error handling and recovery.

        Args:
            prompt: The processing prompt for the assistant.
            tools: Available MCP tools for processing.
            file_info: Information about the file being processed.

        Returns:
            ProcessingResult with detailed error information if processing fails.
        """
        try:
            # Simulate processing result - this would be replaced with actual assistant integration
            result = await self._agent.ainvoke({"file_path": file_info.file_path, "parent_notion_id": parent_notion_id})

            # Add additional validation for successful results
            if result.success and result.notion_page_id:
                # Verify the Notion page was actually created (in real implementation)
                logger.info(f"Document processing completed successfully for {file_info.file_path}")
                return ProcessingResult(success=True, notion_page_id=result.notion_page_id)
            else:
                # Handle explicit failure
                logger.error(f"Document processing failed for {file_info.file_path}: {result.processing_errors}")
                return ProcessingResult(success=False, error_message=result.processing_errors)

        except asyncio.TimeoutError:
            error_msg = f"Processing timeout for {file_info.file_path}"
            logger.error(error_msg)
            return ProcessingResult(
                success=False,
                error_message=error_msg,
                processing_time=self._get_processing_time(),
            )
        except MemoryError:
            error_msg = f"Memory error during processing of {file_info.file_path}"
            logger.error(error_msg)
            return ProcessingResult(
                success=False,
                error_message=error_msg,
                processing_time=self._get_processing_time(),
            )
        except Exception as e:
            error_msg = f"Unexpected error during processing of {file_info.file_path}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return ProcessingResult(
                success=False,
                error_message=error_msg,
                processing_time=self._get_processing_time(),
            )

    async def _async_sleep(self, seconds: float) -> None:
        """Async sleep helper for simulation."""
        import asyncio

        await asyncio.sleep(seconds)

    def reset_context(self) -> None:
        """
        Reset the conversation context between document processing sessions.

        This method clears the conversation history and resets internal state
        to manage memory constraints and ensure clean context for each new
        document processing session.
        """
        self._conversation_context.clear()
        self._processing_start_time = None
        logger.info("Assistant context reset completed")

    def _get_processing_time(self) -> float:
        """
        Calculate the processing time since the start of the current operation.

        Returns:
            Processing time in seconds, or 0.0 if no processing is active.
        """
        if self._processing_start_time is None:
            return 0.0
        return time.time() - self._processing_start_time

    def validate_processing_result(self, result: ProcessingResult | Any) -> bool:
        """
        Validate a processing result to ensure it meets expected criteria.

        Args:
            result: The processing result to validate.

        Returns:
            True if the result is valid, False otherwise.
        """
        if not isinstance(result, ProcessingResult):
            logger.error("Invalid result type: expected ProcessingResult")
            return False

        if result.success:
            if not result.notion_page_id:
                logger.error("Successful result missing notion_page_id")
                return False
        else:
            if not result.error_message:
                logger.error("Failed result missing error_message")
                return False

        return True
