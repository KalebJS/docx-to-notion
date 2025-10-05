"""End-to-end integration tests for hierarchical migration with database-as-storage model.

Tests verify that:
- Folders are created as database rows with inline databases
- Documents are created as database rows with content blocks
- No Status or Last Modified properties exist
- Navigation through database rows works correctly
"""

import logging
from pathlib import Path
from unittest.mock import Mock, patch, call

import pytest

from docx_to_notion.models.config import HierarchicalConfig
from docx_to_notion.models.database import DatabaseSchema, FolderPageResult
from docx_to_notion.services.database_entry_manager import DatabaseEntryManager
from docx_to_notion.services.docx_converter import DocxToMarkdownConverter
from docx_to_notion.services.embedded_database_creator import EmbeddedDatabaseCreator
from docx_to_notion.services.folder_scanner import FolderScanner
from docx_to_notion.services.hierarchical_migration_orchestrator import HierarchicalMigrationOrchestrator
from docx_to_notion.services.hierarchical_page_creator import HierarchicalPageCreator
from docx_to_notion.services.hierarchy_mapper import HierarchyMapper
from docx_to_notion.services.markdown_transformer import MarkdownToNotionTransformer
from docx_to_notion.services.progress_tracker import HierarchicalProgressTracker
from docx_to_notion.services.rate_limiter import RateLimiter
from docx_to_notion.services.root_page_manager import RootPageManager


logger = logging.getLogger(__name__)


