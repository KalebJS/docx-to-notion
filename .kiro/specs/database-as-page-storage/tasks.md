# Implementation Plan

- [x] 1. Update database schema model to remove tracking properties
  - Modify `DatabaseSchema` in `src/docx_to_notion/models/database.py` to include only Name and Type properties
  - Remove Last Modified and Status properties from the schema
  - Remove `get_status_options()` method as it's no longer needed
  - Update docstrings to reflect simplified schema purpose
  - _Requirements: 2.1, 2.3, 7.1_

- [ ] 2. Refactor DatabaseEntryManager to create pages as database rows
  - [ ] 2.1 Add `create_folder_page_in_database()` method
    - Implement method that creates a page with `parent.database_id`
    - Set Name and Type properties correctly for folders
    - Call `EmbeddedDatabaseCreator` to add inline database as page content
    - Return `FolderPageResult` with page_id, database_id, and page_title
    - _Requirements: 1.1, 3.1, 3.3_
  
  - [ ] 2.2 Add `create_document_page_in_database()` method
    - Implement method that creates a page with `parent.database_id`
    - Set Name and Type properties correctly for documents
    - Add document blocks as page content using `children` parameter
    - Handle documents with >100 blocks by creating page first, then appending
    - Return page_id of created document
    - _Requirements: 1.2, 4.1, 4.2, 4.3_
  
  - [ ] 2.3 Remove obsolete methods
    - Remove `add_folder_entry()` method
    - Remove `add_document_entry()` method
    - Remove `update_entry_status()` method
    - Remove `validate_entry_creation()` method
    - Update imports and references throughout codebase
    - _Requirements: 7.1, 7.3_

- [ ] 3. Update HierarchicalPageCreator to use new database row approach
  - [ ] 3.1 Add DatabaseEntryManager dependency
    - Add `entry_manager` parameter to `__init__`
    - Store as instance variable for use in new methods
    - _Requirements: 1.1, 1.2_
  
  - [ ] 3.2 Add `create_folder_in_database()` method
    - Implement method that delegates to `DatabaseEntryManager.create_folder_page_in_database()`
    - Apply rate limiting before the call
    - Handle rate limit errors appropriately
    - Return `FolderPageResult`
    - _Requirements: 1.1, 3.1, 3.2_
  
  - [ ] 3.3 Add `create_document_in_database()` method
    - Implement method that delegates to `DatabaseEntryManager.create_document_page_in_database()`
    - Apply rate limiting before the call
    - Handle rate limit errors appropriately
    - Return page_id
    - _Requirements: 1.2, 4.1, 4.2_
  
  - [ ] 3.4 Remove obsolete methods
    - Remove `create_folder_page()` method
    - Remove `create_document_page()` method
    - Remove `_add_blocks_to_page()` and `_add_block_chunk()` helper methods
    - _Requirements: 1.1, 1.2_

- [ ] 4. Update HierarchicalMigrationOrchestrator to use new page creation flow
  - [ ] 4.1 Update `_process_folder_hierarchy()` method
    - Change to call `page_creator.create_folder_in_database()` instead of `create_folder_page()`
    - Pass `database_id` instead of `parent_page_id`
    - Remove any code that creates separate database entries for folders
    - Update progress tracking to reflect simplified flow
    - _Requirements: 1.1, 3.1, 3.2, 3.3, 3.4_
  
  - [ ] 4.2 Update `_process_documents()` method
    - Change to call `page_creator.create_document_in_database()` instead of `create_document_page()`
    - Pass `database_id` instead of `parent_page_id`
    - Remove any code that creates separate database entries for documents
    - Ensure failed conversions don't create database rows
    - Update progress tracking and error logging
    - _Requirements: 1.2, 4.1, 4.2, 4.3, 4.4, 7.3, 8.3, 8.4_
  
  - [ ] 4.3 Update helper methods
    - Modify `_get_parent_database_id()` to work with new structure
    - Update `ensure_parent_exists()` or similar recovery methods to use new API
    - Remove any status update calls
    - _Requirements: 6.1, 6.2, 6.3_

