"""Service for mapping flat file lists to hierarchical tree structures."""

import logging
from typing import List
from collections import deque

from ..models.file_system import FileNode, TreeNode, HierarchyTree


logger = logging.getLogger(__name__)


class HierarchyMapper:
    """Maps a flat list of FileNodes into a hierarchical tree structure.
    
    This class builds a tree representation of the file system hierarchy,
    enabling parent-first processing order for Notion page creation.
    """
    
    def __init__(self, file_nodes: List[FileNode]):
        """Initialize the mapper with a list of file nodes.
        
        Args:
            file_nodes: Flat list of FileNode objects from folder scanning
        """
        self.file_nodes = file_nodes
        self.hierarchy_tree: HierarchyTree | None = None
    
    def build_hierarchy(self) -> HierarchyTree:
        """Build hierarchical tree structure from flat list of FileNodes.
        
        Creates TreeNode objects for each FileNode and links children to parents
        based on the parent_path attribute. Builds a node_map for O(1) lookups.
        
        Returns:
            HierarchyTree with root nodes and complete node_map
        """
        logger.info(f"Building hierarchy from {len(self.file_nodes)} file nodes")
        
        # Create TreeNode for each FileNode
        node_map = {}
        for file_node in self.file_nodes:
            tree_node = TreeNode(file_node=file_node)
            node_map[file_node.path] = tree_node
        
        # Link children to parents and identify root nodes
        root_nodes = []
        for file_node in self.file_nodes:
            tree_node = node_map[file_node.path]
            
            if file_node.parent_path is None:
                # This is a root node
                root_nodes.append(tree_node)
            else:
                # Link to parent
                parent_node = node_map.get(file_node.parent_path)
                if parent_node:
                    parent_node.children.append(tree_node)
                else:
                    logger.warning(f"Parent node not found for: {file_node.path}")
        
        # Create and store the hierarchy tree
        self.hierarchy_tree = HierarchyTree(root=root_nodes, node_map=node_map)
        logger.info(f"Hierarchy built with {len(root_nodes)} root nodes")
        return self.hierarchy_tree

    def get_processing_order(self) -> List[FileNode]:
        """Return files in parent-first, breadth-first order.
        
        Uses breadth-first traversal to ensure parent folders/pages are
        created before their children. Handles multiple root nodes.
        
        Returns:
            List of FileNode objects in processing order
            
        Raises:
            ValueError: If build_hierarchy() hasn't been called yet
        """
        if self.hierarchy_tree is None:
            logger.error("get_processing_order() called before build_hierarchy()")
            raise ValueError("Must call build_hierarchy() before get_processing_order()")
        
        logger.info("Generating processing order (breadth-first)")
        processing_order = []
        queue = deque(self.hierarchy_tree.root)
        
        while queue:
            # Process node at front of queue
            tree_node = queue.popleft()
            processing_order.append(tree_node.file_node)
            
            # Add all children to the back of queue
            # This ensures breadth-first traversal (parents before children)
            for child in tree_node.children:
                queue.append(child)
        
        logger.info(f"Processing order generated: {len(processing_order)} nodes")
        return processing_order
