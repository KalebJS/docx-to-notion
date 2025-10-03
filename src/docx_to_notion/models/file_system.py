"""File system data models for folder hierarchy representation."""

from dataclasses import dataclass, field
from typing import Optional, Dict, List


@dataclass
class FileNode:
    """Represents a file or folder in the source hierarchy.
    
    Attributes:
        path: Full path to file/folder
        name: File/folder name
        parent_path: Path to parent folder (None for root)
        depth: Depth in hierarchy (0 for root)
        is_folder: True for folders, False for DOCX files
    """
    path: str
    name: str
    parent_path: Optional[str]
    depth: int
    is_folder: bool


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
    """
    root: List[TreeNode]
    node_map: Dict[str, TreeNode] = field(default_factory=dict)
