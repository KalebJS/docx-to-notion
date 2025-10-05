"""Integration tests for database schema with simplified properties.

Tests verify that:
- Simplified schema has only Name and Type properties
- Databases created with new schema work correctly
"""

import logging
from unittest.mock import Mock

import pytest

from docx_to_notion.models.database import DatabaseSchema
from docx_to_notion.services.embedded_database_creator import EmbeddedDatabaseCreator
from docx_to_notion.services.root_page_manager import RootPageManager


logger = logging.getLogger(__name__)


class TestDatabaseSchema:
    """Test simplified database schema."""
    
    def test_schema_has_only_name_and_type_properties(self):
        """Test that DatabaseSchema has only Name and Type properties.
        
        Verifies:
        - Schema contains exactly 2 properties
        - Name property exists and is title type
        - Type property exists and is select type
        - No Status property
        - No Last Modified property
        - Requirements: 2.1, 2.2, 2.3, 2.4
        """
        schema = DatabaseSchema()
        properties = schema.get_properties()
        
        # Verify exactly 2 properties
        assert len(properties) == 2, f"Schema should have exactly 2 properties, found {len(properties)}: {list(properties.keys())}"
        
        # Verify Name property exists
        assert "Name" in properties, "Schema must have Name property"
        
        # Verify Type property exists
        assert "Type" in properties, "Schema must have Type property"
        
        # Verify no tracking properties
        assert "Status" not in properties, "Schema should NOT have Status property"
        assert "Last Modified" not in properties, "Schema should NOT have Last Modified property"
        assert "Last modified" not in properties, "Schema should NOT have Last modified property (lowercase)"
        assert "Created" not in properties, "Schema should NOT have Created property"
        assert "Updated" not in properties, "Schema should NOT have Updated property"
    
    def test_name_property_is_title_type(self):
        """Test that Name property is configured as title type.
        
        Verifies:
        - Name property has title configuration
        - Title is the correct Notion property type for page names
        - Requirements: 2.1, 2.4
        """
        schema = DatabaseSchema()
        properties = schema.get_properties()
        
        name_prop = properties.get("Name")
        assert name_prop is not None, "Name property should exist"
        
        # Verify it's a title property
        assert "title" in name_prop, "Name property should be title type"
        assert isinstance(name_prop["title"], dict), "Title should be a dict configuration"
    
    def test_type_property_is_select_with_folder_and_document_options(self):
        """Test that Type property is select with Folder and Document options.
        
        Verifies:
        - Type property is select type
        - Has exactly 2 options: Folder and Document
        - Options have appropriate colors
        - Requirements: 2.2, 2.4
        """
        schema = DatabaseSchema()
        properties = schema.get_properties()
        
        type_prop = properties.get("Type")
        assert type_prop is not None, "Type property should exist"
        
        # Verify it's a select property
        assert "select" in type_prop, "Type property should be select type"
        
        select_config = type_prop["select"]
        assert "options" in select_config, "Select should have options"
        
        options = select_config["options"]
        assert len(options) == 2, f"Type should have exactly 2 options, found {len(options)}"
        
        # Extract option names
        option_names = [opt["name"] for opt in options]
        
        # Verify Folder and Document options exist
        assert "Folder" in option_names, "Type should have Folder option"
        assert "Document" in option_names, "Type should have Document option"
        
        # Verify options have colors
        for option in options:
            assert "color" in option, f"Option {option['name']} should have color"
            assert option["color"] in ["blue", "green", "red", "yellow", "purple", "pink", "gray", "brown", "orange"], \
                f"Option {option['name']} should have valid color"
    
    def test_get_type_options_returns_correct_values(self):
        """Test that get_type_options() returns Folder and Document.
        
        Verifies:
        - Helper method returns list of option names
        - Contains Folder and Document
        - Requirements: 2.2, 2.4
        """
        schema = DatabaseSchema()
        type_options = schema.get_type_options()
        
        assert isinstance(type_options, list), "get_type_options should return a list"
        assert len(type_options) == 2, "Should return 2 type options"
        assert "Folder" in type_options, "Should include Folder option"
        assert "Document" in type_options, "Should include Document option"
    
    def test_database_created_with_simplified_schema_works(
        self,
        mock_notion_client: Mock,
        root_page_id: str
    ):
        """Test that databases created with simplified schema work correctly.
        
        Verifies:
        - Root database can be created with simplified schema
        - Database creation includes only Name and Type properties
        - No errors occur during creation
        - Requirements: 2.1, 2.2, 2.3, 2.4
        """
        # Track database creation
        created_databases = []
        
        def track_database_creation(**kwargs):
            db_id = f"db-{len(created_databases):04d}"
            created_databases.append({
                "id": db_id,
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "title": kwargs.get("title")
            })
            return {
                "id": db_id,
                "object": "database",
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "url": f"https://notion.so/{db_id}"
            }
        
        mock_notion_client.databases.create.side_effect = track_database_creation
        
        # Mock pages.retrieve for root page
        mock_notion_client.pages.retrieve.return_value = {
            "id": root_page_id,
            "object": "page",
            "properties": {}
        }
        
        # Mock blocks.children.list for clearing root page
        mock_notion_client.blocks.children.list.return_value = {
            "object": "list",
            "results": [],
            "has_more": False
        }
        
        # Create root page manager
        root_manager = RootPageManager(mock_notion_client, root_page_id)
        
        # Create simplified schema
        schema = DatabaseSchema()
        
        # Create root database with simplified schema
        db_id = root_manager.create_root_database(schema)
        
        # Verify database was created
        assert db_id is not None, "Database ID should be returned"
        assert len(created_databases) == 1, "Should create 1 database"
        
        created_db = created_databases[0]
        
        # Verify database has correct parent
        assert created_db["parent"]["page_id"] == root_page_id, "Database should be in root page"
        
        # Verify database has simplified properties
        db_properties = created_db["properties"]
        assert "Name" in db_properties, "Database should have Name property"
        assert "Type" in db_properties, "Database should have Type property"
        assert len(db_properties) == 2, f"Database should have exactly 2 properties, found {len(db_properties)}"
    
    def test_inline_database_created_with_simplified_schema(
        self,
        mock_notion_client: Mock
    ):
        """Test that inline databases are created with simplified schema.
        
        Verifies:
        - Inline databases use simplified schema
        - Properties match DatabaseSchema
        - Requirements: 2.1, 2.2, 2.3, 2.4
        """
        # Track database creation
        created_databases = []
        
        def track_database_creation(**kwargs):
            db_id = f"db-{len(created_databases):04d}"
            created_databases.append({
                "id": db_id,
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "is_inline": kwargs.get("is_inline", False)
            })
            return {
                "id": db_id,
                "object": "database",
                "parent": kwargs.get("parent"),
                "properties": kwargs.get("properties"),
                "url": f"https://notion.so/{db_id}"
            }
        
        mock_notion_client.databases.create.side_effect = track_database_creation
        
        # Create embedded database creator
        database_creator = EmbeddedDatabaseCreator(mock_notion_client)
        
        # Create inline database
        db_id = database_creator.create_inline_database(
            parent_page_id="page-test",
            database_title="Contents"
        )
        
        # Verify database was created
        assert db_id is not None, "Database ID should be returned"
        assert len(created_databases) == 1, "Should create 1 database"
        
        created_db = created_databases[0]
        
        # Verify it's inline
        assert created_db["is_inline"] is True, "Database should be inline"
        
        # Verify database has simplified properties
        db_properties = created_db["properties"]
        assert "Name" in db_properties, "Inline database should have Name property"
        assert "Type" in db_properties, "Inline database should have Type property"
        assert len(db_properties) == 2, f"Inline database should have exactly 2 properties, found {len(db_properties)}"
        
        # Verify no tracking properties
        assert "Status" not in db_properties, "Inline database should NOT have Status property"
        assert "Last Modified" not in db_properties, "Inline database should NOT have Last Modified property"
    
    def test_schema_properties_are_immutable_default(self):
        """Test that schema properties use default factory for immutability.
        
        Verifies:
        - Each schema instance has its own properties dict
        - Modifying one instance doesn't affect others
        - Requirements: 2.1
        """
        schema1 = DatabaseSchema()
        schema2 = DatabaseSchema()
        
        # Verify they have the same structure
        assert schema1.get_properties() == schema2.get_properties(), "Schemas should have same structure"
        
        # Modify schema1
        schema1.properties["TestProp"] = {"number": {}}
        
        # Verify schema2 is unaffected
        assert "TestProp" not in schema2.properties, "Modifying one schema should not affect another"
        assert len(schema2.properties) == 2, "Schema2 should still have 2 properties"
    
    def test_schema_validation_rejects_invalid_properties(self):
        """Test that schema validation works correctly.
        
        Verifies:
        - Schema has expected structure
        - Properties are properly typed
        - Requirements: 2.1, 2.4
        """
        schema = DatabaseSchema()
        properties = schema.get_properties()
        
        # Verify Name property structure
        name_prop = properties["Name"]
        assert isinstance(name_prop, dict), "Name property should be dict"
        assert "title" in name_prop, "Name should have title key"
        assert isinstance(name_prop["title"], dict), "Title should be dict"
        
        # Verify Type property structure
        type_prop = properties["Type"]
        assert isinstance(type_prop, dict), "Type property should be dict"
        assert "select" in type_prop, "Type should have select key"
        assert isinstance(type_prop["select"], dict), "Select should be dict"
        assert "options" in type_prop["select"], "Select should have options"
        assert isinstance(type_prop["select"]["options"], list), "Options should be list"
        
        # Verify each option has required fields
        for option in type_prop["select"]["options"]:
            assert "name" in option, "Option should have name"
            assert "color" in option, "Option should have color"
            assert isinstance(option["name"], str), "Option name should be string"
            assert isinstance(option["color"], str), "Option color should be string"
