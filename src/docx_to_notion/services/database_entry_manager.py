"""Service for managing database entries in embedded databases."""

import logging
from datetime import datetime
from typing import Any

from notion_client import Client
from notion_client.errors import APIResponseError


logger = logging.getLogger(__name__)


class DatabaseEntryManager:
    """Manages database entries for both subfolders and documents.
    
    This service handles adding entries to folder databases for both subfolders
    and documents, with proper linking to their corresponding Notion pages.
    It also manages status updates for tracking processing results.
    """
    
    def __init__(self, notion_client: Client) -> None:
        """Initialize with Notion client.
        
        Args:
            notion_client: Authenticated Notion client instance
        """
        self.notion_client: Client = notion_client
    
    def add_folder_entry(
        self, 
        database_id: str, 
        folder_name: str, 
        folder_page_id: str,
        last_modified: datetime | None = None
    ) -> str:
        """Add folder entry to database with proper linking.
        
        Creates a database entry for a subfolder that links the Name property
        to the folder's Notion page, enabling navigation through the hierarchy.
        
        Args:
            database_id: ID of the parent folder's database
            folder_name: Name of the folder to add
            folder_page_id: ID of the folder's Notion page
            last_modified: Optional last modified timestamp from file system
            
        Returns:
            Page ID of the created database entry
            
        Raises:
            APIResponseError: If entry creation fails
        """
        logger.info(f"Adding folder entry '{folder_name}' to database {database_id}")
        
        try:
            # Build properties dictionary
            # Format page ID for Notion URL (remove dashes)
            page_id_for_url = folder_page_id.replace("-", "")
            
            properties: dict[str, Any] = {
                "Name": {
                    "title": [
                        {
                            "type": "text",
                            "text": {
                                "content": folder_name,
                                "link": {"url": f"https://notion.so/{page_id_for_url}"}
                            }
                        }
                    ]
                },
                "Type": {
                    "select": {"name": "Folder"}
                },
                "Status": {
                    "select": {"name": "Processed"}
                }
            }
            
            # Only add Last Modified if we have a valid date
            if last_modified:
                properties["Last Modified"] = {
                    "date": {
                        "start": last_modified.isoformat()
                    }
                }
            
            # Create the database entry with linked Name property
            entry_response = self.notion_client.pages.create(
                parent={"database_id": database_id},
                properties=properties
            )
            
            entry_page_id = entry_response["id"]
            logger.info(f"Successfully created folder entry {entry_page_id} for '{folder_name}'")
            
            return entry_page_id
            
        except APIResponseError as e:
            logger.error(f"Failed to create folder entry '{folder_name}' in database {database_id}: {e}")
            raise
    
    def add_document_entry(
        self, 
        database_id: str, 
        document_name: str, 
        document_page_id: str,
        status: str = "Processed",
        last_modified: datetime | None = None
    ) -> str:
        """Add document entry to database with page link.
        
        Creates a database entry for a document that links the Name property
        to the document's Notion page, enabling access to the full content.
        
        Args:
            database_id: ID of the parent folder's database
            document_name: Name of the document to add
            document_page_id: ID of the document's Notion page
            status: Processing status (default: "Processed")
            last_modified: Optional last modified timestamp from file system
            
        Returns:
            Page ID of the created database entry
            
        Raises:
            APIResponseError: If entry creation fails
        """
        logger.info(f"Adding document entry '{document_name}' to database {database_id}")
        
        try:
            # Build properties dictionary
            # Format page ID for Notion URL (remove dashes)
            page_id_for_url = document_page_id.replace("-", "")
            
            properties: dict[str, Any] = {
                "Name": {
                    "title": [
                        {
                            "type": "text",
                            "text": {
                                "content": document_name,
                                "link": {"url": f"https://notion.so/{page_id_for_url}"}
                            }
                        }
                    ]
                },
                "Type": {
                    "select": {"name": "Document"}
                },
                "Status": {
                    "select": {"name": status}
                }
            }
            
            # Only add Last Modified if we have a valid date
            if last_modified:
                properties["Last Modified"] = {
                    "date": {
                        "start": last_modified.isoformat()
                    }
                }
            
            # Create the database entry with linked Name property
            entry_response = self.notion_client.pages.create(
                parent={"database_id": database_id},
                properties=properties
            )
            
            entry_page_id = entry_response["id"]
            logger.info(f"Successfully created document entry {entry_page_id} for '{document_name}'")
            
            return entry_page_id
            
        except APIResponseError as e:
            logger.error(f"Failed to create document entry '{document_name}' in database {database_id}: {e}")
            raise
    
    def update_entry_status(
        self, 
        entry_page_id: str, 
        status: str, 
        error_message: str | None = None
    ) -> None:
        """Update the status of a database entry.
        
        Updates the Status property of an existing database entry, typically
        used to mark entries as "Failed" or "Skipped" when processing errors occur.
        
        Args:
            entry_page_id: ID of the database entry page to update
            status: New status value ("Processed", "Failed", or "Skipped")
            error_message: Optional error message for logging
            
        Raises:
            APIResponseError: If status update fails
        """
        logger.info(f"Updating entry {entry_page_id} status to '{status}'")
        
        if error_message:
            logger.warning(f"Entry {entry_page_id} status update reason: {error_message}")
        
        try:
            _ = self.notion_client.pages.update(
                page_id=entry_page_id,
                properties={
                    "Status": {
                        "select": {"name": status}
                    }
                }
            )
            
            logger.info(f"Successfully updated entry {entry_page_id} status to '{status}'")
            
        except APIResponseError as e:
            logger.error(f"Failed to update entry {entry_page_id} status to '{status}': {e}")
            raise
    
    def validate_entry_creation(self, entry_page_id: str, expected_type: str) -> bool:
        """Validate that a database entry was created successfully.
        
        Args:
            entry_page_id: ID of the entry page to validate
            expected_type: Expected Type value ("Folder" or "Document")
            
        Returns:
            True if entry exists with correct properties, False otherwise
        """
        try:
            entry_info = self.notion_client.pages.retrieve(entry_page_id)
            properties = entry_info.get("properties", {})
            
            # Check if Type property matches expected value
            type_property = properties.get("Type", {})
            if type_property.get("select", {}).get("name") != expected_type:
                logger.warning(f"Entry {entry_page_id} has incorrect type")
                return False
            
            # Check if Name property exists and has content
            name_property = properties.get("Name", {})
            title_content = name_property.get("title", [])
            if not title_content:
                logger.warning(f"Entry {entry_page_id} has empty Name property")
                return False
                
            logger.debug(f"Entry {entry_page_id} validated successfully")
            return True
            
        except APIResponseError as e:
            logger.error(f"Failed to validate entry {entry_page_id}: {e}")
            return False