"""Database schema models for hierarchical Notion structure."""

from dataclasses import dataclass, field
from typing import Dict, Any, List


@dataclass
class FolderPageResult:
    """Result of creating a folder page with embedded database.
    
    Contains the essential information needed to track and reference
    a created folder page and its associated database.
    """
    page_id: str
    database_id: str
    page_title: str


@dataclass
class DatabaseSchema:
    """Simplified schema for embedded databases - content only, no tracking.
    
    Defines consistent properties across all folder databases:
    - Name (title): The page title for folders and documents
    - Type (select): Folder or Document
    
    This schema focuses purely on content organization without migration
    metadata. Pages are stored directly as database rows, where clicking
    a row opens the full page with its content.
    """
    
    properties: Dict[str, Dict[str, Any]] = field(default_factory=lambda: {
        "Name": {
            "title": {}
        },
        "Type": {
            "select": {
                "options": [
                    {"name": "Folder", "color": "blue"},
                    {"name": "Document", "color": "green"}
                ]
            }
        }
    })
    
    def get_properties(self) -> Dict[str, Dict[str, Any]]:
        """Get the properties dictionary for database creation."""
        return self.properties
    
    def get_type_options(self) -> List[str]:
        """Get available Type select options."""
        return [option["name"] for option in self.properties["Type"]["select"]["options"]]