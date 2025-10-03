"""File system data models for folder hierarchy representation."""

from dataclasses import dataclass, field
from typing import Optional, Dict, List
from datetime import datetime


@dataclass
class FileNode:
    """Represents a file or folder in the source hierarchy.
    
    Attributes:
        path: Full path to file/folder
        name: File/folder name
        parent_path: Path to parent folder (None for root)
        depth: Depth in hierarchy (0 for root)
        is_folder: True for folders, False for DOCX files
        notion_page_id: Notion page ID after creation (set during processing)
        database_id: Database ID for folders (None for files)
        last_modified: Last modification timestamp from file system
    """
    path: str
    name: str
    parent_path: Optional[str]
    depth: int
    is_folder: bool
    notion_page_id: Optional[str] = None
    database_id: Optional[str] = None
    last_modified: Optional[datetime] = None
    
    def has_notion_page(self) -> bool:
        """Check if this node has been processed and has a Notion page."""
        return self.notion_page_id is not None
    
    def has_database(self) -> bool:
        """Check if this folder node has an associated database."""
        return self.is_folder and self.database_id is not None
    
    def get_parent_folder_path(self) -> Optional[str]:
        """Get the path of the parent folder for hierarchical relationships."""
        return self.parent_path
    
    def is_root_level(self) -> bool:
        """Check if this node is at the root level (no parent)."""
        return self.parent_path is None


@dataclass
class TreeNode:
    """Represents a node in the hierarchical tree.
    
    Attributes:
        file_node: The FileNode this tree node wraps
        children: List of child TreeNodes
        notion_page_id: Notion page ID after creation (set during processing)
    """
    file_node: FileNode
    children: List['TreeNode'] = field(default_factory=list)
    notion_page_id: Optional[str] = None


@dataclass
class HierarchyTree:
    """Represents the complete folder/file hierarchy.
    
    Attributes:
        root: Root TreeNode(s) of the hierarchy
        node_map: Dictionary mapping file paths to TreeNodes for O(1) lookup
        database_map: Dictionary mapping folder paths to their database IDs
    """
    root: List[TreeNode]
    node_map: Dict[str, TreeNode] = field(default_factory=dict)
    database_map: Dict[str, str] = field(default_factory=dict)
    
    def get_folder_processing_order(self) -> List[FileNode]:
        """Get folders in parent-first order for hierarchical processing.
        
        Returns:
            List of FileNode objects representing folders, ordered so that
            parent folders appear before their children.
        """
        folders = []
        
        def _collect_folders_depth_first(nodes: List[TreeNode], current_depth: int = 0):
            # Sort nodes by name for consistent ordering at each level
            sorted_nodes = sorted(nodes, key=lambda n: n.file_node.name)
            
            for node in sorted_nodes:
                if node.file_node.is_folder:
                    folders.append(node.file_node)
                
                # Recursively process children
                if node.children:
                    _collect_folders_depth_first(node.children, current_depth + 1)
        
        _collect_folders_depth_first(self.root)
        return folders
    
    def get_document_nodes(self) -> List[FileNode]:
        """Get all document (non-folder) nodes from the hierarchy.
        
        Returns:
            List of FileNode objects representing documents.
        """
        documents = []
        
        def _collect_documents(nodes: List[TreeNode]):
            for node in nodes:
                if not node.file_node.is_folder:
                    documents.append(node.file_node)
                
                # Recursively process children
                if node.children:
                    _collect_documents(node.children)
        
        _collect_documents(self.root)
        return documents
    
    def get_parent_database_id(self, node_path: str) -> Optional[str]:
        """Get the database ID of the parent folder for a given node.
        
        Args:
            node_path: Path of the node whose parent database ID is needed
            
        Returns:
            Database ID of the parent folder, or None if no parent or parent has no database
        """
        if node_path not in self.node_map:
            return None
            
        node = self.node_map[node_path]
        parent_path = node.file_node.parent_path
        
        if parent_path is None:
            return None
            
        return self.database_map.get(parent_path)
    
    def set_folder_database_id(self, folder_path: str, database_id: str) -> None:
        """Set the database ID for a folder.
        
        Args:
            folder_path: Path of the folder
            database_id: Database ID to associate with the folder
        """
        self.database_map[folder_path] = database_id
        
        # Also update the FileNode if it exists
        if folder_path in self.node_map:
            self.node_map[folder_path].file_node.database_id = database_id
    
    def get_node(self, path: str) -> Optional[TreeNode]:
        """Get a TreeNode by its path.
        
        Args:
            path: Path of the node to retrieve
            
        Returns:
            TreeNode if found, None otherwise
        """
        return self.node_map.get(path)
