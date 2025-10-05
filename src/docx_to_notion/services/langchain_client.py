"""LangChain client for AI-powered markdown optimization via OpenRouter."""

import base64
import logging
from pathlib import Path

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

try:
    from pdf2image import convert_from_path
    PDF2IMAGE_AVAILABLE = True
except ImportError:
    PDF2IMAGE_AVAILABLE = False

logger = logging.getLogger(__name__)


class LangChainClient:
    """Client for interacting with LangChain and OpenRouter API.
    
    This client uses Google's Gemini 2.5 Flash Preview model via OpenRouter
    to optimize markdown content using multimodal analysis (text + PDF visual).
    """

    SYSTEM_PROMPT = """You are a document formatting expert specializing in Notion. You will receive:
1. Markdown text converted from a DOCX file
2. A PDF image showing the original document's visual appearance

Your task is to optimize the markdown for Notion rendering while preserving ALL formatting. Notion fully supports standard markdown syntax.

CRITICAL FORMATTING RULES:
- **Bold text**: Use **double asterisks** for any bold text you see in the PDF
- *Italic text*: Use *single asterisks* for any italic text you see in the PDF
- `Code/monospace`: Use `backticks` for code or monospace text
- Blockquotes: Use > at the start of lines for quoted text (NOT just the > character as text)
- Headings: Use # ## ### for heading levels (match the visual hierarchy in the PDF)
- Lists: Use - or * for bullets, 1. 2. 3. for numbered lists (preserve nesting with indentation)
- Horizontal rules: Use --- on its own line for dividers
- Links: Use [text](url) format
- Tables: Use proper markdown table syntax with | and alignment

IMPORTANT: Look at the PDF images carefully to identify:
- Which text is bold, italic, or both
- Which paragraphs are quotes or callouts
- The heading hierarchy and structure
- List formatting and nesting

The markdown you return MUST use proper markdown syntax so Notion can render it correctly. Do NOT just output plain text - use the markdown formatting characters.

Return ONLY the optimized markdown with proper formatting syntax, no explanations or commentary."""

    def __init__(
        self,
        api_key: str,
        model: str = "google/gemini-2.5-flash-preview-09-2025",
        timeout: int = 30
    ):
        """Initialize LangChain client with OpenRouter.
        
        Args:
            api_key: OpenRouter API key
            model: Model identifier (default: Gemini 2.5 Flash Preview)
            timeout: Request timeout in seconds
            
        Raises:
            ValueError: If API key is missing or invalid
        """
        if not api_key or not api_key.strip():
            raise ValueError("OpenRouter API key is required for AI optimization")
        
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        
        logger.debug(f"Initializing LangChain client with model: {model}, timeout: {timeout}s")
        
        # Initialize ChatOpenAI with OpenRouter configuration
        self.client = ChatOpenAI(
            model=model,
            openai_api_key=api_key,
            openai_api_base="https://openrouter.ai/api/v1",
            timeout=timeout,
            max_retries=2
        )
        
        logger.info("LangChain client initialized successfully")

    def _convert_pdf_to_images(self, pdf_path: str) -> list[str]:
        """Convert PDF pages to base64-encoded PNG images.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            List of base64-encoded PNG images (one per page, max 5 pages)
            
        Raises:
            ImportError: If pdf2image is not installed
            Exception: For conversion errors
        """
        if not PDF2IMAGE_AVAILABLE:
            raise ImportError("pdf2image library required. Install with: pip install pdf2image")
        
        logger.debug(f"Converting PDF to images: {pdf_path}")
        
        try:
            # Convert first 5 pages to images (limit for API efficiency)
            images = convert_from_path(pdf_path, first_page=1, last_page=5, dpi=150)
            logger.debug(f"Converted {len(images)} PDF page(s) to images")
            
            # Convert images to base64 PNG
            base64_images = []
            for i, image in enumerate(images):
                import io
                buffer = io.BytesIO()
                image.save(buffer, format="PNG")
                img_bytes = buffer.getvalue()
                img_base64 = base64.b64encode(img_bytes).decode("utf-8")
                base64_images.append(img_base64)
                logger.debug(f"Page {i+1}: {len(img_base64)} base64 characters")
            
            return base64_images
            
        except Exception as e:
            logger.error(f"Failed to convert PDF to images: {e}")
            raise

    def optimize_markdown(
        self,
        markdown_content: str,
        pdf_path: str
    ) -> str:
        """Optimize markdown using multimodal AI analysis.
        
        Args:
            markdown_content: Raw markdown from DOCX conversion
            pdf_path: Path to PDF rendering of original DOCX
            
        Returns:
            Optimized markdown formatted for Notion
            
        Raises:
            TimeoutError: If request exceeds timeout
            FileNotFoundError: If PDF file doesn't exist
            Exception: For other API errors
        """
        logger.debug(f"Starting markdown optimization for PDF: {pdf_path}")
        
        # Validate PDF exists
        pdf_file = Path(pdf_path)
        if not pdf_file.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        
        # Convert PDF pages to images
        try:
            page_images = self._convert_pdf_to_images(pdf_path)
        except Exception as e:
            logger.error(f"Failed to convert PDF to images: {e}")
            raise
        
        # Construct multimodal message with text and images
        content = [
            {
                "type": "text",
                "text": f"{self.SYSTEM_PROMPT}\n\nOriginal Markdown:\n{markdown_content}"
            }
        ]
        
        # Add each page image
        for i, img_base64 in enumerate(page_images):
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{img_base64}"
                }
            })
            logger.debug(f"Added page {i+1} image to request")
        
        message = HumanMessage(content=content)
        
        logger.debug(f"Sending multimodal request to OpenRouter API ({len(page_images)} images)")
        
        # Make API call with timeout handling
        try:
            response = self.client.invoke([message])
            optimized_markdown = response.content.strip()
            
            logger.info(f"Successfully optimized markdown ({len(optimized_markdown)} characters)")
            logger.debug(f"Optimized markdown preview: {optimized_markdown[:200]}...")
            
            return optimized_markdown
            
        except TimeoutError as e:
            logger.error(f"API request timed out after {self.timeout}s")
            raise
        except Exception as e:
            logger.error(f"API request failed: {type(e).__name__}: {e}")
            raise
