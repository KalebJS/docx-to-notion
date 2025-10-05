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
from .ai_markdown_optimizer import AiMarkdownOptimizer
from .langchain_client import LangChainClient
from .docx_to_pdf_converter import DocxToPdfConverter


logger = logging.getLogger(__name__)


class HierarchicalMigrationOrchestrator:
    """Orchestrates the complete hierarchical DOCX to Notion migration process.
    
    This class coordinates all components of the hierarchical migration pipeline
    using the database-as-storage model where all content (folders and documents)
    are stored as database rows that are also full pages:
    
    - Setting up root page and creating root inline database
    - Creating folder pages as database rows (each with its own inline database)
    - Converting DOCX files and creating document pages as database rows
    - Maintaining parent-child relationships through database hierarchy
    - Tracking progress externally (no status tracking in Notion)
    - Handling errors with atomic operations (no partial entries)
    """
    
    def __init__(
        self, 
        config: HierarchicalConfig, 
        progress_callback=None, 
        log_callback=None, 
        statistics_callback=None,
        ai_optimizer: AiMarkdownOptimizer | None = None
    ):
        """Initialize the hierarchical migration orchestrator with configuration.
        
        Creates instances of all service classes and initializes the Notion client.
        
        Args:
            config: HierarchicalConfig object with all migration settings
            progress_callback: Optional callback for progress updates (current, total, status)
            log_callback: Optional callback for log messages (message, level)
            statistics_callback: Optional callback for statistics updates (folders_current, folders_total, documents_current, documents_total, errors)
            ai_optimizer: Optional AiMarkdownOptimizer instance for AI-powered markdown optimization
        """
        self.config: HierarchicalConfig = config
        self.progress_callback = progress_callback
        self.log_callback = log_callback
        self.statistics_callback = statistics_callback
        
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
        
        # Initialize AI optimization if provided or create from config
        if ai_optimizer is not None:
            self.ai_optimizer: AiMarkdownOptimizer | None = ai_optimizer
            logger.info("Using provided AiMarkdownOptimizer instance")
        elif config.enable_ai_optimization:
            # Initialize AI optimization components
            logger.info("Initializing AI optimization components")
            
            # Ensure API key is present (should be validated by config.validate())
            if not config.openrouter_api_key:
                raise ValueError("OpenRouter API key is required when AI optimization is enabled")
            
            pdf_converter = DocxToPdfConverter()
            langchain_client = LangChainClient(
                api_key=config.openrouter_api_key,
                model=config.ai_model,
                timeout=config.ai_optimization_timeout
            )
            self.ai_optimizer = AiMarkdownOptimizer(
                langchain_client=langchain_client,
                pdf_converter=pdf_converter,
                enabled=True
            )
            logger.info(f"AI optimization enabled with model: {config.ai_model}")
        else:
            self.ai_optimizer = None
            logger.info("AI optimization disabled")
        
        # Initialize hierarchical-specific services
        self.root_page_manager: RootPageManager = RootPageManager(
            notion_client=self.notion_client,
            root_page_id=config.root_page_id,
            rate_limiter=self.rate_limiter
        )
        
        self.database_creator: EmbeddedDatabaseCreator = EmbeddedDatabaseCreator(
            notion_client=self.notion_client
        )
        
        self.entry_manager: DatabaseEntryManager = DatabaseEntryManager(
            notion_client=self.notion_client
        )
        
        self.page_creator: HierarchicalPageCreator = HierarchicalPageCreator(
            notion_client=self.notion_client,
            database_creator=self.database_creator,
            entry_manager=self.entry_manager,
            rate_limiter=self.rate_limiter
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
                log_callback=self.log_callback,
                statistics_callback=self.statistics_callback
            )
            
            # Step 5: Process folder hierarchy (parent-first)
            logger.info("Processing folder hierarchy")
            self._process_folder_hierarchy(hierarchy, root_database_id, progress_tracker)
            
            # Step 6: Process documents
            logger.info("Processing documents")
            self._process_documents(hierarchy, progress_tracker, root_database_id)
            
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
        root_database_id = self.root_page_manager.create_root_database(database_title="Contents")
        
        logger.info(f"Root page setup complete. Database ID: {root_database_id}")
        return root_database_id

    def _process_folder_hierarchy(self, hierarchy: HierarchyTree, root_database_id: str, progress_tracker: HierarchicalProgressTracker) -> None:
        """Process folders in parent-first order.
        
        Creates folder pages as database rows with embedded databases for each folder
        in the hierarchy, ensuring parents are created before children. Pages are
        created atomically - either the folder page is created successfully or it's
        not created at all. Failed folders are logged and skipped.
        
        Args:
            hierarchy: HierarchyTree containing the folder structure
            root_database_id: Database ID of the root page database
            progress_tracker: HierarchicalProgressTracker for logging progress
        """
        logger.info("Processing folder hierarchy in parent-first order")
        
        # Get folders in parent-first processing order
        folders = hierarchy.get_folder_processing_order()
        logger.info(f"Processing {len(folders)} folders")
        
        for folder_node in folders:
            try:
                # Log folder creation start
                progress_tracker.log_folder_creation_start(folder_node.path, folder_node.name)
                
                # Determine parent database ID
                parent_database_id = self._get_parent_database_id(folder_node, hierarchy, root_database_id)
                
                if not parent_database_id:
                    error_msg = "Parent database not found - folder page not created"
                    logger.warning(f"Could not find parent database for folder: {folder_node.name} - {error_msg}")
                    progress_tracker.log_folder_error(folder_node.path, folder_node.name, error_msg)
                    continue
                
                # Create folder as database row with embedded database
                folder_result = self.page_creator.create_folder_in_database(
                    database_id=parent_database_id,
                    folder_name=folder_node.name
                )
                
                # Store page and database IDs in hierarchy for children to use
                folder_node.notion_page_id = folder_result.page_id
                folder_node.database_id = folder_result.database_id
                hierarchy.set_folder_database_id(folder_node.path, folder_result.database_id)
                
                # Log successful folder page creation (includes inline database)
                progress_tracker.log_folder_page_created(folder_node.path, folder_node.name, folder_result.page_id)
                
            except Exception as e:
                error_msg = f"{str(e)} - Folder page not created"
                logger.error(f"Failed to create folder {folder_node.name}: {error_msg}")
                progress_tracker.log_folder_error(folder_node.path, folder_node.name, error_msg)
                # Continue processing other folders - no partial state to clean up
                continue

    def _process_documents(self, hierarchy: HierarchyTree, progress_tracker: HierarchicalProgressTracker, root_database_id: str) -> None:
        """Process DOCX files and create as database rows.
        
        Converts each DOCX file to Notion blocks and creates document pages
        as database rows in the parent folder's database. Failed conversions
        do not create database rows - pages are created atomically. Either the
        document page is created successfully or it's not created at all.
        
        Args:
            hierarchy: HierarchyTree containing the document nodes
            progress_tracker: HierarchicalProgressTracker for logging progress and errors
            root_database_id: Database ID of the root page (for root-level documents)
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
                    # Handle conversion error - don't create database row
                    error_action = self.error_handler.handle_conversion_error(
                        doc_node.path,
                        Exception(conversion_result.error_message)
                    )
                    
                    if error_action.action == "skip":
                        logger.error(f"Conversion failed for {doc_node.name}: {error_action.message} - No database row created")
                        progress_tracker.log_document_error(doc_node.name, f"{error_action.message} - No database row created")
                        continue
                
                # AI optimization step (if enabled)
                markdown_content = conversion_result.markdown_content
                if self.ai_optimizer:
                    logger.info(f"Starting AI optimization for {doc_node.name}")
                    progress_tracker.log_ai_optimization_start(doc_node.name)
                    
                    # Store original markdown to detect if optimization succeeded
                    original_markdown = markdown_content
                    
                    # Create a progress callback that forwards to log_callback
                    def ai_progress_callback(message: str):
                        if self.log_callback:
                            self.log_callback(message, "INFO")
                    
                    # Optimize markdown with AI
                    markdown_content = self.ai_optimizer.optimize(
                        markdown_content=markdown_content,
                        docx_path=doc_node.path,
                        progress_callback=ai_progress_callback
                    )
                    
                    # Check if optimization succeeded or fell back
                    if markdown_content != original_markdown:
                        logger.info(f"AI optimization successful for {doc_node.name}")
                        progress_tracker.log_ai_optimization_success(doc_node.name)
                    else:
                        logger.warning(f"AI optimization fell back to original markdown for {doc_node.name}")
                        progress_tracker.log_ai_optimization_fallback(doc_node.name, "Optimization returned original markdown")
                
                # Transform Markdown to Notion blocks
                blocks = self.transformer.transform(markdown_content)
                
                # Determine parent database ID
                parent_database_id = self._get_parent_database_id(doc_node, hierarchy, root_database_id)
                
                if not parent_database_id:
                    error_msg = "Parent database not found - document page not created"
                    logger.warning(f"Could not find parent database for document: {doc_node.name} - {error_msg}")
                    progress_tracker.log_document_error(doc_node.name, error_msg)
                    continue
                
                # Create document as database row with content blocks
                doc_page_id = self.page_creator.create_document_in_database(
                    database_id=parent_database_id,
                    document_name=doc_node.name,
                    blocks=blocks
                )
                
                # Store page ID
                doc_node.notion_page_id = doc_page_id
                
                # Log success
                logger.info(f"Created document page {doc_page_id} for {doc_node.name}")
                progress_tracker.log_document_success(doc_node.name, doc_page_id)
                
            except Exception as e:
                # Failed conversions don't create database rows - no partial state
                error_msg = f"{str(e)} - No database row created"
                logger.error(f"Failed to process document {doc_node.name}: {error_msg}", exc_info=True)
                progress_tracker.log_document_error(doc_node.name, error_msg)
                continue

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
        parent_db_id = hierarchy.get_parent_database_id(node.path)
        
        if not parent_db_id:
            # Try to get it from the parent node directly
            parent_tree_node = hierarchy.get_node(node.parent_path)
            if parent_tree_node and parent_tree_node.file_node.database_id:
                return parent_tree_node.file_node.database_id
        
        return parent_db_id

    def ensure_parent_exists(self, node: FileNode, hierarchy: HierarchyTree, root_database_id: str) -> str:
        """Ensure parent database exists, create if missing.
        
        Recursively creates missing parent folders to handle cases where
        the hierarchy processing was interrupted. Pages are created atomically
        as database rows - either the folder page is created successfully or
        it's not created at all.
        
        Args:
            node: FileNode whose parent needs to exist
            hierarchy: HierarchyTree for navigation
            root_database_id: Database ID of the root page
            
        Returns:
            Database ID of the parent database (existing or newly created)
            
        Raises:
            Exception: If parent creation fails
        """
        if node.parent_path is None:
            return root_database_id
        
        parent_tree_node = hierarchy.get_node(node.parent_path)
        if not parent_tree_node:
            logger.error(f"Parent tree node not found for path: {node.parent_path}")
            return root_database_id
        
        parent_node = parent_tree_node.file_node
        
        # If parent already has a database, return it
        if parent_node.database_id:
            return parent_node.database_id
        
        # Recursively ensure grandparent exists
        grandparent_database_id = self.ensure_parent_exists(parent_node, hierarchy, root_database_id)
        
        # Create the missing parent folder as database row
        logger.info(f"Creating missing parent folder: {parent_node.name}")
        folder_result = self.page_creator.create_folder_in_database(
            database_id=grandparent_database_id,
            folder_name=parent_node.name
        )
        
        # Store the created page and database IDs
        parent_node.notion_page_id = folder_result.page_id
        parent_node.database_id = folder_result.database_id
        hierarchy.set_folder_database_id(parent_node.path, folder_result.database_id)
        
        logger.info(f"Created missing parent: {parent_node.name} (Database: {folder_result.database_id})")
        
        return folder_result.database_id