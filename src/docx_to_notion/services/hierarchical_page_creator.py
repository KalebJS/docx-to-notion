"""Service for creating hierarchical page structures in Notion."""

import logging
from typing import Any, Optional

from notion_client import Client
from notion_client.errors import APIResponseError

from ..models.database import FolderPageResult
from .database_entry_manager import DatabaseEntryManager
from .embedded_database_creator import EmbeddedDatabaseCreator
from .rate_limiter import RateLimiter


logger = logging.getLogger(__name__)


class HierarchicalPageCreator:
    """Creates folder and document pages in hierarchical structure.
    
    This service handles the creation of both folder pages (with embedded databases)
    and document pages as database rows, maintaining the hierarchical structure that
    mirrors the source folder organization. Pages are created atomically - either
    the page is created successfully or it's not created at all. There are no
    partial states to clean up.
    """
    
    def __init__(
        self, 
        notion_client: Client, 
        database_creator: EmbeddedDatabaseCreator,
        entry_manager: DatabaseEntryManager,
        rate_limiter: Optional[RateLimiter] = None
    ) -> None:
        """Initialize with Notion client and database creator.
        
        Args:
            notion_client: Authenticated Notion client instance
            database_creator: Service for creating embedded databases
            entry_manager: Service for managing database entries
            rate_limiter: Rate limiter instance for API calls (optional)
        """
        self.notion_client: Client = notion_client
        self.database_creator: EmbeddedDatabaseCreator = database_creator
        self.entry_manager: DatabaseEntryManager = entry_manager
        self.rate_limiter: RateLimiter = rate_limiter or RateLimiter()
    
    def create_folder_in_database(
        self,
        database_id: str,
        folder_name: str
    ) -> FolderPageResult:
        """Create folder as database row with inline database content.
        
        Delegates to DatabaseEntryManager to create the folder page
        in the specified database. Applies rate limiting before the call.
        
        Args:
            database_id: ID of the parent database where this folder row will be created
            folder_name: Name of the folder (becomes the Name property/title)
            
        Returns:
            FolderPageResult with page_id, database_id, and page_title
            
        Raises:
            APIResponseError: If page or database creation fails
        """
        logger.info(f"Creating folder '{folder_name}' in database {database_id}")
        
        try:
            # Apply rate limiting before the call
            self.rate_limiter.acquire()
            
            # Delegate to DatabaseEntryManager
            result = self.entry_manager.create_folder_page_in_database(
                database_id=database_id,
                folder_name=folder_name,
                database_creator=self.database_creator
            )
            
            logger.info(f"Folder created: {result.page_title} (Page ID: {result.page_id}, DB ID: {result.database_id})")
            return result
            
        except APIResponseError as e:
            logger.error(f"Failed to create folder '{folder_name}' as database row: {e} - No page created")
            
            # Handle rate limit errors specifically
            if e.code == "rate_limited":
                retry_after = int(e.headers.get("Retry-After", 60))
                logger.warning(f"Rate limited. Retrying after {retry_after} seconds")
                self.rate_limiter.handle_rate_limit_error(retry_after)
            
            raise
        except Exception as e:
            logger.error(f"Unexpected error creating folder '{folder_name}' as database row: {e} - No page created")
            raise
    
    def create_document_in_database(
        self,
        database_id: str,
        document_name: str,
        blocks: list[dict[str, Any]]
    ) -> str:
        """Create document as database row with content blocks.
        
        Delegates to DatabaseEntryManager to create the document page
        in the specified database. Applies rate limiting before the call.
        
        Args:
            database_id: ID of the parent database where this document row will be created
            document_name: Name of the document (becomes the Name property/title)
            blocks: List of Notion block dictionaries containing document content
            
        Returns:
            Page ID of the created document page
            
        Raises:
            APIResponseError: If page creation fails
        """
        logger.info(f"Creating document '{document_name}' in database {database_id}")
        
        try:
            # Apply rate limiting before the call
            self.rate_limiter.acquire()
            
            # Delegate to DatabaseEntryManager
            page_id = self.entry_manager.create_document_page_in_database(
                database_id=database_id,
                document_name=document_name,
                blocks=blocks
            )
            
            logger.info(f"Document created: {document_name} (Page ID: {page_id})")
            return page_id
            
        except APIResponseError as e:
            logger.error(f"Failed to create document '{document_name}' as database row: {e} - No page created")
            
            # Handle rate limit errors specifically
            if e.code == "rate_limited":
                retry_after = int(e.headers.get("Retry-After", 60))
                logger.warning(f"Rate limited. Retrying after {retry_after} seconds")
                self.rate_limiter.handle_rate_limit_error(retry_after)
            
            raise
        except Exception as e:
            logger.error(f"Unexpected error creating document '{document_name}' as database row: {e} - No page created")
            raise