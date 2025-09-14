"""
Assistant Orchestrator for coordinating document processing with AI assistant.

This module provides the AssistantOrchestrator class that manages interactions
with AI assistants, coordinates MCP tool usage, and handles document processing
workflows while managing context and memory constraints.
"""

import logging
import asyncio
from typing import Optional, List, Any
from datetime import datetime
import time

from ..models.data_models import FileInfo, ProcessingResult, AssistantPrompt
from .mcp_client import MCPClientManager, MCPConnectionError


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
    
    def __init__(self, mcp_client_manager: MCPClientManager):
        """
        Initialize the Assistant Orchestrator.
        
        Args:
            mcp_client_manager: Initialized MCP client manager for tool access.
        """
        self.mcp_client_manager = mcp_client_manager
        self._conversation_context: List[Any] = []
        self._processing_start_time: Optional[float] = None
        
    def create_processing_prompt(self, file_path: str, parent_notion_id: str) -> AssistantPrompt:
        """
        Create a structured prompt for the AI assistant to process a document.
        
        This method generates a comprehensive prompt that instructs the assistant
        on how to extract content from a DOCX file and create a corresponding
        Notion page while preserving document structure and hierarchy.
        
        Args:
            file_path: Path to the DOCX file to be processed.
            parent_notion_id: ID of the parent Notion page where the new page should be created.
            
        Returns:
            AssistantPrompt object containing structured instructions and context.
        """
        instruction = f"""
You are tasked with converting a Microsoft Word document to a Notion page while preserving its structure and content.

**Document to Process:**
- File Path: {file_path}
- Target Parent Page ID: {parent_notion_id}

**Your Task:**
1. Use the Word MCP tools to extract the complete content from the DOCX file at '{file_path}'
2. Analyze the document structure including:
   - Headings and their hierarchy levels
   - Paragraphs and text formatting
   - Lists (bulleted and numbered)
   - Tables if present
   - Any embedded images or media
3. Use the Notion MCP tools to create a new page under the parent page ID '{parent_notion_id}'
4. Map the document elements to appropriate Notion blocks:
   - Document title → Page title
   - Headings → Heading blocks (H1, H2, H3)
   - Paragraphs → Paragraph blocks
   - Lists → Bulleted list or numbered list blocks
   - Tables → Table blocks
   - Images → Image blocks (if supported)

**Important Guidelines:**
- Preserve the original document hierarchy and structure
- Maintain text formatting where possible (bold, italic, etc.)
- Use appropriate Notion block types for each content element
- Ensure the page title reflects the document name or first heading
- Handle any errors gracefully and report specific issues

**Expected Output:**
- Return the Notion page ID of the successfully created page
- If processing fails, provide a clear error message explaining what went wrong
- Ensure all content from the original document is transferred accurately

Please proceed with processing the document using the available MCP tools.
"""
        
        # Get available tool names for reference
        available_tools = [
            "word_extract_content",
            "word_get_document_info", 
            "notion_create_page",
            "notion_create_block",
            "notion_update_page"
        ]
        
        prompt = AssistantPrompt(
            instruction=instruction.strip(),
            file_path=file_path,
            parent_notion_id=parent_notion_id,
            available_tools=available_tools
        )
        
        logger.info(f"Created processing prompt for file: {file_path}")
        return prompt
    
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
                    processing_time=self._get_processing_time()
                )
            
            if not parent_notion_id or not parent_notion_id.strip():
                return ProcessingResult(
                    success=False,
                    error_message="Invalid parent_notion_id provided",
                    processing_time=self._get_processing_time()
                )
            
            # Create the processing prompt
            prompt = self.create_processing_prompt(file_info.file_path, parent_notion_id)
            
            # Get MCP tools for the assistant with retry logic
            tools = await self._get_tools_with_retry()
            if not tools:
                return ProcessingResult(
                    success=False,
                    error_message="No MCP tools available for processing",
                    processing_time=self._get_processing_time()
                )
            
            logger.info(f"Starting assistant processing for file: {file_info.file_path}")
            
            # Process the document with error handling and validation
            result = await self._process_with_error_handling(prompt, tools, file_info)
            
            # Validate the result before returning
            if not self.validate_processing_result(result):
                logger.error(f"Invalid processing result for {file_info.file_path}")
                return ProcessingResult(
                    success=False,
                    error_message="Processing result validation failed",
                    processing_time=self._get_processing_time()
                )
            
            return result
            
        except Exception as e:
            error_msg = f"Assistant orchestration failed for {file_info.file_path}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return ProcessingResult(
                success=False,
                error_message=error_msg,
                processing_time=self._get_processing_time()
            )
    
    async def _get_tools_with_retry(self, max_retries: int = 3) -> List[Any]:
        """
        Get MCP tools with retry logic for handling transient failures.
        
        Args:
            max_retries: Maximum number of retry attempts.
            
        Returns:
            List of MCP tools, or empty list if all retries fail.
        """
        for attempt in range(max_retries):
            try:
                tools = await self.mcp_client_manager.get_tools_for_assistant()
                logger.info(f"Successfully retrieved {len(tools)} MCP tools (attempt {attempt + 1})")
                return tools
            except MCPConnectionError as e:
                logger.warning(f"MCP tools retrieval failed (attempt {attempt + 1}/{max_retries}): {str(e)}")
                if attempt == max_retries - 1:
                    logger.error(f"Failed to get MCP tools after {max_retries} attempts")
                    return []
                # Wait before retry with exponential backoff
                await self._async_sleep(2 ** attempt)
            except Exception as e:
                logger.error(f"Unexpected error getting MCP tools: {str(e)}")
                return []
        
        return []
    
    async def _process_with_error_handling(self, prompt: AssistantPrompt, tools: List[Any], file_info: FileInfo) -> ProcessingResult:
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
            result = await self._simulate_assistant_processing(prompt, tools)
            
            # Add additional validation for successful results
            if result.success and result.notion_page_id:
                # Verify the Notion page was actually created (in real implementation)
                logger.info(f"Document processing completed successfully for {file_info.file_path}")
                return result
            elif result.success and not result.notion_page_id:
                # Handle case where processing claims success but no page ID is provided
                logger.error(f"Processing claimed success but no Notion page ID returned for {file_info.file_path}")
                return ProcessingResult(
                    success=False,
                    error_message="Processing completed but no Notion page was created",
                    processing_time=result.processing_time
                )
            else:
                # Handle explicit failure
                logger.error(f"Document processing failed for {file_info.file_path}: {result.error_message}")
                return result
                
        except asyncio.TimeoutError:
            error_msg = f"Processing timeout for {file_info.file_path}"
            logger.error(error_msg)
            return ProcessingResult(
                success=False,
                error_message=error_msg,
                processing_time=self._get_processing_time()
            )
        except MemoryError:
            error_msg = f"Memory error during processing of {file_info.file_path}"
            logger.error(error_msg)
            return ProcessingResult(
                success=False,
                error_message=error_msg,
                processing_time=self._get_processing_time()
            )
        except Exception as e:
            error_msg = f"Unexpected error during processing of {file_info.file_path}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return ProcessingResult(
                success=False,
                error_message=error_msg,
                processing_time=self._get_processing_time()
            )
    
    async def _simulate_assistant_processing(self, prompt: AssistantPrompt, tools: List[Any]) -> ProcessingResult:
        """
        Simulate assistant processing for testing purposes.
        
        This method provides a mock implementation of assistant processing
        that can be used for testing and development until real assistant
        integration is implemented.
        
        Args:
            prompt: The processing prompt for the assistant.
            tools: Available MCP tools for processing.
            
        Returns:
            Mock ProcessingResult for testing.
        """
        # Ensure we have a start time for processing time calculation
        if self._processing_start_time is None:
            self._processing_start_time = time.time()
        
        # Simulate processing time
        await self._async_sleep(1.0)
        
        # Mock successful processing
        mock_page_id = f"notion_page_{hash(prompt.file_path) % 10000}"
        
        logger.info(f"Mock assistant processing completed for {prompt.file_path}")
        
        return ProcessingResult(
            success=True,
            notion_page_id=mock_page_id,
            processing_time=self._get_processing_time()
        )
    
    async def _async_sleep(self, seconds: float) -> None:
        """Async sleep helper for simulation."""
        import asyncio
        await asyncio.sleep(seconds)
    
    def handle_assistant_response(self, response: Any) -> ProcessingResult:
        """
        Handle and parse the response from the AI assistant.
        
        This method processes the assistant's response to determine if the
        document processing was successful and extracts relevant information
        such as the created Notion page ID or error details.
        
        Args:
            response: The response object from the AI assistant.
            
        Returns:
            ProcessingResult containing parsed results from the assistant response.
        """
        try:
            # Add response to conversation context
            self._conversation_context.append({
                'timestamp': datetime.now(),
                'type': 'assistant_response',
                'content': response
            })
            
            # Parse the response to extract processing results
            # This would be implemented based on the actual assistant response format
            if hasattr(response, 'success') and response.success:
                notion_page_id = getattr(response, 'notion_page_id', None)
                return ProcessingResult(
                    success=True,
                    notion_page_id=notion_page_id,
                    processing_time=self._get_processing_time()
                )
            else:
                error_message = getattr(response, 'error_message', 'Unknown error occurred')
                return ProcessingResult(
                    success=False,
                    error_message=error_message,
                    processing_time=self._get_processing_time()
                )
                
        except Exception as e:
            error_msg = f"Failed to handle assistant response: {str(e)}"
            logger.error(error_msg)
            return ProcessingResult(
                success=False,
                error_message=error_msg,
                processing_time=self._get_processing_time()
            )
    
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
    
    def get_context_size(self) -> int:
        """
        Get the current size of the conversation context.
        
        Returns:
            Number of items in the conversation context.
        """
        return len(self._conversation_context)
    
    def validate_processing_result(self, result: ProcessingResult) -> bool:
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
        
        if result.processing_time < 0:
            logger.error("Invalid processing time: cannot be negative")
            return False
        
        return True