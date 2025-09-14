"""
File scanner module for directory traversal and DOCX file identification.

This module provides functionality to recursively scan directory structures,
identify DOCX files, and extract file metadata while preserving the original
directory hierarchy for later processing.
"""

import os
import zipfile
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from ..models.data_models import FileInfo, ProcessingStatus


class FileScanner:
    """
    Scanner class for recursive directory traversal and DOCX file identification.
    
    This class handles the discovery and cataloging of files within a directory
    structure, with special handling for DOCX files that need to be processed.
    """
    
    def __init__(self):
        """Initialize the FileScanner."""
        pass
    
    def scan_directory(self, root_path: str) -> List[FileInfo]:
        """
        Recursively scan a directory and return structured FileInfo objects.
        
        Args:
            root_path: The root directory path to scan
            
        Returns:
            List of FileInfo objects for all discovered files
            
        Raises:
            FileNotFoundError: If the root_path doesn't exist
            PermissionError: If access to directory is denied
        """
        if not os.path.exists(root_path):
            raise FileNotFoundError(f"Directory not found: {root_path}")
        
        if not os.path.isdir(root_path):
            raise ValueError(f"Path is not a directory: {root_path}")
        
        files = []
        root_path = os.path.abspath(root_path)
        
        for root, dirs, filenames in os.walk(root_path):
            for filename in filenames:
                file_path = os.path.join(root, filename)
                
                try:
                    # Get file metadata
                    stat_info = os.stat(file_path)
                    file_size = stat_info.st_size
                    created_at = datetime.fromtimestamp(stat_info.st_ctime)
                    
                    # Determine file type and processing status
                    if self.is_docx_file(file_path):
                        file_type = "docx"
                        status = ProcessingStatus.PENDING
                    else:
                        file_type = self._get_file_extension(filename)
                        status = ProcessingStatus.SKIPPED
                    
                    # Get relative path structure
                    relative_path = self.get_relative_structure(file_path, root_path)
                    
                    file_info = FileInfo(
                        id=None,  # Will be set by database
                        file_path=file_path,
                        relative_path=relative_path,
                        file_type=file_type,
                        size=file_size,
                        status=status,
                        created_at=created_at
                    )
                    
                    files.append(file_info)
                    
                except (OSError, PermissionError) as e:
                    # Log the error but continue processing other files
                    print(f"Warning: Could not access file {file_path}: {e}")
                    continue
        
        return files
    
    def is_docx_file(self, file_path: str) -> bool:
        """
        Identify DOCX files by extension and content validation.
        
        This method checks both the file extension and validates that the file
        is actually a valid DOCX document by checking its internal structure.
        
        Args:
            file_path: Path to the file to check
            
        Returns:
            True if the file is a valid DOCX file, False otherwise
        """
        # First check file extension
        if not file_path.lower().endswith('.docx'):
            return False
        
        # Validate DOCX structure by checking if it's a valid ZIP with required components
        try:
            with zipfile.ZipFile(file_path, 'r') as docx_zip:
                # DOCX files are ZIP archives with specific required files
                required_files = [
                    'word/document.xml',
                    '[Content_Types].xml'
                ]
                
                zip_contents = docx_zip.namelist()
                
                # Check if all required files are present
                for required_file in required_files:
                    if required_file not in zip_contents:
                        return False
                
                return True
                
        except (zipfile.BadZipFile, FileNotFoundError, PermissionError):
            # If we can't read it as a ZIP or access is denied, it's not a valid DOCX
            return False
    
    def get_relative_structure(self, file_path: str, root_path: str) -> str:
        """
        Get the relative path structure to preserve directory hierarchy.
        
        This method calculates the relative path from the root directory,
        which is essential for recreating the same structure in Notion.
        
        Args:
            file_path: Absolute path to the file
            root_path: Absolute path to the root directory
            
        Returns:
            Relative path from root to the file
        """
        # Ensure both paths are absolute for consistent comparison
        abs_file_path = os.path.abspath(file_path)
        abs_root_path = os.path.abspath(root_path)
        
        # Calculate relative path
        try:
            relative_path = os.path.relpath(abs_file_path, abs_root_path)
            # Normalize path separators for cross-platform compatibility
            return relative_path.replace(os.sep, '/')
        except ValueError:
            # This can happen if paths are on different drives (Windows)
            # In this case, return the full path
            return abs_file_path
    
    def _get_file_extension(self, filename: str) -> str:
        """
        Extract file extension from filename.
        
        Args:
            filename: Name of the file
            
        Returns:
            File extension without the dot, or 'unknown' if no extension
        """
        if '.' in filename:
            return filename.rsplit('.', 1)[1].lower()
        return 'unknown'