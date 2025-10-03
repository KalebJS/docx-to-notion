"""Service for creating embedded databases within Notion pages."""

import logging

from notion_client import Client
from notion_client.errors import APIResponseError

from ..models.database import DatabaseSchema


logger = logging.getLogger(__name__)


class EmbeddedDatabaseCreator:
    """Creates inline databases within folder pages with consistent schema.
    
    This service handles the creation of embedded (inline) databases that are
    directly embedded within Notion pages, creating a seamless browsing experience
    for hierarchical folder structures.
    """
    
    def __init__(self, notion_client: Client) -> None:
        """Initialize with Notion client.
        
        Args:
            notion_client: Authenticated Notion client instance
        """
        self.notion_client: Client = notion_client
        self.schema: DatabaseSchema = DatabaseSchema()
    
    def create_inline_database(
        self, 
        parent_page_id: str, 
        database_title: str = "Contents"
    ) -> str:
        """Create inline database within parent page.
        
        Creates an embedded database using the is_inline=True parameter,
        which embeds the database directly in the page content rather than
        creating a separate database page.
        
        Args:
            parent_page_id: ID of the page to embed the database in
            database_title: Title for the database (default: "Contents")
            
        Returns:
            Database ID of the created inline database
            
        Raises:
            APIResponseError: If database creation fails
        """
        logger.info(f"Creating inline database '{database_title}' in page {parent_page_id}")
        
        try:
            database_response = self.notion_client.databases.create(
                parent={
                    "type": "page_id",
                    "page_id": parent_page_id
                },
                title=[
                    {
                        "type": "text",
                        "text": {"content": database_title}
                    }
                ],
                properties=self.schema.get_properties(),
                is_inline=True  # Key property for embedded database
            )
            
            database_id = database_response["id"]
            logger.info(f"Successfully created inline database {database_id}")
            
            # Create default view sorted by Type then Name
            self.create_default_view(database_id)
            
            return database_id
            
        except APIResponseError as e:
            logger.error(f"Failed to create inline database in page {parent_page_id}: {e}")
            raise
    
    def get_database_schema(self) -> DatabaseSchema:
        """Get the standard schema for all folder databases.
        
        Returns:
            DatabaseSchema instance with standard properties
        """
        return self.schema
    
    def create_default_view(self, database_id: str) -> None:
        """Create default view sorted by Type then Name.
        
        Creates a view that sorts entries by Type (Folder first, then Document)
        and then by Name alphabetically within each type.
        
        Args:
            database_id: ID of the database to create the view for
        """
        logger.debug(f"Creating default view for database {database_id}")
        
        try:
            # Note: The Notion API doesn't currently support creating custom views
            # via the API. The database will use the default view which can be
            # manually configured in the Notion UI if needed.
            # This method is a placeholder for future API support.
            
            # For now, we'll just log that the default view would be created
            logger.debug(f"Default view configuration ready for database {database_id}")
            logger.debug("Note: Custom view creation requires manual configuration in Notion UI")
            
        except APIResponseError as e:
            logger.warning(f"Could not create custom view for database {database_id}: {e}")
            # Don't raise - this is not critical for functionality
    
    def validate_database_creation(self, database_id: str) -> bool:
        """Validate that the database was created successfully.
        
        Args:
            database_id: ID of the database to validate
            
        Returns:
            True if database exists and is accessible, False otherwise
        """
        try:
            database_info = self.notion_client.databases.retrieve(database_id)
            is_inline = database_info.get("is_inline", False)
            
            if not is_inline:
                logger.warning(f"Database {database_id} is not inline as expected")
                return False
                
            logger.debug(f"Database {database_id} validated successfully")
            return True
            
        except APIResponseError as e:
            logger.error(f"Failed to validate database {database_id}: {e}")
            return False