- [ ] 5. Update RootPageManager to use simplified schema
  - Modify `create_root_database()` to use the new simplified `DatabaseSchema`
  - Ensure root database creation still works with only Name and Type properties
  - Update any validation logic to reflect simplified schema
  - _Requirements: 5.1, 5.2, 5.3, 5.4_

- [ ] 6. Update progress tracking and reporting models
  - [ ] 6.1 Update `HierarchicalMigrationReport` model
    - Remove `databases_created` and `database_entries_added` fields
    - Keep `folders_created`, `documents_processed`, `successful_documents`, `failed_documents`
    - Update docstrings to reflect that tracking is external only
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5_
  
  - [ ] 6.2 Update progress tracker service
    - Remove any methods related to database entry tracking
    - Update logging messages to reflect simplified flow
    - Ensure failed documents are logged but don't create Notion entries
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5_

- [ ] 7. Update service initialization and dependency injection
  - Update `HierarchicalMigrationOrchestrator.__init__()` to instantiate `DatabaseEntryManager`
  - Pass `DatabaseEntryManager` to `HierarchicalPageCreator.__init__()`
  - Update any factory methods or service builders
  - Update CLI and TUI initialization code to use new service structure
  - _Requirements: 1.1, 1.2, 10.1, 10.2, 10.3, 10.4, 10.5_

- [ ] 8. Update error handling throughout the codebase
  - Remove error handling for "orphaned pages" or "unlinked entries"
  - Simplify error recovery since pages are either created or not (no partial states)
  - Update error messages to reflect new structure
  - Ensure failed document conversions log errors but don't create database rows
  - _Requirements: 2.5, 4.5, 7.3, 8.5_

- [ ] 9. Update integration tests
  - [ ] 9.1 Update end-to-end migration test
    - Verify folders are created as database rows with inline databases
    - Verify documents are created as database rows with content blocks
    - Verify no Status or Last Modified properties exist
    - Test navigation through database rows
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4_
  
  - [ ] 9.2 Update error handling tests
    - Test that failed document conversions don't create database rows
    - Test missing parent recovery with new API
    - Test partial migration continues after errors
    - _Requirements: 2.5, 4.5, 7.3, 8.5_
  
  - [ ] 9.3 Update database schema tests
    - Verify simplified schema has only Name and Type properties
    - Test that databases created with new schema work correctly
    - _Requirements: 2.1, 2.2, 2.3, 2.4_

- [ ]* 10. Update unit tests for modified services
  - [ ]* 10.1 Update DatabaseEntryManager tests
    - Test `create_folder_page_in_database()` creates page with correct parent and properties
    - Test inline database is created within folder page
    - Test `create_document_page_in_database()` creates page with content blocks
    - Test Type property is set correctly for folders vs documents
    - Remove tests for deleted methods
    - _Requirements: 1.1, 1.2, 3.1, 3.2, 4.1, 4.2_
  
  - [ ]* 10.2 Update HierarchicalPageCreator tests
    - Test `create_folder_in_database()` delegates correctly
    - Test `create_document_in_database()` delegates correctly
    - Test rate limiting is applied
    - Remove tests for deleted methods
    - _Requirements: 1.1, 1.2_
  
  - [ ]* 10.3 Update DatabaseSchema tests
    - Test simplified schema has only Name and Type properties
    - Test schema validation
    - Remove tests for Status and Last Modified properties
    - _Requirements: 2.1, 2.2, 2.3, 2.4_
  
  - [ ]* 10.4 Update HierarchicalMigrationOrchestrator tests
    - Test folder processing uses new API
    - Test document processing uses new API
    - Test error handling with new flow
    - _Requirements: 1.1, 1.2, 8.1, 8.2, 8.3, 8.4_

- [ ] 11. Update documentation and comments
  - Update docstrings in all modified files to reflect new architecture
  - Update README.md if it describes the Notion structure
  - Update any architecture diagrams or documentation
  - Update steering files if they reference the old structure
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_