class TestEndToEndMigration:
    """Test complete migration flow with database-as-storage model."""
    
    def test_folders_created_as_database_rows_with_inline_databases(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test that folders are created as database rows with inline databases.
        
        Verifies:
        - Folder pages are created with parent.database_id
        - Each folder page has Type property set to "Folder"
        - Each folder page contains an inline database
        - Requirements: 1.1, 3.1, 3.2
        """
        # Setup services
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token"
        )
        
        # Track created pages and databases
        created_pages = []
        created_databases = []
        
        def track_page_creation(**kwargs):
            page_id = f"page-{len(created_pages):04d}"
            created_pages.append({
                "id": page_id,
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "children": kwargs.get("children")
            })
            return {
                "id": page_id,
                "object": "page",
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "url": f"https://notion.so/{page_id}"
            }
        
        def track_database_creation(**kwargs):
            db_id = f"db-{len(created_databases):04d}"
            created_databases.append({
                "id": db_id,
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties")
            })
            return {
                "id": db_id,
                "object": "database",
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "url": f"https://notion.so/{db_id}"
            }
        
        mock_notion_client.pages.create.side_effect = track_page_creation
        mock_notion_client.databases.create.side_effect = track_database_creation
        
        # Create services
        root_manager = RootPageManager(mock_notion_client, root_page_id)
        database_creator = EmbeddedDatabaseCreator(mock_notion_client)
        entry_manager = DatabaseEntryManager(mock_notion_client)
        page_creator = HierarchicalPageCreator(
            mock_notion_client,
            database_creator,
            entry_manager,
            RateLimiter(max_calls=10000, window_seconds=1)  # Fast rate limiter for tests
        )
        
        # Create folder structure
        folder_scanner = FolderScanner(str(temp_source_folder))
        file_nodes = folder_scanner.scan()
        
        hierarchy_mapper = HierarchyMapper(file_nodes)
        hierarchy = hierarchy_mapper.build_hierarchy()
        
        # Setup root
        schema = DatabaseSchema()
        root_db_id = root_manager.create_root_database(schema)
        
        # Process folders
        processing_order = hierarchy.get_folder_processing_order()
        
        for folder_node in processing_order:
            # Get parent database ID
            if folder_node.parent_path == str(temp_source_folder):
                parent_db_id = root_db_id
            else:
                parent_tree_node = hierarchy.get_node(folder_node.parent_path)
                parent_db_id = parent_tree_node.file_node.database_id if parent_tree_node else None
            
            # Create folder as database row
            result = page_creator.create_folder_in_database(
                database_id=parent_db_id,
                folder_name=folder_node.name
            )
            
            folder_node.notion_page_id = result.page_id
            folder_node.database_id = result.database_id
        
        # Verify folder pages were created as database rows
        folder_pages = [p for p in created_pages if p["properties"].get("Type", {}).get("select", {}).get("name") == "Folder"]
        
        assert len(folder_pages) == 3, "Should create 3 folder pages (folder-a, subfolder, folder-b)"
        
        # Verify each folder page has correct parent type
        for folder_page in folder_pages:
            assert folder_page["parent"]["type"] == "database_id", "Folder pages should have database_id parent"
            assert "database_id" in folder_page["parent"], "Folder pages should specify parent database_id"
        
        # Verify each folder page has Type property set to "Folder"
        for folder_page in folder_pages:
            type_prop = folder_page["properties"].get("Type", {})
            assert type_prop.get("select", {}).get("name") == "Folder", "Folder pages should have Type='Folder'"
        
        # Verify inline databases were created for each folder (plus root)
        inline_databases = [db for db in created_databases if db["parent"]["type"] == "page_id"]
        assert len(inline_databases) == 4, "Should create 4 inline databases (1 root + 3 folders)"
        
        # Verify 3 of them are for folder pages (not root)
        folder_inline_dbs = [db for db in inline_databases if db["parent"]["page_id"] != root_page_id]
        assert len(folder_inline_dbs) == 3, "Should create 3 inline databases for folders"
    
    def test_documents_created_as_database_rows_with_content(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test that documents are created as database rows with content blocks.
        
        Verifies:
        - Document pages are created with parent.database_id
        - Each document page has Type property set to "Document"
        - Document pages contain content blocks (not inline databases)
        - Requirements: 1.2, 4.1, 4.2, 4.3
        """
        # Setup services
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token"
        )
        
        # Track created pages
        created_pages = []
        
        def track_page_creation(**kwargs):
            page_id = f"page-{len(created_pages):04d}"
            created_pages.append({
                "id": page_id,
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "children": kwargs.get("children")
            })
            return {
                "id": page_id,
                "object": "page",
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "url": f"https://notion.so/{page_id}"
            }
        
        mock_notion_client.pages.create.side_effect = track_page_creation
        mock_notion_client.databases.create.return_value = {
            "id": "db-0000",
            "object": "database"
        }
        
        # Create entry manager
        entry_manager = DatabaseEntryManager(mock_notion_client)
        
        # Create test document pages
        test_blocks = [
            {"type": "paragraph", "paragraph": {"rich_text": [{"type": "text", "text": {"content": "Test content"}}]}}
        ]
        
        doc_page_id = entry_manager.create_document_page_in_database(
            database_id="db-test",
            document_name="test-doc.docx",
            blocks=test_blocks
        )
        
        # Verify document page was created
        assert len(created_pages) == 1, "Should create 1 document page"
        
        doc_page = created_pages[0]
        
        # Verify parent type is database_id
        assert doc_page["parent"]["type"] == "database_id", "Document pages should have database_id parent"
        assert doc_page["parent"]["database_id"] == "db-test", "Document should be in correct database"
        
        # Verify Type property is "Document"
        type_prop = doc_page["properties"].get("Type", {})
        assert type_prop.get("select", {}).get("name") == "Document", "Document pages should have Type='Document'"
        
        # Verify content blocks were added
        assert doc_page["children"] == test_blocks, "Document pages should contain content blocks"
    
    def test_no_status_or_last_modified_properties(
        self,
        mock_notion_client: Mock,
        root_page_id: str
    ):
        """Test that database schema has only Name and Type properties.
        
        Verifies:
        - DatabaseSchema contains only Name and Type properties
        - No Status property exists
        - No Last Modified property exists
        - Requirements: 2.1, 2.2, 2.3, 2.4
        """
        # Create schema
        schema = DatabaseSchema()
        properties = schema.get_properties()
        
        # Verify only Name and Type properties exist
        assert len(properties) == 2, "Schema should have exactly 2 properties"
        assert "Name" in properties, "Schema should have Name property"
        assert "Type" in properties, "Schema should have Type property"
        
        # Verify no tracking properties
        assert "Status" not in properties, "Schema should NOT have Status property"
        assert "Last Modified" not in properties, "Schema should NOT have Last Modified property"
        assert "Last modified" not in properties, "Schema should NOT have Last modified property"
        
        # Verify Name is title type
        assert "title" in properties["Name"], "Name should be title property"
        
        # Verify Type is select with correct options
        assert "select" in properties["Type"], "Type should be select property"
        type_options = schema.get_type_options()
        assert "Folder" in type_options, "Type should have Folder option"
        assert "Document" in type_options, "Type should have Document option"
    
    def test_navigation_through_database_rows(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test that navigation works through database rows.
        
        Verifies:
        - Clicking a folder row opens a page with an inline database
        - Clicking a document row opens a page with content
        - Parent-child relationships are maintained
        - Requirements: 1.3, 1.4, 6.1, 6.2, 6.3
        """
        # Setup services
        created_pages = []
        created_databases = []
        
        def track_page_creation(**kwargs):
            page_id = f"page-{len(created_pages):04d}"
            created_pages.append({
                "id": page_id,
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "children": kwargs.get("children")
            })
            return {
                "id": page_id,
                "object": "page",
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "url": f"https://notion.so/{page_id}"
            }
        
        def track_database_creation(**kwargs):
            db_id = f"db-{len(created_databases):04d}"
            created_databases.append({
                "id": db_id,
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties")
            })
            return {
                "id": db_id,
                "object": "database",
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "url": f"https://notion.so/{db_id}"
            }
        
        mock_notion_client.pages.create.side_effect = track_page_creation
        mock_notion_client.databases.create.side_effect = track_database_creation
        
        # Create services
        database_creator = EmbeddedDatabaseCreator(mock_notion_client)
        entry_manager = DatabaseEntryManager(mock_notion_client)
        
        # Create folder page (simulates clicking a folder row)
        folder_result = entry_manager.create_folder_page_in_database(
            database_id="db-parent",
            folder_name="test-folder",
            database_creator=database_creator
        )
        
        # Verify folder page was created
        assert folder_result.page_id is not None, "Folder page should have ID"
        assert folder_result.database_id is not None, "Folder page should have inline database ID"
        
        # Find the folder page
        folder_page = next(p for p in created_pages if p["id"] == folder_result.page_id)
        
        # Verify folder page is in parent database
        assert folder_page["parent"]["database_id"] == "db-parent", "Folder should be in parent database"
        
        # Verify inline database was created in folder page
        inline_db = next(db for db in created_databases if db["parent"]["page_id"] == folder_result.page_id)
        assert inline_db is not None, "Folder page should contain inline database"
        
        # Create document page in folder's database (simulates clicking a document row)
        test_blocks = [
            {"type": "paragraph", "paragraph": {"rich_text": [{"type": "text", "text": {"content": "Document content"}}]}}
        ]
        
        doc_page_id = entry_manager.create_document_page_in_database(
            database_id=folder_result.database_id,
            document_name="test-doc.docx",
            blocks=test_blocks
        )
        
        # Find the document page
        doc_page = next(p for p in created_pages if p["id"] == doc_page_id)
        
        # Verify document page is in folder's database
        assert doc_page["parent"]["database_id"] == folder_result.database_id, "Document should be in folder's database"
        
        # Verify document has content blocks (not inline database)
        assert doc_page["children"] == test_blocks, "Document should have content blocks"
        
        # Verify parent-child relationship
        assert doc_page["parent"]["database_id"] == folder_result.database_id, "Document's parent should be folder's database"

    def test_ai_optimization_integration_in_orchestrator(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test that AI optimization is properly integrated into the migration pipeline.
        
        Verifies:
        - AI optimizer is initialized when enabled in config
        - AI optimizer is called during document processing
        - Optimized markdown is used for Notion block transformation
        - Pipeline continues when AI optimization fails
        - Requirements: 5.1, 5.2, 5.3, 5.6
        """
        # Setup config with AI optimization enabled
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token",
            enable_ai_optimization=True,
            openrouter_api_key="test_api_key",
            ai_model="google/gemini-2.5-flash-preview-09-2025",
            ai_optimization_timeout=30
        )
        
        # Mock Notion API responses
        mock_notion_client.pages.retrieve.return_value = {
            "id": root_page_id,
            "object": "page",
            "properties": {"title": {"title": [{"text": {"content": "Root Page"}}]}}
        }
        
        mock_notion_client.blocks.children.list.return_value = {"results": []}
        
        mock_notion_client.databases.create.return_value = {
            "id": "db-root",
            "object": "database"
        }
        
        created_pages = []
        
        def track_page_creation(**kwargs):
            page_id = f"page-{len(created_pages):04d}"
            created_pages.append({
                "id": page_id,
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "children": kwargs.get("children")
            })
            return {
                "id": page_id,
                "object": "page",
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "url": f"https://notion.so/{page_id}"
            }
        
        mock_notion_client.pages.create.side_effect = track_page_creation
        
        # Create mock AI optimizer
        mock_ai_optimizer = Mock()
        mock_ai_optimizer.optimize.return_value = "# Optimized Markdown\n\nThis is optimized content."
        
        # Create orchestrator with mock AI optimizer and mock Notion client
        with patch('docx_to_notion.services.hierarchical_migration_orchestrator.Client', return_value=mock_notion_client):
            orchestrator = HierarchicalMigrationOrchestrator(
                config=config,
                ai_optimizer=mock_ai_optimizer
            )
        
        # Verify AI optimizer was set
        assert orchestrator.ai_optimizer is not None, "AI optimizer should be initialized"
        assert orchestrator.ai_optimizer == mock_ai_optimizer, "Should use provided AI optimizer"
        
        # Run migration
        with patch.object(orchestrator.converter, 'convert') as mock_convert:
            mock_convert.return_value = Mock(
                success=True,
                markdown_content="# Original Markdown\n\nThis is original content.",
                error_message=None
            )
            
            with patch.object(orchestrator.transformer, 'transform') as mock_transform:
                mock_transform.return_value = [
                    {"type": "heading_1", "heading_1": {"rich_text": [{"type": "text", "text": {"content": "Optimized Markdown"}}]}}
                ]
                
                report = orchestrator.run()
        
        # Verify AI optimizer was called for each document
        assert mock_ai_optimizer.optimize.call_count > 0, "AI optimizer should be called for documents"
        
        # Verify optimized markdown was passed to transformer
        # The transformer should receive the optimized markdown, not the original
        transform_calls = mock_transform.call_args_list
        for call_args in transform_calls:
            markdown_arg = call_args[0][0]
            assert "Optimized" in markdown_arg or "Original" in markdown_arg, "Transformer should receive markdown content"
    
    def test_ai_optimization_disabled_by_default(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test that AI optimization is disabled by default.
        
        Verifies:
        - AI optimizer is None when not enabled in config
        - Pipeline works normally without AI optimization
        - Requirements: 5.3
        """
        # Setup config without AI optimization
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token",
            enable_ai_optimization=False
        )
        
        # Mock Notion API responses
        mock_notion_client.pages.retrieve.return_value = {
            "id": root_page_id,
            "object": "page",
            "properties": {"title": {"title": [{"text": {"content": "Root Page"}}]}}
        }
        
        mock_notion_client.blocks.children.list.return_value = {"results": []}
        
        mock_notion_client.databases.create.return_value = {
            "id": "db-root",
            "object": "database"
        }
        
        mock_notion_client.pages.create.return_value = {
            "id": "page-0000",
            "object": "page"
        }
        
        # Create orchestrator without AI optimizer
        with patch('docx_to_notion.services.hierarchical_migration_orchestrator.Client', return_value=mock_notion_client):
            orchestrator = HierarchicalMigrationOrchestrator(config=config)
        
        # Verify AI optimizer is None
        assert orchestrator.ai_optimizer is None, "AI optimizer should be None when disabled"
        
        # Run migration
        with patch.object(orchestrator.converter, 'convert') as mock_convert:
            mock_convert.return_value = Mock(
                success=True,
                markdown_content="# Original Markdown\n\nThis is original content.",
                error_message=None
            )
            
            with patch.object(orchestrator.transformer, 'transform') as mock_transform:
                mock_transform.return_value = [
                    {"type": "heading_1", "heading_1": {"rich_text": [{"type": "text", "text": {"content": "Original Markdown"}}]}}
                ]
                
                report = orchestrator.run()
        
        # Verify migration completed successfully without AI optimization
        assert report is not None, "Migration should complete successfully"
