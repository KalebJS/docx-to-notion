"""Folder scanning service for discovering DOCX files in directory hierarchies."""

import logging
import os
from typing import List
from pathlib import Path

from ..models.file_system import FileNode


logger = logging.getLogger(__name__)


class FolderScanner:
    """Scans folder structures to discover DOCX files and build file hierarchy.
    
    This class recursively traverses a directory structure, identifying both
    folders and DOCX files, and creates FileNode objects that preserve the
    hierarchical relationships needed for Notion page creation.
    """
    
    def __init__(self, root_path: str):
        """Initialize the FolderScanner with a root directory path.
        
        Args:
            root_path: Path to the root folder to scan
            
        Raises:
            ValueError: If root_path doesn't exist or isn't a directory
        """
        self.root_path = os.path.abspath(root_path)
        
        if not os.path.exists(self.root_path):
            logger.error(f"Root path does not exist: {root_path}")
            raise ValueError(f"Root path does not exist: {root_path}")
        
        if not os.path.isdir(self.root_path):
            logger.error(f"Root path is not a directory: {root_path}")
            raise ValueError(f"Root path is not a directory: {root_path}")
        
        self._file_nodes: List[FileNode] = []
        self._docx_count: int = 0
        logger.info(f"FolderScanner initialized with root path: {root_path}")
    
    def scan(self) -> List[FileNode]:
        """Recursively scan folder structure and return file nodes.
        
        Uses os.walk() to traverse all subdirectories, creating FileNode objects
        for both folders and DOCX files. Calculates depth and parent relationships
        to preserve the hierarchy.
        
        Returns:
            List of FileNode objects representing the complete hierarchy
        """
        logger.info(f"Starting folder scan: {self.root_path}")
        self._file_nodes = []
        self._docx_count = 0
        
        # Calculate the base depth (number of path components in root)
        root_parts = Path(self.root_path).parts
        base_depth = len(root_parts)
        
        # Walk the directory tree
        for dirpath, dirnames, filenames in os.walk(self.root_path):
            current_path = os.path.abspath(dirpath)
            
            # Calculate depth relative to root
            # Folders directly under root have depth 0
            # Use relative path components to calculate depth
            if current_path == self.root_path:
                folder_depth = -1  # Root itself (we don't create a node for it)
            else:
                rel_path = os.path.relpath(current_path, self.root_path)
                folder_depth = len(Path(rel_path).parts) - 1
            
            # Determine parent path
            # For folders directly under root, parent_path should be None
            parent_path = None
            if current_path != self.root_path:
                parent_dir = os.path.dirname(current_path)
                # Only set parent_path if parent is not the root
                if parent_dir != self.root_path:
                    parent_path = parent_dir
            
            # Create FileNode for current directory (unless it's the root)
            # We skip the root folder itself as it's just the container
            if current_path != self.root_path:
                folder_name = os.path.basename(current_path)
                folder_node = FileNode(
                    path=current_path,
                    name=folder_name,
                    parent_path=parent_path,
                    depth=folder_depth,
                    is_folder=True
                )
                self._file_nodes.append(folder_node)
            
            # Create FileNode for each DOCX file in current directory
            # Files have depth = parent folder depth + 1
            file_depth = folder_depth + 1
            for filename in filenames:
                if filename.lower().endswith('.docx') and not filename.startswith('~$'):
                    # Skip temporary Word files (start with ~$)
                    file_path = os.path.join(current_path, filename)
                    # Files in root folder should have parent_path=None
                    file_parent_path = None if current_path == self.root_path else current_path
                    file_node = FileNode(
                        path=file_path,
                        name=filename,
                        parent_path=file_parent_path,
                        depth=file_depth,
                        is_folder=False
                    )
                    self._file_nodes.append(file_node)
                    self._docx_count += 1
        
        logger.info(f"Scan complete: Found {len(self._file_nodes)} nodes ({self._docx_count} DOCX files)")
        return self._file_nodes
    
    def get_total_file_count(self) -> int:
        """Get total number of DOCX files found during scan.
        
        Returns:
            Count of DOCX files discovered
            
        Note:
            This returns 0 if scan() hasn't been called yet
        """
        return self._docx_count
