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
    """Standard schema for embedded databases in folder pages.
    
    Defines consistent properties across all folder databases:
    - Name (title): Links to the actual page
    - Type (select): Folder or Document
    - Last Modified (date): File system timestamp
    - Status (select): Processing status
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
        },
        "Last Modified": {
            "date": {}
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
    })
    
    def get_properties(self) -> Dict[str, Dict[str, Any]]:
        """Get the properties dictionary for database creation."""
        return self.properties
    
    def get_type_options(self) -> List[str]:
        """Get available Type select options."""
        return [option["name"] for option in self.properties["Type"]["select"]["options"]]
    
    def get_status_options(self) -> List[str]:
        """Get available Status select options."""
        return [option["name"] for option in self.properties["Status"]["select"]["options"]]