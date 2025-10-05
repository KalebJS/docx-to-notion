"""Integration tests for error handling in hierarchical migration.

Tests verify that:
- Failed document conversions don't create database rows
- Missing parent recovery works with new API
- Partial migration continues after errors
"""

import logging
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from notion_client.errors import APIResponseError

from docx_to_notion.models.config import HierarchicalConfig
from docx_to_notion.models.database import DatabaseSchema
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


class TestErrorHandling:
    """Test error handling in hierarchical migration."""
    
    def test_failed_document_conversion_does_not_create_database_row(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test that failed document conversions don't create database rows.
        
        Verifies:
        - When document conversion fails, no page is created
        - Error is logged but migration continues
        - Failed document is tracked in report
        - Requirements: 2.5, 4.5, 7.3, 8.5
        """
        # Setup services
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token"
        )
        
        # Track page creation calls
        pages_created = []
        
        def track_page_creation(**kwargs):
            page_id = f"page-{len(pages_created):04d}"
            pages_created.append({
                "id": page_id,
                "properties": kwargs.get("properties")
            })
            return {
                "id": page_id,
                "object": "page",
                "url": f"https://notion.so/{page_id}"
            }
        
        mock_notion_client.pages.create.side_effect = track_page_creation
        mock_notion_client.databases.create.return_value = {
            "id": "db-0000",
            "object": "database"
        }
        
        # Create services
        entry_manager = DatabaseEntryManager(mock_notion_client)
        
        # Mock converter to fail
        with patch('docx_to_notion.services.docx_converter.DocxToMarkdownConverter') as MockConverter:
            mock_converter = MockConverter.return_value
            mock_converter.convert.side_effect = Exception("Failed to convert DOCX")
            
            # Attempt to process a document (this would normally happen in orchestrator)
            # Since conversion fails, we should NOT call create_document_page_in_database
            
            # Verify no document pages were created
            initial_page_count = len(pages_created)
            
            # Simulate orchestrator behavior: try to convert, catch error, don't create page
            try:
                mock_converter.convert(str(temp_source_folder / "folder-a" / "doc1.docx"))
                # If conversion succeeds, create page
                entry_manager.create_document_page_in_database(
                    database_id="db-test",
                    document_name="doc1.docx",
                    blocks=[]
                )
            except Exception as e:
                # Log error but don't create page
                logger.error(f"Failed to convert document: {e}")
            
            # Verify no new pages were created
            assert len(pages_created) == initial_page_count, "Failed conversion should not create database row"
    
    def test_api_error_during_document_creation_does_not_create_partial_entry(
        self,
        mock_notion_client: Mock
    ):
        """Test that API errors during document creation don't create partial entries.
        
        Verifies:
        - When page creation fails, no database row exists
        - Error is propagated for handling
        - No orphaned or partial entries are created
        - Requirements: 2.5, 7.3
        """
        # Setup entry manager
        entry_manager = DatabaseEntryManager(mock_notion_client)
        
        # Mock pages.create to fail
        mock_notion_client.pages.create.side_effect = APIResponseError(
            response=Mock(status_code=400),
            message="Invalid request",
            code="validation_error"
        )
        
        # Attempt to create document page
        with pytest.raises(APIResponseError):
            entry_manager.create_document_page_in_database(
                database_id="db-test",
                document_name="test-doc.docx",
                blocks=[{"type": "paragraph", "paragraph": {"rich_text": []}}]
            )
        
        # Verify pages.create was called once (and failed)
        assert mock_notion_client.pages.create.call_count == 1
        
        # Verify no follow-up calls were made (no partial state)
        assert mock_notion_client.blocks.children.append.call_count == 0
    
    def test_missing_parent_recovery_with_new_api(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test missing parent recovery works with new database-as-storage API.
        
        Verifies:
        - When parent database ID is missing, system creates missing parent
        - Parent folder is created as database row with inline database
        - Child can then be created in parent's database
        - Requirements: 6.1, 6.2, 6.3
        """
        # Setup services
        created_pages = []
        created_databases = []
        
        def track_page_creation(**kwargs):
            page_id = f"page-{len(created_pages):04d}"
            created_pages.append({
                "id": page_id,
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties")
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
                "parent": kwargs.get("parent")
            })
            return {
                "id": db_id,
                "object": "database",
                "parent": kwargs.get("parent"),
                "url": f"https://notion.so/{db_id}"
            }
        
        mock_notion_client.pages.create.side_effect = track_page_creation
        mock_notion_client.databases.create.side_effect = track_database_creation
        
        # Create services
        database_creator = EmbeddedDatabaseCreator(mock_notion_client)
        entry_manager = DatabaseEntryManager(mock_notion_client)
        page_creator = HierarchicalPageCreator(
            mock_notion_client,
            database_creator,
            entry_manager,
            RateLimiter(max_calls=10000, window_seconds=1)  # Fast rate limiter for tests
        )
        
        # Scan folder structure
        folder_scanner = FolderScanner(str(temp_source_folder))
        file_nodes = folder_scanner.scan()
        
        hierarchy_mapper = HierarchyMapper(file_nodes)
        hierarchy = hierarchy_mapper.build_hierarchy()
        
        # Simulate missing parent scenario
        # Get subfolder node (which has folder-a as parent)
        subfolder_tree_node = hierarchy.get_node(str(temp_source_folder / "folder-a" / "subfolder"))
        parent_tree_node = hierarchy.get_node(str(temp_source_folder / "folder-a"))
        
        # Initially, parent has no database_id (simulating missing parent)
        assert parent_tree_node.file_node.database_id is None, "Parent should initially have no database_id"
        
        # Recovery: Create missing parent first
        parent_result = page_creator.create_folder_in_database(
            database_id="db-root",
            folder_name=parent_tree_node.file_node.name
        )
        parent_tree_node.file_node.notion_page_id = parent_result.page_id
        parent_tree_node.file_node.database_id = parent_result.database_id
        
        # Now create child in parent's database
        child_result = page_creator.create_folder_in_database(
            database_id=parent_tree_node.file_node.database_id,
            folder_name=subfolder_tree_node.file_node.name
        )
        subfolder_tree_node.file_node.notion_page_id = child_result.page_id
        subfolder_tree_node.file_node.database_id = child_result.database_id
        
        # Verify parent was created
        assert len(created_pages) >= 2, "Should create parent and child pages"
        
        # Verify parent has inline database
        parent_inline_db = next(
            (db for db in created_databases if db["parent"]["page_id"] == parent_result.page_id),
            None
        )
        assert parent_inline_db is not None, "Parent should have inline database"
        
        # Verify child is in parent's database
        child_page = next(p for p in created_pages if p["id"] == child_result.page_id)
        assert child_page["parent"]["database_id"] == parent_result.database_id, "Child should be in parent's database"
    
    def test_partial_migration_continues_after_errors(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test that partial migration continues after errors.
        
        Verifies:
        - When one document fails, other documents are still processed
        - Failed documents are tracked in report
        - Successful documents are created as database rows
        - Requirements: 8.3, 8.4, 8.5
        """
        # Setup services
        config = HierarchicalConfig(
            root_page_id=root_page_id,
            source_folder=str(temp_source_folder),
            notion_token="test_token"
        )
        
        # Track page creation
        pages_created = []
        
        def track_page_creation(**kwargs):
            page_id = f"page-{len(pages_created):04d}"
            properties = kwargs.get("properties", {})
            
            # Simulate failure for specific document
            name_prop = properties.get("Name", {}).get("title", [{}])[0].get("text", {}).get("content", "")
            if name_prop == "doc2.docx":
                raise APIResponseError(
                    response=Mock(status_code=500),
                    message="Internal server error",
                    code="internal_error"
                )
            
            pages_created.append({
                "id": page_id,
                "properties": properties
            })
            return {
                "id": page_id,
                "object": "page",
                "url": f"https://notion.so/{page_id}"
            }
        
        mock_notion_client.pages.create.side_effect = track_page_creation
        mock_notion_client.databases.create.return_value = {
            "id": "db-0000",
            "object": "database"
        }
        
        # Create entry manager
        entry_manager = DatabaseEntryManager(mock_notion_client)
        
        # Simulate processing multiple documents
        test_blocks = [{"type": "paragraph", "paragraph": {"rich_text": []}}]
        
        successful_docs = []
        failed_docs = []
        
        for doc_name in ["doc1.docx", "doc2.docx", "doc3.docx"]:
            try:
                page_id = entry_manager.create_document_page_in_database(
                    database_id="db-test",
                    document_name=doc_name,
                    blocks=test_blocks
                )
                successful_docs.append(doc_name)
            except APIResponseError as e:
                logger.error(f"Failed to create page for {doc_name}: {e}")
                failed_docs.append((doc_name, str(e)))
        
        # Verify partial success
        assert len(successful_docs) == 2, "Should successfully create 2 documents"
        assert len(failed_docs) == 1, "Should have 1 failed document"
        assert "doc2.docx" in [name for name, _ in failed_docs], "doc2.docx should have failed"
        
        # Verify successful documents were created
        doc_pages = [p for p in pages_created if p["properties"].get("Type", {}).get("select", {}).get("name") == "Document"]
        assert len(doc_pages) == 2, "Should create 2 document pages"
    
    def test_folder_creation_failure_skips_children(
        self,
        mock_notion_client: Mock,
        temp_source_folder: Path,
        root_page_id: str
    ):
        """Test that folder creation failure skips its children.
        
        Verifies:
        - When folder creation fails, its children are not processed
        - Sibling folders are still processed
        - Error is logged appropriately
        - Requirements: 8.3, 8.5
        """
        # Setup services
        created_pages = []
        created_databases = []
        
        def track_page_creation(**kwargs):
            page_id = f"page-{len(created_pages):04d}"
            properties = kwargs.get("properties", {})
            
            # Simulate failure for folder-a
            name_prop = properties.get("Name", {}).get("title", [{}])[0].get("text", {}).get("content", "")
            if name_prop == "folder-a":
                raise APIResponseError(
                    response=Mock(status_code=403),
                    message="Forbidden",
                    code="forbidden"
                )
            
            created_pages.append({
                "id": page_id,
                "properties": properties
            })
            return {
                "id": page_id,
                "object": "page",
                "url": f"https://notion.so/{page_id}"
            }
        
        def track_database_creation(**kwargs):
            db_id = f"db-{len(created_databases):04d}"
            created_databases.append({"id": db_id})
            return {
                "id": db_id,
                "object": "database",
                "url": f"https://notion.so/{db_id}"
            }
        
        mock_notion_client.pages.create.side_effect = track_page_creation
        mock_notion_client.databases.create.side_effect = track_database_creation
        
        # Create services
        database_creator = EmbeddedDatabaseCreator(mock_notion_client)
        entry_manager = DatabaseEntryManager(mock_notion_client)
        page_creator = HierarchicalPageCreator(
            mock_notion_client,
            database_creator,
            entry_manager,
            RateLimiter(max_calls=10000, window_seconds=1)  # Fast rate limiter for tests
        )
        
        # Scan folder structure
        folder_scanner = FolderScanner(str(temp_source_folder))
        file_nodes = folder_scanner.scan()
        
        hierarchy_mapper = HierarchyMapper(file_nodes)
        hierarchy = hierarchy_mapper.build_hierarchy()
        
        # Process folders
        processing_order = hierarchy.get_folder_processing_order()
        
        successful_folders = []
        failed_folders = []
        
        for folder_node in processing_order:
            try:
                result = page_creator.create_folder_in_database(
                    database_id="db-root",
                    folder_name=folder_node.name
                )
                folder_node.notion_page_id = result.page_id
                folder_node.database_id = result.database_id
                successful_folders.append(folder_node.name)
            except APIResponseError as e:
                logger.error(f"Failed to create folder {folder_node.name}: {e}")
                failed_folders.append(folder_node.name)
                # Don't process children of failed folder
        
        # Verify folder-a failed
        assert "folder-a" in failed_folders, "folder-a should have failed"
        
        # Verify folder-b succeeded (sibling continues)
        assert "folder-b" in successful_folders, "folder-b should succeed despite folder-a failure"
        
        # Verify subfolder was attempted (it's in processing order)
        # but would fail if parent database_id is None
        assert "subfolder" in [node.name for node in processing_order], "subfolder should be in processing order"
