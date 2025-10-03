"""Service for creating hierarchical page structures in Notion."""

import logging
from typing import Any, Optional

from notion_client import Client
from notion_client.errors import APIResponseError

from ..models.database import FolderPageResult
from .embedded_database_creator import EmbeddedDatabaseCreator
from .rate_limiter import RateLimiter


logger = logging.getLogger(__name__)


class HierarchicalPageCreator:
    """Creates folder and document pages in hierarchical structure.
    
    This service handles the creation of both folder pages (with embedded databases)
    and document pages as children of folder pages, maintaining the hierarchical
    structure that mirrors the source folder organization.
    """
    
    def __init__(
        self, 
        notion_client: Client, 
        database_creator: EmbeddedDatabaseCreator,
        rate_limiter: Optional[RateLimiter] = None
    ) -> None:
        """Initialize with Notion client and database creator.
        
        Args:
            notion_client: Authenticated Notion client instance
            database_creator: Service for creating embedded databases
            rate_limiter: Rate limiter instance for API calls (optional)
        """
        self.notion_client: Client = notion_client
        self.database_creator: EmbeddedDatabaseCreator = database_creator
        self.rate_limiter: RateLimiter = rate_limiter or RateLimiter()
    
    def create_folder_page(
        self, 
        folder_name: str, 
        parent_page_id: str
    ) -> FolderPageResult:
        """Create folder page with embedded database.
        
        Creates a new page representing a folder, then embeds a database
        within that page to contain the folder's contents (subfolders and documents).
        
        Args:
            folder_name: Name of the folder (will be used as page title)
            parent_page_id: ID of the parent page to create this folder under
            
        Returns:
            FolderPageResult containing page_id, database_id, and page_title
            
        Raises:
            APIResponseError: If page or database creation fails
        """
        logger.info(f"Creating folder page '{folder_name}' under parent {parent_page_id}")
        
        try:
            # Use rate limiter before making API call
            self.rate_limiter.acquire()
            
            # Create the folder page
            page_response = self.notion_client.pages.create(
                parent={
                    "type": "page_id",
                    "page_id": parent_page_id
                },
                properties={
                    "title": {
                        "title": [
                            {
                                "type": "text",
                                "text": {"content": folder_name}
                            }
                        ]
                    }
                }
            )
            
            page_id: str = page_response["id"]
            page_title = folder_name
            logger.info(f"Folder page created: {page_title} (ID: {page_id})")
            
            # Create embedded database within the folder page
            database_id = self.database_creator.create_inline_database(
                parent_page_id=page_id,
                database_title="Contents"
            )
            
            logger.info(f"Folder page setup complete: {page_title} with database {database_id}")
            
            return FolderPageResult(
                page_id=page_id,
                database_id=database_id,
                page_title=page_title
            )
            
        except APIResponseError as e:
            logger.error(f"Failed to create folder page '{folder_name}': {e}")
            
            # Handle rate limit errors specifically
            if e.code == "rate_limited":
                retry_after = int(e.headers.get("Retry-After", 60))
                logger.warning(f"Rate limited. Retrying after {retry_after} seconds")
                self.rate_limiter.handle_rate_limit_error(retry_after)
            
            raise
        except Exception as e:
            logger.error(f"Unexpected error creating folder page '{folder_name}': {e}")
            raise
    
    def create_document_page(
        self, 
        title: str, 
        blocks: list[dict[str, Any]], 
        parent_page_id: str
    ) -> str:
        """Create document page as child of folder page.
        
        Creates a new page containing the converted document content as a child
        of the specified parent folder page.
        
        Args:
            title: Title of the document page
            blocks: List of Notion block dictionaries containing document content
            parent_page_id: ID of the parent folder page
            
        Returns:
            The ID of the created document page
            
        Raises:
            APIResponseError: If page creation fails
        """
        logger.info(f"Creating document page '{title}' under parent {parent_page_id}")
        
        try:
            # Use rate limiter before making API call
            self.rate_limiter.acquire()
            
            # Create the document page
            page_response = self.notion_client.pages.create(
                parent={
                    "type": "page_id",
                    "page_id": parent_page_id
                },
                properties={
                    "title": {
                        "title": [
                            {
                                "type": "text",
                                "text": {"content": title}
                            }
                        ]
                    }
                }
            )
            
            page_id: str = page_response["id"]
            logger.info(f"Document page created: {title} (ID: {page_id})")
            
            # Add blocks as children if provided
            if blocks:
                self._add_blocks_to_page(page_id, blocks)
            
            return page_id
            
        except APIResponseError as e:
            logger.error(f"Failed to create document page '{title}': {e}")
            
            # Handle rate limit errors specifically
            if e.code == "rate_limited":
                retry_after = int(e.headers.get("Retry-After", 60))
                logger.warning(f"Rate limited. Retrying after {retry_after} seconds")
                self.rate_limiter.handle_rate_limit_error(retry_after)
            
            raise
        except Exception as e:
            logger.error(f"Unexpected error creating document page '{title}': {e}")
            raise
    
    def _add_blocks_to_page(self, page_id: str, blocks: list[dict[str, Any]]) -> None:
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
    
    def _add_block_chunk(self, page_id: str, blocks: list[dict[str, Any]]) -> None:
        """Add a chunk of blocks to a page (internal helper).
        
        Args:
            page_id: ID of the page to add blocks to
            blocks: List of Notion block dictionaries (max 100)
        """
        # Use rate limiter before making API call
        self.rate_limiter.acquire()
        
        try:
            logger.debug(f"Adding {len(blocks)} blocks to page {page_id}")
            _ = self.notion_client.blocks.children.append(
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