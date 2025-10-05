"""AI-powered markdown optimization service."""

import logging
from typing import Callable

from .docx_to_pdf_converter import DocxToPdfConverter
from .langchain_client import LangChainClient

logger = logging.getLogger(__name__)


class AiMarkdownOptimizer:
    """Orchestrates AI-powered markdown optimization with error handling and fallback.
    
    This service coordinates PDF conversion and AI optimization to improve markdown
    formatting for Notion rendering. It implements graceful fallback to original
    markdown on any failure, ensuring the migration pipeline never fails due to
    AI optimization issues.
    """

    def __init__(
        self,
        langchain_client: LangChainClient,
        pdf_converter: DocxToPdfConverter,
        enabled: bool = True
    ):
        """Initialize AI markdown optimizer.
        
        Args:
            langchain_client: LangChain client for API calls
            pdf_converter: DOCX to PDF converter
            enabled: Whether optimization is enabled
        """
        self.langchain_client: LangChainClient = langchain_client
        self.pdf_converter: DocxToPdfConverter = pdf_converter
        self.enabled: bool = enabled
        
        logger.debug(f"AiMarkdownOptimizer initialized (enabled: {enabled})")

    def optimize(
        self,
        markdown_content: str,
        docx_path: str,
        progress_callback: Callable[[str], None] | None = None
    ) -> str:
        """Optimize markdown using AI analysis.
        
        This method coordinates the full optimization flow:
        1. Convert DOCX to PDF for visual analysis
        2. Call LangChain client with markdown and PDF
        3. Validate and return optimized markdown
        4. Fall back to original markdown on any failure
        5. Clean up temporary PDF in all code paths
        
        Args:
            markdown_content: Raw markdown from DOCX conversion
            docx_path: Path to original DOCX file
            progress_callback: Optional callback for progress updates
            
        Returns:
            Optimized markdown (or original if optimization fails/disabled)
        """
        # Return original markdown immediately if optimization is disabled
        if not self.enabled:
            logger.info("AI optimization is disabled, using original markdown")
            if progress_callback:
                progress_callback("AI optimization disabled")
            return markdown_content
        
        logger.info(f"Starting AI optimization for: {docx_path}")
        if progress_callback:
            progress_callback(f"Optimizing with AI: {docx_path}")
        
        pdf_path = None
        
        try:
            # Step 1: Convert DOCX to PDF
            logger.debug("Converting DOCX to PDF for visual analysis")
            if progress_callback:
                progress_callback("Converting to PDF for visual analysis...")
            
            pdf_path = self.pdf_converter.convert(docx_path)
            
            if pdf_path is None:
                logger.warning("PDF conversion failed, falling back to original markdown")
                if progress_callback:
                    progress_callback("PDF conversion failed, using original markdown")
                return markdown_content
            
            logger.debug(f"PDF conversion successful: {pdf_path}")
            
            # Step 2: Call AI optimization
            logger.debug("Calling LangChain API for markdown optimization")
            if progress_callback:
                progress_callback("Analyzing document with AI...")
            
            optimized_markdown = self.langchain_client.optimize_markdown(
                markdown_content=markdown_content,
                pdf_path=pdf_path
            )
            
            # Step 3: Validate AI response
            if not optimized_markdown or not optimized_markdown.strip():
                logger.warning("AI returned empty markdown, falling back to original")
                if progress_callback:
                    progress_callback("AI returned empty response, using original markdown")
                return markdown_content
            
            # Step 4: Success
            logger.info(f"AI optimization successful ({len(optimized_markdown)} characters)")
            if progress_callback:
                progress_callback("AI optimization complete")
            
            return optimized_markdown
            
        except TimeoutError as e:
            logger.warning(f"AI optimization timed out: {e}")
            if progress_callback:
                progress_callback("AI optimization timed out, using original markdown")
            return markdown_content
            
        except FileNotFoundError as e:
            logger.warning(f"File not found during optimization: {e}")
            if progress_callback:
                progress_callback("File not found, using original markdown")
            return markdown_content
            
        except Exception as e:
            logger.error(f"AI optimization failed: {type(e).__name__}: {e}")
            if progress_callback:
                progress_callback(f"AI optimization failed, using original markdown")
            return markdown_content
            
        finally:
            # Step 5: Always cleanup PDF in all code paths
            if pdf_path:
                logger.debug("Cleaning up temporary PDF file")
                self.pdf_converter.cleanup(pdf_path)
