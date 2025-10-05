"""Pytest configuration and shared fixtures for integration tests."""

import os
import tempfile
from pathlib import Path
from typing import Generator
from unittest.mock import Mock

import pytest
from notion_client import Client


@pytest.fixture
def temp_source_folder() -> Generator[Path, None, None]:
    """Create a temporary folder structure with test DOCX files.
    
    Structure:
        test_documents/
        ├── folder-a/
        │   ├── doc1.docx
        │   └── subfolder/
        │       └── doc2.docx
        └── folder-b/
            └── doc3.docx
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        base = Path(tmpdir) / "test_documents"
        base.mkdir()
        
        # Create folder-a with doc1.docx and subfolder
        folder_a = base / "folder-a"
        folder_a.mkdir()
        (folder_a / "doc1.docx").write_bytes(b"PK\x03\x04")  # Minimal DOCX signature
        
        subfolder = folder_a / "subfolder"
        subfolder.mkdir()
        (subfolder / "doc2.docx").write_bytes(b"PK\x03\x04")
        
        # Create folder-b with doc3.docx
        folder_b = base / "folder-b"
        folder_b.mkdir()
        (folder_b / "doc3.docx").write_bytes(b"PK\x03\x04")
        
        yield base


@pytest.fixture
def mock_notion_client() -> Mock:
    """Create a mock Notion client for testing."""
    client = Mock()
    
    # Mock pages.create responses
    def mock_pages_create(**kwargs):
        parent = kwargs.get("parent", {})
        properties = kwargs.get("properties", {})
        
        # Generate a mock page ID
        page_id = f"page-{hash(str(kwargs)) % 10000:04d}"
        
        # Determine if this is a database or page parent
        parent_type = parent.get("type", "page_id")
        
        return {
            "id": page_id,
            "object": "page",
            "parent": parent,
            "properties": properties,
            "url": f"https://notion.so/{page_id}"
        }
    
    client.pages.create.side_effect = mock_pages_create
    
    # Mock databases.create responses
    def mock_databases_create(**kwargs):
        parent = kwargs.get("parent", {})
        properties = kwargs.get("properties", {})
        
        # Generate a mock database ID
        db_id = f"db-{hash(str(kwargs)) % 10000:04d}"
        
        return {
            "id": db_id,
            "object": "database",
            "parent": parent,
            "properties": properties,
            "url": f"https://notion.so/{db_id}"
        }
    
    client.databases.create.side_effect = mock_databases_create
    
    # Mock databases.query responses
    def mock_databases_query(**kwargs):
        database_id = kwargs.get("database_id", "")
        
        return {
            "object": "list",
            "results": [],
            "has_more": False,
            "next_cursor": None
        }
    
    client.databases.query.side_effect = mock_databases_query
    
    # Mock pages.retrieve responses
    def mock_pages_retrieve(page_id: str):
        return {
            "id": page_id,
            "object": "page",
            "properties": {},
            "url": f"https://notion.so/{page_id}"
        }
    
    client.pages.retrieve.side_effect = mock_pages_retrieve
    
    # Mock blocks.children.list responses
    def mock_blocks_children_list(**kwargs):
        return {
            "object": "list",
            "results": [],
            "has_more": False,
            "next_cursor": None
        }
    
    client.blocks.children.list.side_effect = mock_blocks_children_list
    
    # Mock blocks.children.append responses
    def mock_blocks_children_append(**kwargs):
        return {
            "object": "list",
            "results": kwargs.get("children", [])
        }
    
    client.blocks.children.append.side_effect = mock_blocks_children_append
    
    # Mock blocks.delete responses
    def mock_blocks_delete(**kwargs):
        return {
            "object": "block",
            "id": kwargs.get("block_id", ""),
            "archived": True
        }
    
    client.blocks.delete.side_effect = mock_blocks_delete
    
    return client


@pytest.fixture
def notion_token() -> str:
    """Get Notion token from environment or return test token."""
    return os.getenv("NOTION_SECRET", "ntn_test_token_1234567890")


@pytest.fixture
def root_page_id() -> str:
    """Get root page ID from environment or return test ID."""
    return os.getenv("ROOT_PAGE_ID", "a" * 32)
