"""Root page manager for hierarchical Notion structure setup."""

import logging
from typing import Optional, Dict, List, Any
from notion_client import Client
from notion_client.errors import APIResponseError

from .rate_limiter import RateLimiter


logger = logging.getLogger(__name__)


class RootPageManager:
    """Manages root page configuration and content clearing for hierarchical migration.
    
    Handles validation of the root page, clearing existing content while preserving
    the title, and creating the root embedded database for the folder hierarchy.
    """
    
    def __init__(
        self, 
        notion_client: Client, 
        root_page_id: str,
        rate_limiter: Optional[RateLimiter] = None
    ):
        """Initialize the root page manager.
        
        Args:
            notion_client: Authenticated Notion API client
            root_page_id: ID of the existing page to use as root
            rate_limiter: Rate limiter instance for API calls (optional)
        """
        self.notion_client: Client = notion_client
        self.root_page_id: str = root_page_id
        self.rate_limiter: RateLimiter = rate_limiter or RateLimiter()
        
        logger.info(f"RootPageManager initialized with root_page_id: {root_page_id}")

    def validate_root_page(self) -> bool:
        """Validate that root page exists and is accessible.
        
        Checks if the specified root page exists and the integration has
        the necessary permissions to read and modify it.
        
        Returns:
            True if root page is valid and accessible
            
        Raises:
            APIResponseError: If the page doesn't exist or is not accessible
            ValueError: If the page ID format is invalid
        """
        try:
            # Use rate limiter before making API call
            self.rate_limiter.acquire()
            
            logger.info(f"Validating root page: {self.root_page_id}")
            
            # Attempt to retrieve the page to verify existence and access
            response = self.notion_client.pages.retrieve(page_id=self.root_page_id)
            
            # Check if the page is archived (not usable)
            if response.get("archived", False):
                raise ValueError(f"Root page {self.root_page_id} is archived and cannot be used")
            
            # Verify we can read the page properties
            page_title = self._extract_page_title(response)
            logger.info(f"Root page validation successful. Title: '{page_title}'")
            
            return True
            
        except APIResponseError as e:
            if e.code == "object_not_found":
                logger.error(f"Root page not found: {self.root_page_id}")
                raise ValueError(f"Root page {self.root_page_id} does not exist or is not accessible")
            elif e.code == "unauthorized":
                logger.error(f"Insufficient permissions to access root page: {self.root_page_id}")
                raise ValueError(f"Integration does not have permission to access page {self.root_page_id}")
            else:
                logger.error(f"API error validating root page: {e}")
                raise
        except Exception as e:
            logger.error(f"Unexpected error validating root page: {e}")
            raise

    def get_page_title(self) -> str:
        """Get the current title of the root page.
        
        Retrieves the current title of the root page, which may be preserved
        during the content clearing process.
        
        Returns:
            The current title of the root page
            
        Raises:
            APIResponseError: If unable to retrieve the page
        """
        try:
            # Use rate limiter before making API call
            self.rate_limiter.acquire()
            
            logger.debug(f"Retrieving title for root page: {self.root_page_id}")
            
            response = self.notion_client.pages.retrieve(page_id=self.root_page_id)
            title = self._extract_page_title(response)
            
            logger.debug(f"Root page title: '{title}'")
            return title
            
        except APIResponseError as e:
            logger.error(f"Failed to retrieve root page title: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error retrieving root page title: {e}")
            raise

    def clear_page_content(self) -> None:
        """Clear all blocks from root page while preserving title.
        
        Removes all existing content blocks from the root page to prepare
        it for the new hierarchical structure. The page title is preserved.
        This operation is performed safely with error handling for individual
        block deletions to ensure partial success if some blocks fail.
        
        Raises:
            APIResponseError: If unable to retrieve page blocks
            ValueError: If the page is not accessible or archived
        """
        try:
            logger.info(f"Clearing content from root page: {self.root_page_id}")
            
            # First validate that we can access the page
            if not self.validate_root_page():
                raise ValueError(f"Cannot clear content: root page {self.root_page_id} is not accessible")
            
            # Get all blocks from the page
            blocks = self._get_all_page_blocks()
            
            if not blocks:
                logger.info("Root page has no content blocks to clear")
                return
            
            # Delete all blocks with error tracking
            logger.info(f"Deleting {len(blocks)} blocks from root page")
            deleted_count = 0
            failed_count = 0
            
            for block in blocks:
                try:
                    self._delete_block(block["id"])
                    deleted_count += 1
                except Exception as e:
                    logger.warning(f"Failed to delete block {block.get('id', 'unknown')}: {e}")
                    failed_count += 1
                    # Continue with other blocks
            
            if failed_count > 0:
                logger.warning(f"Content clearing completed with {failed_count} failures. "
                             f"Successfully deleted {deleted_count} blocks.")
            else:
                logger.info(f"Root page content cleared successfully. Deleted {deleted_count} blocks.")
            
        except APIResponseError as e:
            logger.error(f"API error while clearing root page content: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error clearing root page content: {e}")
            raise

    def create_root_database(self, database_title: str = "Contents") -> str:
        """Create the root embedded database and return database ID.
        
        Creates an inline database within the root page with the standard
        schema for tracking folders and documents in the hierarchy. The database
        includes properties for Name, Type, Last Modified, and Status as specified
        in the requirements.
        
        Args:
            database_title: Title for the root database (default: "Contents")
            
        Returns:
            The ID of the created database
            
        Raises:
            APIResponseError: If unable to create the database
            ValueError: If the root page is not accessible
        """
        try:
            logger.info(f"Creating root database '{database_title}' in page: {self.root_page_id}")
            
            # Validate root page access before creating database
            if not self.validate_root_page():
                raise ValueError(f"Cannot create database: root page {self.root_page_id} is not accessible")
            
            # Use rate limiter before making API call
            self.rate_limiter.acquire()
            
            # Define the standard database schema with required properties
            properties = self._get_standard_database_schema()
            
            logger.debug(f"Creating inline database with schema: {list(properties.keys())}")
            
            # Create the inline database
            response = self.notion_client.databases.create(
                parent={
                    "type": "page_id",
                    "page_id": self.root_page_id
                },
                title=[
                    {
                        "type": "text",
                        "text": {"content": database_title}
                    }
                ],
                properties=properties,
                is_inline=True  # This makes it an embedded database
            )
            
            database_id = response["id"]
            logger.info(f"Root database created successfully: '{database_title}' (ID: {database_id})")
            
            # Log the schema that was created
            logger.debug("Database created with properties: Name (title), Type (select), "
                        "Last Modified (date), Status (select)")
            
            return database_id
            
        except APIResponseError as e:
            if e.code == "validation_error":
                logger.error(f"Database schema validation failed: {e}")
                raise ValueError(f"Invalid database schema: {e}")
            elif e.code == "unauthorized":
                logger.error(f"Insufficient permissions to create database in page {self.root_page_id}")
                raise ValueError(f"No permission to create database in page {self.root_page_id}")
            else:
                logger.error(f"API error creating root database: {e}")
                raise
        except Exception as e:
            logger.error(f"Unexpected error creating root database: {e}")
            raise

    def _extract_page_title(self, page_response: Dict[str, Any]) -> str:
        """Extract the title from a page response.
        
        Args:
            page_response: Response from Notion API page retrieval
            
        Returns:
            The page title as a string
        """
        try:
            # Page titles are stored in the properties under different keys
            # depending on whether it's a database page or regular page
            properties = page_response.get("properties", {})
            
            # Look for title property (common in database pages)
            for prop_name, prop_data in properties.items():
                if prop_data.get("type") == "title":
                    title_array = prop_data.get("title", [])
                    if title_array:
                        return "".join(item.get("plain_text", "") for item in title_array)
            
            # Fallback: check if there's a direct title in the response
            if "title" in page_response:
                title_array = page_response["title"]
                if title_array:
                    return "".join(item.get("plain_text", "") for item in title_array)
            
            # If no title found, return a default
            return "Untitled"
            
        except Exception as e:
            logger.warning(f"Error extracting page title: {e}")
            return "Untitled"

    def _get_all_page_blocks(self) -> List[Dict[str, Any]]:
        """Get all blocks from the root page.
        
        Returns:
            List of all blocks in the page
        """
        blocks = []
        start_cursor = None
        
        while True:
            # Use rate limiter before making API call
            self.rate_limiter.acquire()
            
            # Get blocks with pagination
            response = self.notion_client.blocks.children.list(
                block_id=self.root_page_id,
                start_cursor=start_cursor,
                page_size=100
            )
            
            blocks.extend(response.get("results", []))
            
            # Check if there are more pages
            if not response.get("has_more", False):
                break
            
            start_cursor = response.get("next_cursor")
        
        return blocks

    def _delete_block(self, block_id: str) -> None:
        """Delete a single block safely.
        
        Attempts to delete a block with proper error handling and rate limiting.
        Failures are logged but do not stop the overall clearing process.
        
        Args:
            block_id: ID of the block to delete
            
        Raises:
            APIResponseError: If the deletion fails due to API issues
            Exception: If an unexpected error occurs
        """
        try:
            if not block_id:
                logger.warning("Attempted to delete block with empty ID, skipping")
                return
            
            # Use rate limiter before making API call
            self.rate_limiter.acquire()
            
            logger.debug(f"Deleting block: {block_id}")
            self.notion_client.blocks.delete(block_id=block_id)
            logger.debug(f"Successfully deleted block: {block_id}")
            
        except APIResponseError as e:
            if e.code == "object_not_found":
                logger.debug(f"Block {block_id} already deleted or not found")
            elif e.code == "rate_limited":
                retry_after = int(e.headers.get("Retry-After", 60))
                logger.warning(f"Rate limited while deleting block. Retrying after {retry_after} seconds")
                self.rate_limiter.handle_rate_limit_error(retry_after)
                raise  # Re-raise to allow retry at higher level
            else:
                logger.warning(f"API error deleting block {block_id}: {e}")
                raise
        except Exception as e:
            logger.warning(f"Unexpected error deleting block {block_id}: {e}")
            raise

    def _get_standard_database_schema(self) -> Dict[str, Any]:
        """Get the standard database schema for folder databases.
        
        Creates the standard schema as specified in requirements 6.2, 6.3, and 6.4:
        - Name (title): For linking to pages
        - Type (select): "Folder" or "Document" 
        - Last Modified (date): From file system timestamps
        - Status (select): "Processed", "Failed", or "Skipped"
        
        Returns:
            Dictionary containing the standard properties for all folder databases
        """
        return {
            "Name": {
                "title": {}  # Title property for linking to pages
            },
            "Type": {
                "select": {
                    "options": [
                        {"name": "Folder", "color": "blue"},
                        {"name": "Document", "color": "green"}
                    ]
                }
            },
            "Last Modified": {
                "date": {}  # Date property for file system timestamps
            },
            "Status": {
                "select": {
                    "options": [
                        {"name": "Processed", "color": "green"},
                        {"name": "Failed", "color": "red"},
                        {"name": "Skipped", "color": "yellow"}
                    ]
                }
            }
        }