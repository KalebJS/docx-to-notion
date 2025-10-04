"""Hierarchical migration orchestrator for coordinating the DOCX to Notion migration process."""

import logging
from notion_client import Client

from ..models.config import HierarchicalConfig
from ..models.file_system import FileNode, HierarchyTree
from ..models.tracking import HierarchicalMigrationReport
from .folder_scanner import FolderScanner
from .hierarchy_mapper import HierarchyMapper
from .docx_converter import DocxToMarkdownConverter
from .markdown_transformer import MarkdownToNotionTransformer
from .root_page_manager import RootPageManager
from .hierarchical_page_creator import HierarchicalPageCreator
from .embedded_database_creator import EmbeddedDatabaseCreator
from .database_entry_manager import DatabaseEntryManager
from .progress_tracker import HierarchicalProgressTracker
from .error_handler import ErrorHandler
from .rate_limiter import RateLimiter


logger = logging.getLogger(__name__)


class HierarchicalMigrationOrchestrator:
    """Orchestrates the complete hierarchical DOCX to Notion migration process.
    
    This class coordinates all components of the hierarchical migration pipeline:
    - Setting up root page and clearing content
    - Creating folder pages with embedded databases in parent-first order
    - Converting DOCX files and creating document pages
    - Adding database entries for both folders and documents
    - Tracking progress and handling errors
    """
    
    def __init__(self, config: HierarchicalConfig, progress_callback=None, log_callback=None):
        """Initialize the hierarchical migration orchestrator with configuration.
        
        Creates instances of all service classes and initializes the Notion client.
        
        Args:
            config: HierarchicalConfig object with all migration settings
            progress_callback: Optional callback for progress updates (current, total, status)
            log_callback: Optional callback for log messages (message, level)
        """
        self.config: HierarchicalConfig = config
        self.progress_callback = progress_callback
        self.log_callback = log_callback
        
        # Initialize Notion client
        self.notion_client: Client = Client(auth=config.notion_token)
        logger.info("Notion client initialized")
        
        # Initialize rate limiter
        self.rate_limiter: RateLimiter = RateLimiter(max_calls=2700, window_seconds=900)
        logger.info("Rate limiter initialized")
        
        # Initialize service components
        self.scanner: FolderScanner = FolderScanner(config.source_folder)
        self.converter: DocxToMarkdownConverter = DocxToMarkdownConverter()
        self.transformer: MarkdownToNotionTransformer = MarkdownToNotionTransformer()
        self.error_handler: ErrorHandler = ErrorHandler(max_retries=config.retry_limit)
        
        # Initialize hierarchical-specific services
        self.root_page_manager: RootPageManager = RootPageManager(
            notion_client=self.notion_client,
            root_page_id=config.root_page_id,
            rate_limiter=self.rate_limiter
        )
        
        self.database_creator: EmbeddedDatabaseCreator = EmbeddedDatabaseCreator(
            notion_client=self.notion_client
        )
        
        self.page_creator: HierarchicalPageCreator = HierarchicalPageCreator(
            notion_client=self.notion_client,
            database_creator=self.database_creator,
            rate_limiter=self.rate_limiter
        )
        
        self.entry_manager: DatabaseEntryManager = DatabaseEntryManager(
            notion_client=self.notion_client
        )
        
        logger.info(f"HierarchicalMigrationOrchestrator initialized for source: {config.source_folder}")
        logger.info(f"Root page ID: {config.root_page_id}")

    def run(self) -> HierarchicalMigrationReport:
        """Execute the complete hierarchical migration pipeline.
        
        Orchestrates the entire migration process:
        1. Setup root page and create root database
        2. Scan source folder and build hierarchy
        3. Process folders in parent-first order
        4. Process documents and add to parent databases
        5. Generate final migration report
        
        Returns:
            HierarchicalMigrationReport with statistics and results
            
        Raises:
            Exception: If a critical error occurs that should abort migration
        """
        logger.info("=" * 60)
        logger.info("Starting Hierarchical DOCX to Notion migration")
        logger.info("=" * 60)
        
        try:
            # Step 1: Setup root page
            logger.info("Setting up root page")
            root_database_id = self._setup_root_page()
            
            # Step 2: Scan source folder
            logger.info(f"Scanning source folder: {self.config.source_folder}")
            file_nodes = self.scanner.scan()
            total_files = self.scanner.get_total_file_count()
            
            logger.info(f"Found {len(file_nodes)} nodes ({total_files} DOCX files)")
            
            if total_files == 0:
                logger.warning("No DOCX files found in source folder")
                return HierarchicalMigrationReport(
                    total_folders=0,
                    total_documents=0,
                    folders_created=0,
                    documents_processed=0,
                    databases_created=0,
                    database_entries_added=0,
                    successful_documents=0,
                    failed_documents=0,
                    failed_files=[],
                    duration_seconds=0.0,
                    root_page_url=f"https://notion.so/{self.config.root_page_id.replace('-', '')}"
                )
            
            # Step 3: Build hierarchy tree
            logger.info("Building hierarchy tree")
            mapper = HierarchyMapper(file_nodes)
            hierarchy = mapper.build_hierarchy()
            
            # Step 4: Initialize hierarchical progress tracker
            folders = hierarchy.get_folder_processing_order()
            total_folders = len(folders)
            progress_tracker = HierarchicalProgressTracker(
                total_folders=total_folders,
                total_documents=total_files,
                root_page_id=self.config.root_page_id,
                progress_callback=self.progress_callback,
                log_callback=self.log_callback
            )
            
            # Step 5: Process folder hierarchy (parent-first)
            logger.info("Processing folder hierarchy")
            self._process_folder_hierarchy(hierarchy, root_database_id, progress_tracker)
            
            # Step 6: Process documents
            logger.info("Processing documents")
            self._process_documents(hierarchy, progress_tracker)
            
            # Step 7: Generate final report
            logger.info("Migration processing complete, generating report")
            report = progress_tracker.generate_hierarchical_report()
            
            # Log summary
            logger.info("=" * 60)
            logger.info("Hierarchical Migration Summary")
            logger.info("=" * 60)
            logger.info(f"Total folders: {report.total_folders}")
            logger.info(f"Total documents: {report.total_documents}")
            logger.info(f"Folders created: {report.folders_created}")
            logger.info(f"Databases created: {report.databases_created}")
            logger.info(f"Database entries added: {report.database_entries_added}")
            logger.info(f"Documents processed: {report.documents_processed}")
            logger.info(f"Successful documents: {report.successful_documents}")
            logger.info(f"Failed documents: {report.failed_documents}")
            logger.info(f"Duration: {report.duration_seconds:.2f} seconds")
            logger.info(f"Root page URL: {report.root_page_url}")
            
            if report.failed_files:
                logger.info("Failed files:")
                for filename, error in report.failed_files:
                    logger.info(f"  - {filename}: {error}")
            
            logger.info("=" * 60)
            
            return report
            
        except Exception as e:
            logger.error(f"Critical error during hierarchical migration: {e}", exc_info=True)
            raise

    def _setup_root_page(self) -> str:
        """Setup root page and return root database ID.
        
        Validates the root page, clears existing content (preserving title if configured),
        and creates the root embedded database for the folder hierarchy.
        
        Returns:
            Database ID of the created root database
            
        Raises:
            ValueError: If root page validation fails
            Exception: If database creation fails
        """
        logger.info(f"Setting up root page: {self.config.root_page_id}")
        
        # Validate root page access
        if not self.root_page_manager.validate_root_page():
            raise ValueError(f"Root page {self.config.root_page_id} is not accessible")
        
        # Get current title if we need to preserve it
        current_title = None
        if self.config.preserve_root_title:
            current_title = self.root_page_manager.get_page_title()
            logger.info(f"Preserving root page title: '{current_title}'")
        
        # Clear existing content
        logger.info("Clearing root page content")
        self.root_page_manager.clear_page_content()
        
        # Create root database
        logger.info("Creating root database")
        root_database_id = self.root_page_manager.create_root_database("Contents")
        
        logger.info(f"Root page setup complete. Database ID: {root_database_id}")
        return root_database_id

    def _process_folder_hierarchy(self, hierarchy: HierarchyTree, root_database_id: str, progress_tracker: HierarchicalProgressTracker) -> None:
        """Process folders in parent-first order.
        
        Creates folder pages with embedded databases for each folder in the hierarchy,
        ensuring parents are created before children. Also adds folder entries to
        parent databases for navigation.
        
        Args:
            hierarchy: HierarchyTree containing the folder structure
            root_database_id: Database ID of the root page database
            progress_tracker: HierarchicalProgressTracker for logging progress
            
        Raises:
            Exception: If critical folder creation fails
        """
        logger.info("Processing folder hierarchy in parent-first order")
        
        # Get folders in parent-first processing order
        folders = hierarchy.get_folder_processing_order()
        logger.info(f"Processing {len(folders)} folders")
        
        for folder_node in folders:
            try:
                # Log folder creation start
                progress_tracker.log_folder_creation_start(folder_node.path, folder_node.name)
                
                # Determine parent page ID
                parent_page_id = self._get_parent_page_id(folder_node, hierarchy)
                
                # Create folder page with embedded database
                folder_result = self.page_creator.create_folder_page(
                    folder_name=folder_node.name,
                    parent_page_id=parent_page_id
                )
                
                # Store page and database IDs in hierarchy for children to use
                folder_node.notion_page_id = folder_result.page_id
                folder_node.database_id = folder_result.database_id
                hierarchy.set_folder_database_id(folder_node.path, folder_result.database_id)
                
                # Log successful folder page creation
                progress_tracker.log_folder_page_created(folder_node.path, folder_node.name, folder_result.page_id)
                
                # Log successful database creation
                progress_tracker.log_database_created(folder_node.path, folder_node.name, folder_result.database_id)
                
                # Add folder entry to parent database (if not root level)
                if folder_node.parent_path is not None:
                    parent_database_id = self._get_parent_database_id(folder_node, hierarchy, root_database_id)
                    
                    if parent_database_id:
                        entry_id = self.entry_manager.add_folder_entry(
                            database_id=parent_database_id,
                            folder_name=folder_node.name,
                            folder_page_id=folder_result.page_id,
                            last_modified=folder_node.last_modified
                        )
                        
                        # Log database entry addition
                        parent_folder_path = folder_node.parent_path or "root"
                        progress_tracker.log_database_entry_added(parent_folder_path, folder_node.name, "Folder")
                        
                        logger.info(f"Added folder entry {entry_id} to parent database {parent_database_id}")
                    else:
                        logger.warning(f"Could not find parent database for folder: {folder_node.name}")
                
            except Exception as e:
                progress_tracker.log_folder_error(folder_node.path, folder_node.name, str(e))
                # Continue processing other folders even if one fails
                continue

    def _process_documents(self, hierarchy: HierarchyTree, progress_tracker: HierarchicalProgressTracker) -> None:
        """Process DOCX files and add to parent databases.
        
        Converts each DOCX file to Notion blocks, creates document pages,
        and adds database entries in the parent folder's database.
        
        Args:
            hierarchy: HierarchyTree containing the document nodes
            progress_tracker: HierarchicalProgressTracker for logging progress and errors
        """
        logger.info("Processing documents")
        
        # Get all document nodes
        documents = hierarchy.get_document_nodes()
        logger.info(f"Processing {len(documents)} documents")
        
        for doc_node in documents:
            try:
                # Log document processing start
                progress_tracker.log_document_processing_start(doc_node.name)
                
                # Convert DOCX to Markdown
                conversion_result = self.converter.convert(doc_node.path)
                
                if not conversion_result.success:
                    # Handle conversion error
                    error_action = self.error_handler.handle_conversion_error(
                        doc_node.path,
                        Exception(conversion_result.error_message)
                    )
                    
                    if error_action.action == "skip":
                        progress_tracker.log_document_error(doc_node.name, error_action.message)
                        continue
                
                # Transform Markdown to Notion blocks
                blocks = self.transformer.transform(conversion_result.markdown_content)
                
                # Determine parent page ID
                parent_page_id = self._get_parent_page_id(doc_node, hierarchy)
                
                # Create document page
                title = doc_node.name.rsplit('.', 1)[0] if '.' in doc_node.name else doc_node.name
                doc_page_id = self.page_creator.create_document_page(
                    title=title,
                    blocks=blocks,
                    parent_page_id=parent_page_id
                )
                
                # Add document entry to parent database
                parent_database_id = self._get_parent_database_id(doc_node, hierarchy, None)
                
                if parent_database_id:
                    entry_id = self.entry_manager.add_document_entry(
                        database_id=parent_database_id,
                        document_name=doc_node.name,
                        document_page_id=doc_page_id,
                        status="Processed",
                        last_modified=doc_node.last_modified
                    )
                    
                    # Log database entry addition
                    parent_folder_path = doc_node.parent_path or "root"
                    progress_tracker.log_database_entry_added(parent_folder_path, doc_node.name, "Document")
                    
                    logger.info(f"Added document entry {entry_id} to database {parent_database_id}")
                else:
                    logger.warning(f"Could not find parent database for document: {doc_node.name}")
                
                # Log success
                progress_tracker.log_document_success(doc_node.name, doc_page_id)
                
            except Exception as e:
                logger.error(f"Failed to process document {doc_node.name}: {e}")
                progress_tracker.log_document_error(doc_node.name, str(e))
                continue

    def _get_parent_page_id(self, node: FileNode, hierarchy: HierarchyTree) -> str:
        """Get the parent page ID for a node.
        
        For root-level nodes, returns the root page ID.
        For child nodes, returns the parent folder's page ID.
        
        Args:
            node: FileNode to get parent page ID for
            hierarchy: HierarchyTree for looking up parent nodes
            
        Returns:
            Page ID of the parent page
        """
        if node.parent_path is None:
            # Root level - use root page ID
            return self.config.root_page_id
        
        # Find parent node and get its page ID
        parent_tree_node = hierarchy.get_node(node.parent_path)
        if parent_tree_node and parent_tree_node.file_node.notion_page_id:
            return parent_tree_node.file_node.notion_page_id
        
        # Fallback to root page if parent not found
        logger.warning(f"Parent page not found for {node.name}, using root page")
        return self.config.root_page_id

    def _get_parent_database_id(
        self, 
        node: FileNode, 
        hierarchy: HierarchyTree, 
        root_database_id: str | None
    ) -> str | None:
        """Get the parent database ID for a node.
        
        For root-level nodes, returns the root database ID.
        For child nodes, returns the parent folder's database ID.
        
        Args:
            node: FileNode to get parent database ID for
            hierarchy: HierarchyTree for looking up parent databases
            root_database_id: Database ID of the root page (for root-level nodes)
            
        Returns:
            Database ID of the parent database, or None if not found
        """
        if node.parent_path is None:
            # Root level - use root database ID
            return root_database_id
        
        # Look up parent database ID in hierarchy
        return hierarchy.get_parent_database_id(node.path)

    def ensure_parent_exists(self, node: FileNode, hierarchy: HierarchyTree) -> str:
        """Ensure parent page exists, create if missing.
        
        Recursively creates missing parent pages to handle cases where
        the hierarchy processing was interrupted or failed partially.
        
        Args:
            node: FileNode whose parent needs to exist
            hierarchy: HierarchyTree for navigation
            
        Returns:
            Page ID of the parent page (existing or newly created)
            
        Raises:
            Exception: If parent creation fails
        """
        if node.parent_path is None:
            return self.config.root_page_id
        
        parent_tree_node = hierarchy.get_node(node.parent_path)
        if not parent_tree_node:
            logger.error(f"Parent tree node not found for path: {node.parent_path}")
            return self.config.root_page_id
        
        parent_node = parent_tree_node.file_node
        
        # If parent already has a page, return it
        if parent_node.notion_page_id:
            return parent_node.notion_page_id
        
        # Recursively ensure grandparent exists
        grandparent_page_id = self.ensure_parent_exists(parent_node, hierarchy)
        
        # Create the missing parent folder page
        logger.info(f"Creating missing parent folder: {parent_node.name}")
        folder_result = self.page_creator.create_folder_page(
            folder_name=parent_node.name,
            parent_page_id=grandparent_page_id
        )
        
        # Store the created page and database IDs
        parent_node.notion_page_id = folder_result.page_id
        parent_node.database_id = folder_result.database_id
        hierarchy.set_folder_database_id(parent_node.path, folder_result.database_id)
        
        logger.info(f"Created missing parent: {parent_node.name} (Page: {folder_result.page_id})")
        
        return folder_result.page_id