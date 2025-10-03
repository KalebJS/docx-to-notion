"""Notion page creator for uploading converted content."""

import logging
from typing import Optional, List, Dict
from notion_client import Client
from notion_client.errors import APIResponseError

from ..models.conversion import ImageData
from .rate_limiter import RateLimiter


logger = logging.getLogger(__name__)


class NotionPageCreator:
    """Creates Notion pages with content and manages uploads.
    
    Handles page creation in the Notion workspace, respecting rate limits
    and managing parent-child relationships in the page hierarchy.
    """
    
    def __init__(
        self, 
        notion_client: Client, 
        database_id: str,
        rate_limiter: Optional[RateLimiter] = None
    ):
        """Initialize the Notion page creator.
        
        Args:
            notion_client: Authenticated Notion API client
            database_id: ID of the target Notion database
            rate_limiter: Rate limiter instance for API calls (optional)
        """
        self.notion_client = notion_client
        self.database_id = database_id
        self.rate_limiter = rate_limiter or RateLimiter()
        
        logger.info(f"NotionPageCreator initialized with database_id: {database_id}")

    def create_page(
        self,
        title: str,
        blocks: List[Dict],
        parent_id: Optional[str] = None
    ) -> str:
        """Create a Notion page with the provided content.
        
        Creates a new page in Notion with the specified title and blocks.
        The page is created as a child of either the configured database
        or a parent page if specified.
        
        Args:
            title: Title of the page
            blocks: List of Notion block dictionaries to add as page content
            parent_id: Optional parent page ID (if None, uses database_id)
            
        Returns:
            The ID of the created Notion page
            
        Raises:
            APIResponseError: If the Notion API returns an error
        """
        # Use rate limiter before making API call
        self.rate_limiter.acquire()
        
        try:
            # Determine parent structure
            if parent_id:
                parent = {"type": "page_id", "page_id": parent_id}
            else:
                parent = {"type": "database_id", "database_id": self.database_id}
            
            # Create page properties with title
            properties = {
                "title": {
                    "title": [
                        {
                            "type": "text",
                            "text": {"content": title}
                        }
                    ]
                }
            }
            
            # Create the page
            logger.info(f"Creating Notion page: {title}")
            response = self.notion_client.pages.create(
                parent=parent,
                properties=properties
            )
            
            page_id = response["id"]
            logger.info(f"Page created successfully: {title} (ID: {page_id})")
            
            # Add blocks as children if provided
            if blocks:
                self._add_blocks_to_page(page_id, blocks)
            
            return page_id
            
        except APIResponseError as e:
            logger.error(f"Failed to create page '{title}': {e}")
            
            # Handle rate limit errors specifically
            if e.code == "rate_limited":
                retry_after = int(e.headers.get("Retry-After", 60))
                logger.warning(f"Rate limited. Retrying after {retry_after} seconds")
                self.rate_limiter.handle_rate_limit_error(retry_after)
            
            raise
        except Exception as e:
            logger.error(f"Unexpected error creating page '{title}': {e}")
            raise
    
    def _add_blocks_to_page(self, page_id: str, blocks: List[Dict]) -> None:
        """Add blocks to an existing page.
        
        Notion API limits blocks to 100 per request, so this method
        chunks large block lists into multiple requests.
        
        Args:
            page_id: ID of the page to add blocks to
            blocks: List of Notion block dictionaries
        """
        # Notion API limit: max 100 blocks per request
        BLOCK_CHUNK_SIZE = 100
        
        # Split blocks into chunks if needed
        if len(blocks) <= BLOCK_CHUNK_SIZE:
            self._add_block_chunk(page_id, blocks)
        else:
            logger.info(f"Splitting {len(blocks)} blocks into chunks of {BLOCK_CHUNK_SIZE}")
            for i in range(0, len(blocks), BLOCK_CHUNK_SIZE):
                chunk = blocks[i:i + BLOCK_CHUNK_SIZE]
                logger.debug(f"Adding chunk {i//BLOCK_CHUNK_SIZE + 1} ({len(chunk)} blocks)")
                self._add_block_chunk(page_id, chunk)
    
    def _add_block_chunk(self, page_id: str, blocks: List[Dict]) -> None:
        """Add a chunk of blocks to a page (internal helper).
        
        Args:
            page_id: ID of the page to add blocks to
            blocks: List of Notion block dictionaries (max 100)
        """
        # Use rate limiter before making API call
        self.rate_limiter.acquire()
        
        try:
            logger.debug(f"Adding {len(blocks)} blocks to page {page_id}")
            self.notion_client.blocks.children.append(
                block_id=page_id,
                children=blocks
            )
            logger.debug(f"Successfully added blocks to page {page_id}")
            
        except APIResponseError as e:
            logger.error(f"Failed to add blocks to page {page_id}: {e}")
            
            # Handle rate limit errors
            if e.code == "rate_limited":
                retry_after = int(e.headers.get("Retry-After", 60))
                logger.warning(f"Rate limited. Retrying after {retry_after} seconds")
                self.rate_limiter.handle_rate_limit_error(retry_after)
            
            raise

    def upload_image(
        self,
        image_data: ImageData,
        external_storage_url: Optional[str] = None
    ) -> str:
        """Upload an image for use in Notion pages.
        
        Handles image upload either to Notion directly or to external storage.
        When using external storage, the image URL is constructed from the
        provided base URL and image filename.
        
        Args:
            image_data: ImageData object containing image information
            external_storage_url: Optional base URL for external storage
            
        Returns:
            URL of the uploaded/hosted image for embedding in blocks
            
        Note:
            Notion API doesn't support direct image uploads via the API.
            Images must be hosted externally and referenced by URL.
            This method prepares the image URL based on the storage mode.
        """
        try:
            if external_storage_url:
                # External storage mode: construct URL from base URL and filename
                image_url = f"{external_storage_url.rstrip('/')}/{image_data.filename}"
                logger.info(f"Using external storage URL for image: {image_url}")
                return image_url
            else:
                # Notion mode: Images need to be hosted externally first
                # The Notion API doesn't support direct file uploads
                # This is a placeholder for future implementation where images
                # would be uploaded to a service like AWS S3, Cloudinary, etc.
                logger.warning(
                    f"Image '{image_data.filename}' requires external hosting. "
                    "Notion API does not support direct image uploads. "
                    "Please configure external_storage_url or host images separately."
                )
                # Return a placeholder that indicates the image needs hosting
                return f"[Image: {image_data.filename} - requires external hosting]"
                
        except Exception as e:
            logger.error(f"Error processing image '{image_data.filename}': {e}")
            raise
