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
from src.services.mcp_client import MCPClientManager, MCPConnectionError

from ..models.data_models import FileInfo, ProcessingResult, AssistantPrompt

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

    def __init__(self, agent: AgentChain, mcp_client_manager: MCPClientManager | None = None):
        """
        Initialize the Assistant Orchestrator.

        Args:
            agent: The agent chain for processing documents.
            mcp_client_manager: Initialized MCP client manager for tool access.
        """
        self._conversation_context: list[Any] = []
        self._processing_start_time: float | None = None
        self._agent: AgentChain = agent
        self._mcp_client_manager = mcp_client_manager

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
            file_info: Information about the file being processed.
            parent_notion_id: ID of the parent Notion page.

        Returns:
            ProcessingResult with detailed error information if processing fails.
        """
        max_retries = 3
        retry_delay = 1.0

        for attempt in range(max_retries):
            try:
                # Try to get MCP tools with retry mechanism
                tools = []
                if self._mcp_client_manager:
                    try:
                        tools = await self._mcp_client_manager.get_tools_for_assistant()
                    except MCPConnectionError as e:
                        logger.warning(f"MCP connection failed (attempt {attempt + 1}/{max_retries}): {str(e)}")
                        if attempt < max_retries - 1:
                            await asyncio.sleep(retry_delay)
                            continue
                        else:
                            return ProcessingResult(
                                success=False,
                                error_message="No MCP tools available after retries",
                                processing_time=self._get_processing_time(),
                            )
                    except Exception as e:
                        logger.warning(f"General error getting MCP tools (attempt {attempt + 1}/{max_retries}): {str(e)}")
                        if attempt < max_retries - 1:
                            await asyncio.sleep(retry_delay)
                            continue
                        else:
                            return ProcessingResult(
                                success=False,
                                error_message="No MCP tools available after retries",
                                processing_time=self._get_processing_time(),
                            )

                # Check if we have tools
                if not tools:
                    return ProcessingResult(
                        success=False,
                        error_message="No MCP tools available",
                        processing_time=self._get_processing_time(),
                    )

                # Process with the agent
                result = await self._agent.ainvoke({"file_path": file_info.file_path, "parent_notion_id": parent_notion_id})

                # Add additional validation for successful results
                if result.success and result.notion_page_id:
                    logger.info(f"Document processing completed successfully for {file_info.file_path}")
                    return ProcessingResult(success=True, notion_page_id=result.notion_page_id, processing_time=self._get_processing_time())
                else:
                    logger.error(f"Document processing failed for {file_info.file_path}: {result.processing_errors}")
                    return ProcessingResult(success=False, error_message=result.processing_errors, processing_time=self._get_processing_time())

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

        # This should not be reached, but just in case
        return ProcessingResult(
            success=False,
            error_message="Maximum retries exceeded",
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

        # Check for negative processing time
        if result.processing_time < 0:
            logger.error("Processing time cannot be negative")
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

    def create_processing_prompt(self, file_path: str, parent_notion_id: str) -> AssistantPrompt:
        """
        Create a processing prompt for the AI assistant.

        Args:
            file_path: Path to the file to be processed.
            parent_notion_id: ID of the parent Notion page.

        Returns:
            AssistantPrompt object with instruction and available tools.
        """
        instruction = f"""
        You are tasked with converting a Microsoft Word document to a Notion page while preserving its structure and content.

        **Document to Process:**
        - File Path: {file_path}
        - Target Parent Page ID: {parent_notion_id}

        **Your Task:**
        1. Use the Word MCP tools to extract the complete content from the DOCX file
        2. Analyze the document structure including headings, paragraphs, lists, and tables
        3. Use the Notion MCP tools to create a new page under the parent page ID
        4. Map the document elements to appropriate Notion blocks while preserving hierarchy

        **Important Guidelines:**
        - Preserve the original document hierarchy and structure
        - Maintain text formatting where possible
        - Use appropriate Notion block types for each content element
        - Handle any errors gracefully and report specific issues
        """

        # Get available tools from MCP client if available
        available_tools = [
            "word_extract_content",
            "word_get_document_info", 
            "notion_create_page",
            "notion_create_block",
            "notion_update_page"
        ]

        return AssistantPrompt(
            instruction=instruction.strip(),
            file_path=file_path,
            parent_notion_id=parent_notion_id,
            available_tools=available_tools
        )

    def handle_assistant_response(self, response: Any) -> ProcessingResult:
        """
        Handle and validate assistant response.

        Args:
            response: Response from the AI assistant.

        Returns:
            ProcessingResult based on the assistant response.
        """
        try:
            if hasattr(response, 'success') and hasattr(response, 'notion_page_id'):
                if response.success:
                    return ProcessingResult(
                        success=True,
                        notion_page_id=response.notion_page_id,
                        processing_time=self._get_processing_time()
                    )
                else:
                    error_msg = getattr(response, 'error_message', 'Processing failed')
                    return ProcessingResult(
                        success=False,
                        error_message=error_msg,
                        processing_time=self._get_processing_time()
                    )
            else:
                return ProcessingResult(
                    success=False,
                    error_message="Unknown error occurred",
                    processing_time=self._get_processing_time()
                )
        except Exception as e:
            return ProcessingResult(
                success=False,
                error_message=f"Error handling assistant response: {str(e)}",
                processing_time=self._get_processing_time()
            )

    def get_context_size(self) -> int:
        """
        Get the current size of the conversation context.

        Returns:
            Number of items in the conversation context.
        """
        return len(self._conversation_context)

    async def _simulate_assistant_processing(self, prompt: AssistantPrompt, tools: list[Any]) -> ProcessingResult:
        """
        Simulate assistant processing for testing purposes.

        Args:
            prompt: The processing prompt.
            tools: Available MCP tools.

        Returns:
            Simulated processing result.
        """
        # Simulate processing time
        await asyncio.sleep(0.1)
        
        # Return a successful result for simulation
        return ProcessingResult(
            success=True,
            notion_page_id=f"notion_page_{hash(prompt.file_path) % 10000}",
            processing_time=self._get_processing_time()
        )
