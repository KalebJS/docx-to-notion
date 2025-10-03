"""Migration orchestrator for coordinating the DOCX to Notion migration process."""

import logging
from typing import Optional
from notion_client import Client

from .models.config import Config
from .models.file_system import FileNode
from .models.tracking import MigrationReport
from .services.folder_scanner import FolderScanner
from .services.hierarchy_mapper import HierarchyMapper
from .services.docx_converter import DocxToMarkdownConverter
from .services.markdown_transformer import MarkdownToNotionTransformer
from .services.notion_page_creator import NotionPageCreator
from .services.progress_tracker import ProgressTracker
from .services.error_handler import ErrorHandler
from .services.rate_limiter import RateLimiter


logger = logging.getLogger(__name__)


class MigrationOrchestrator:
    """Orchestrates the complete DOCX to Notion migration process.
    
    This class coordinates all components of the migration pipeline:
    - Scanning folder structure
    - Building hierarchy
    - Converting DOCX files
    - Transforming to Notion blocks
    - Creating Notion pages
    - Tracking progress and errors
    """
    
    def __init__(self, config: Config):
        """Initialize the migration orchestrator with configuration.
        
        Creates instances of all service classes and initializes the Notion client.
        
        Args:
            config: Configuration object with all migration settings
        """
        self.config = config
        
        # Initialize Notion client
        self.notion_client = Client(auth=config.notion_token)
        logger.info("Notion client initialized")
        
        # Initialize rate limiter
        self.rate_limiter = RateLimiter(max_calls=2700, window_seconds=900)
        logger.info("Rate limiter initialized")
        
        # Initialize service components
        self.scanner = FolderScanner(config.source_folder)
        self.converter = DocxToMarkdownConverter()
        self.transformer = MarkdownToNotionTransformer()
        self.page_creator = NotionPageCreator(
            notion_client=self.notion_client,
            database_id=config.database_id,
            rate_limiter=self.rate_limiter
        )
        self.error_handler = ErrorHandler(max_retries=config.retry_limit)
        
        logger.info(f"MigrationOrchestrator initialized for source: {config.source_folder}")

    def _process_folder(
        self, 
        folder_node: FileNode, 
        parent_page_id: Optional[str]
    ) -> str:
        """Create an empty Notion page for a folder.
        
        Creates a Notion page that represents a folder in the hierarchy.
        This page serves as a parent for all files and subfolders within it.
        
        Args:
            folder_node: FileNode representing the folder
            parent_page_id: ID of the parent page (None for root-level folders)
            
        Returns:
            The ID of the created Notion page
            
        Raises:
            Exception: If page creation fails
        """
        try:
            logger.info(f"Processing folder: {folder_node.name}")
            
            # Create empty Notion page with folder name as title
            page_id = self.page_creator.create_page(
                title=folder_node.name,
                blocks=[],  # Empty blocks for folder pages
                parent_id=parent_page_id
            )
            
            logger.info(f"Created folder page: {folder_node.name} (ID: {page_id})")
            return page_id
            
        except Exception as e:
            logger.error(f"Failed to create folder page for {folder_node.name}: {e}")
            raise

    def _process_file(
        self, 
        file_node: FileNode, 
        parent_page_id: Optional[str],
        progress_tracker: ProgressTracker
    ) -> bool:
        """Process a DOCX file through the conversion pipeline.
        
        Converts the DOCX file to Markdown, transforms it to Notion blocks,
        and creates a Notion page with the content. Handles errors using
        the error handler and updates progress tracker.
        
        Args:
            file_node: FileNode representing the DOCX file
            parent_page_id: ID of the parent page (folder or database)
            progress_tracker: ProgressTracker instance for logging progress
            
        Returns:
            True if processing succeeded, False otherwise
        """
        attempt = 0
        max_attempts = self.config.retry_limit + 1  # Initial attempt + retries
        
        while attempt < max_attempts:
            attempt += 1
            
            try:
                # Update progress
                progress_tracker.update(file_node.name, "converting")
                
                # Step 1: Convert DOCX to Markdown
                logger.info(f"Converting DOCX file: {file_node.path}")
                conversion_result = self.converter.convert(file_node.path)
                
                if not conversion_result.success:
                    # Handle conversion error
                    error_action = self.error_handler.handle_conversion_error(
                        file_node.path,
                        Exception(conversion_result.error_message)
                    )
                    
                    if error_action.action == "skip":
                        progress_tracker.log_error(file_node.name, error_action.message)
                        return False
                    
                    continue
                
                # Step 2: Transform Markdown to Notion blocks
                logger.info(f"Transforming to Notion blocks: {file_node.name}")
                blocks = self.transformer.transform(conversion_result.markdown_content)
                
                if not blocks:
                    logger.warning(f"No blocks generated for {file_node.name}, creating empty page")
                
                # Step 3: Create Notion page with blocks
                logger.info(f"Creating Notion page: {file_node.name}")
                
                # Use filename without extension as page title
                title = file_node.name.rsplit('.', 1)[0] if '.' in file_node.name else file_node.name
                
                page_id = self.page_creator.create_page(
                    title=title,
                    blocks=blocks,
                    parent_id=parent_page_id
                )
                
                # Success - log and return
                page_url = f"https://notion.so/{page_id.replace('-', '')}"
                progress_tracker.log_success(file_node.name, page_url)
                logger.info(f"Successfully processed {file_node.name}")
                return True
                
            except Exception as e:
                logger.error(f"Error processing {file_node.name} (attempt {attempt}/{max_attempts}): {e}")
                
                # Handle API error
                error_action = self.error_handler.handle_api_error(e, attempt)
                
                if error_action.action == "retry":
                    logger.info(f"Retrying {file_node.name} after {error_action.wait_seconds}s")
                    import time
                    time.sleep(error_action.wait_seconds)
                    continue
                    
                elif error_action.action == "skip":
                    progress_tracker.log_error(file_node.name, error_action.message)
                    return False
                    
                elif error_action.action == "abort":
                    logger.error(f"Aborting migration due to: {error_action.message}")
                    progress_tracker.log_error(file_node.name, error_action.message)
                    raise Exception(f"Migration aborted: {error_action.message}")
        
        # Max attempts reached
        error_msg = f"Max retry attempts ({max_attempts}) exceeded"
        progress_tracker.log_error(file_node.name, error_msg)
        return False

    def run(self) -> MigrationReport:
        """Execute the complete migration pipeline.
        
        Orchestrates the entire migration process:
        1. Scan source folder recursively
        2. Build hierarchy tree
        3. Get processing order (parent-first)
        4. Process each node in order (folders and files)
        5. Track notion_page_id for each created page
        6. Generate final migration report
        
        Returns:
            MigrationReport with statistics and results
            
        Raises:
            Exception: If a critical error occurs that should abort migration
        """
        logger.info("=" * 60)
        logger.info("Starting DOCX to Notion migration")
        logger.info("=" * 60)
        
        try:
            # Step 1: Scan source folder
            logger.info(f"Scanning source folder: {self.config.source_folder}")
            file_nodes = self.scanner.scan()
            total_files = self.scanner.get_total_file_count()
            
            logger.info(f"Found {len(file_nodes)} nodes ({total_files} DOCX files)")
            
            if total_files == 0:
                logger.warning("No DOCX files found in source folder")
                return MigrationReport(
                    total_files=0,
                    successful=0,
                    failed=0,
                    skipped=0,
                    failed_files=[],
                    duration_seconds=0.0
                )
            
            # Step 2: Build hierarchy tree
            logger.info("Building hierarchy tree")
            mapper = HierarchyMapper(file_nodes)
            hierarchy_tree = mapper.build_hierarchy()
            
            # Step 3: Get processing order (parent-first, breadth-first)
            logger.info("Determining processing order")
            processing_order = mapper.get_processing_order()
            logger.info(f"Processing order determined: {len(processing_order)} nodes")
            
            # Step 4: Initialize progress tracker
            progress_tracker = ProgressTracker(total_files=total_files)
            
            # Step 5: Process each node in order
            logger.info("Beginning node processing")
            
            for node in processing_order:
                # Get the TreeNode from the hierarchy to access/store notion_page_id
                tree_node = hierarchy_tree.node_map.get(node.path)
                
                if not tree_node:
                    logger.warning(f"TreeNode not found for path: {node.path}")
                    continue
                
                # Determine parent page ID
                parent_page_id = None
                if node.parent_path:
                    parent_tree_node = hierarchy_tree.node_map.get(node.parent_path)
                    if parent_tree_node and parent_tree_node.notion_page_id:
                        parent_page_id = parent_tree_node.notion_page_id
                
                # Process based on node type
                if node.is_folder:
                    # Process folder - create empty page
                    try:
                        page_id = self._process_folder(node, parent_page_id)
                        # Store page ID in tree node for children to use
                        tree_node.notion_page_id = page_id
                        logger.debug(f"Stored page_id for folder {node.name}: {page_id}")
                    except Exception as e:
                        logger.error(f"Failed to process folder {node.name}: {e}")
                        # Continue processing other nodes even if folder creation fails
                        continue
                        
                else:
                    # Process DOCX file - convert and create page with content
                    _ = self._process_file(node, parent_page_id, progress_tracker)
                    
                    # Note: We don't store page_id for files since they won't have children
                    # If needed in the future, we could modify _process_file to return page_id
            
            # Step 6: Generate final report
            logger.info("Migration processing complete, generating report")
            report = progress_tracker.generate_report()
            
            # Log summary
            logger.info("=" * 60)
            logger.info("Migration Summary")
            logger.info("=" * 60)
            logger.info(f"Total files: {report.total_files}")
            logger.info(f"Successful: {report.successful}")
            logger.info(f"Failed: {report.failed}")
            logger.info(f"Skipped: {report.skipped}")
            logger.info(f"Duration: {report.duration_seconds:.2f} seconds")
            
            if report.failed_files:
                logger.info("Failed files:")
                for filename, error in report.failed_files:
                    logger.info(f"  - {filename}: {error}")
            
            logger.info("=" * 60)
            
            return report
            
        except Exception as e:
            logger.error(f"Critical error during migration: {e}", exc_info=True)
            raise
