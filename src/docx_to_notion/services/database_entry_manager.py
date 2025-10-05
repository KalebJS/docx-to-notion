"""Service for managing database entries in embedded databases."""

import logging
from typing import TYPE_CHECKING

from notion_client import Client
from notion_client.errors import APIResponseError

from ..models.database import FolderPageResult

if TYPE_CHECKING:
    from .embedded_database_creator import EmbeddedDatabaseCreator


logger = logging.getLogger(__name__)


class DatabaseEntryManager:
    """Creates pages directly as database rows with appropriate content.
    
    This service creates folder and document pages as database rows, where
    the page IS the database row. Folder pages contain inline databases,
    and document pages contain the converted content blocks.
    """
    
    def __init__(self, notion_client: Client) -> None:
        """Initialize with Notion client.
        
        Args:
            notion_client: Authenticated Notion client instance
        """
        self.notion_client: Client = notion_client
    
    def create_folder_page_in_database(
        self,
        database_id: str,
        folder_name: str,
        database_creator: "EmbeddedDatabaseCreator"
    ) -> FolderPageResult:
        """Create a folder page as a database row with inline database content.
        
        This is the key method that creates a page in the database (making it a row)
        and then adds an inline database as the page's content. The page IS the
        database row - clicking the row opens this page.
        
        Args:
            database_id: Parent database ID where this folder row will be created
            folder_name: Name of the folder (becomes the Name property/title)
            database_creator: Service to create the inline database within the page
            
        Returns:
            FolderPageResult with page_id, database_id, and page_title
            
        Raises:
            APIResponseError: If page or database creation fails
        """
        logger.info(f"Creating folder page '{folder_name}' as database row in {database_id}")
        
        try:
            # Step 1: Create page in database (this makes it a database row)
            page_response = self.notion_client.pages.create(
                parent={
                    "type": "database_id",
                    "database_id": database_id
                },
                properties={
                    "Name": {
                        "title": [{"type": "text", "text": {"content": folder_name}}]
                    },
                    "Type": {
                        "select": {"name": "Folder"}
                    }
                }
            )
            
            page_id = page_response["id"]
            logger.info(f"Successfully created folder page {page_id} for '{folder_name}'")
            
            # Step 2: Add inline database as content to this page
            child_database_id = database_creator.create_inline_database(
                parent_page_id=page_id,
                database_title="Contents"
            )
            
            logger.info(f"Successfully created inline database {child_database_id} in folder page {page_id}")
            
            return FolderPageResult(
                page_id=page_id,
                database_id=child_database_id,
                page_title=folder_name
            )
            
        except APIResponseError as e:
            logger.error(f"Failed to create folder page '{folder_name}' as database row in {database_id}: {e} - No page created")
            raise
    
    def create_document_page_in_database(
        self,
        database_id: str,
        document_name: str,
        blocks: list[dict[str, object]]
    ) -> str:
        """Create a document page as a database row with content blocks.
        
        Creates a page in the database (making it a row) and adds the
        converted document content as the page's blocks. The page IS the
        database row - clicking the row opens this page with its content.
        
        Handles documents with >100 blocks by creating the page first with
        the first 100 blocks, then appending remaining blocks in chunks.
        
        Args:
            database_id: Parent database ID where this document row will be created
            document_name: Name of the document (becomes the Name property/title)
            blocks: Notion blocks containing the converted document content
            
        Returns:
            Page ID of the created document page
            
        Raises:
            APIResponseError: If page creation fails
        """
        logger.info(f"Creating document page '{document_name}' as database row in {database_id}")
        
        try:
            # Notion API limit: 100 blocks per request
            MAX_BLOCKS_PER_REQUEST = 100
            
            # Step 1: Create page in database with first batch of blocks
            initial_blocks = blocks[:MAX_BLOCKS_PER_REQUEST]
            
            page_response = self.notion_client.pages.create(
                parent={
                    "type": "database_id",
                    "database_id": database_id
                },
                properties={
                    "Name": {
                        "title": [{"type": "text", "text": {"content": document_name}}]
                    },
                    "Type": {
                        "select": {"name": "Document"}
                    }
                },
                children=initial_blocks  # Add content directly during creation
            )
            
            page_id = page_response["id"]
            logger.info(f"Successfully created document page {page_id} for '{document_name}'")
            
            # Step 2: If there are more blocks, append them in chunks
            if len(blocks) > MAX_BLOCKS_PER_REQUEST:
                remaining_blocks = blocks[MAX_BLOCKS_PER_REQUEST:]
                logger.info(f"Appending {len(remaining_blocks)} additional blocks to document page {page_id}")
                
                # Append remaining blocks in chunks
                for i in range(0, len(remaining_blocks), MAX_BLOCKS_PER_REQUEST):
                    chunk = remaining_blocks[i:i + MAX_BLOCKS_PER_REQUEST]
                    _ = self.notion_client.blocks.children.append(
                        block_id=page_id,
                        children=chunk
                    )
                    logger.debug(f"Appended chunk of {len(chunk)} blocks to page {page_id}")
                
                logger.info(f"Successfully appended all remaining blocks to document page {page_id}")
            
            return page_id
            
        except APIResponseError as e:
            logger.error(f"Failed to create document page '{document_name}' as database row in {database_id}: {e} - No page created")
            raise