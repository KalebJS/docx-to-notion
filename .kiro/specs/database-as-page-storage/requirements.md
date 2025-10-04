# Requirements Document

## Introduction

This feature revamps how the DOCX to Notion migration tool uses inline databases. Currently, inline databases track the conversion status of DOCX files while storing subfolder/document pages as child page elements. This creates a disconnect between the database view and the actual content. The new approach stores all pages (both subfolders and converted documents) directly as database rows, eliminating status tracking and creating a unified navigation experience where the database IS the content structure.

## Requirements

### Requirement 1: Database-as-Storage Model

**User Story:** As a user, I want all subfolders and documents to exist as rows in their parent folder's inline database, so that I have a single unified view of all content without separate page hierarchies.

#### Acceptance Criteria

1. WHEN processing a subfolder THEN the system SHALL create a database row that IS the subfolder page (not a link to a separate page)
2. WHEN processing a DOCX file THEN the system SHALL create a database row that IS the document page (not a link to a separate page)
3. WHEN viewing a folder's inline database THEN the system SHALL show all subfolders and documents as database rows
4. WHEN clicking a database row THEN the system SHALL open that row as a full Notion page with its content
5. IF a folder is empty THEN the system SHALL still create the folder page with an empty inline database

### Requirement 2: Simplified Database Schema

**User Story:** As a user, I want a clean database schema without conversion status tracking, so that the database focuses on content organization rather than migration metadata.

#### Acceptance Criteria

1. WHEN creating an inline database THEN the system SHALL configure it with properties for Name and Type only
2. WHEN adding items to the database THEN the system SHALL set the Type property to "Folder" for subfolders and "Document" for DOCX files
3. WHEN creating database rows THEN the system SHALL NOT include Status, Last Modified, or any conversion tracking properties
4. WHEN creating the database THEN the system SHALL set up a default view that shows all items sorted by Type then Name
5. WHEN a conversion fails THEN the system SHALL log the error but NOT create a database row for that failed item

### Requirement 3: Folder Page Structure

**User Story:** As a user, I want folder pages to contain only an inline database with no additional content, so that the folder serves purely as a container for its children.

#### Acceptance Criteria

1. WHEN creating a folder page THEN the system SHALL create it as a database row in the parent folder's database
2. WHEN opening a folder page THEN the system SHALL display only the inline database containing that folder's contents
3. WHEN a folder page is created THEN the system SHALL NOT add any text, headings, or other blocks besides the inline database
4. WHEN processing nested folders THEN the system SHALL create each subfolder as a database row with its own inline database inside
5. IF the root folder is being processed THEN the system SHALL create/clear the root page and add only an inline database

### Requirement 4: Document Page Structure

**User Story:** As a user, I want document pages to contain the converted DOCX content without being wrapped in additional database structures, so that I can read the document naturally.

#### Acceptance Criteria

1. WHEN creating a document page THEN the system SHALL create it as a database row in the parent folder's database
2. WHEN opening a document page THEN the system SHALL display the converted document content (markdown blocks, images, etc.)
3. WHEN a document page is created THEN the system SHALL NOT create an inline database within the document page
4. WHEN converting DOCX content THEN the system SHALL preserve all existing conversion functionality (markdown transformation, image handling, etc.)
5. WHEN a document conversion fails THEN the system SHALL NOT create a database row and SHALL log the error

### Requirement 5: Root Page Configuration

**User Story:** As a user, I want to specify an existing Notion page as the root that will be cleared and populated with an inline database, so that I can integrate the migration into my existing workspace.

#### Acceptance Criteria

1. WHEN the user provides a root page ID THEN the system SHALL use that existing page as the root
2. WHEN using an existing root page THEN the system SHALL clear all existing content from that page
3. WHEN clearing the root page THEN the system SHALL preserve the page title unless explicitly configured to change it
4. WHEN processing the root source folder THEN the system SHALL create an inline database in the root page containing all top-level files and folders as database rows
5. WHEN the root folder contains only files THEN the system SHALL still create an inline database with those files as rows

### Requirement 6: Hierarchical Navigation

**User Story:** As a user, I want to navigate through the folder hierarchy by opening database rows, so that I can browse content naturally within Notion's database interface.

#### Acceptance Criteria

1. WHEN clicking a folder row in a database THEN the system SHALL open that folder's page showing its inline database
2. WHEN clicking a document row in a database THEN the system SHALL open that document's page showing the converted content
3. WHEN navigating back THEN the user SHALL be able to use Notion's breadcrumb navigation to return to parent folders
4. WHEN viewing any folder database THEN the system SHALL clearly distinguish between folder rows and document rows using the Type property
5. WHEN a folder is empty THEN opening that folder row SHALL show an empty inline database

### Requirement 7: No Status Tracking

**User Story:** As a user, I want the migration tool to not store conversion status in Notion, so that my workspace remains clean and focused on content rather than migration metadata.

#### Acceptance Criteria

1. WHEN creating database schemas THEN the system SHALL NOT include a Status property
2. WHEN a document is successfully converted THEN the system SHALL create the database row without any status indicator
3. WHEN a document conversion fails THEN the system SHALL NOT create a database row for that document
4. WHEN migration completes THEN the system SHALL report conversion statistics in logs/console only, not in Notion
5. WHEN viewing any inline database THEN the user SHALL NOT see any columns related to processing status or conversion metadata

### Requirement 8: Migration Progress Tracking (External)

**User Story:** As a user, I want to track migration progress through logs and console output, so that I can monitor the process without cluttering my Notion workspace.

#### Acceptance Criteria

1. WHEN starting migration THEN the system SHALL count and report total folders and files to be processed in logs
2. WHEN processing each folder THEN the system SHALL log the creation of the folder database row and its inline database
3. WHEN processing each file THEN the system SHALL log the document conversion and database row creation
4. WHEN migration completes THEN the system SHALL report statistics on folders created, documents processed, and any failures in logs/console
5. WHEN errors occur THEN the system SHALL log detailed error information without creating partial or failed entries in Notion

### Requirement 9: Database Row Creation API

**User Story:** As a developer, I want a clear API for creating database rows that are full pages, so that the implementation correctly uses Notion's database page creation.

#### Acceptance Criteria

1. WHEN creating a folder row THEN the system SHALL use the Notion API's `pages.create` with `parent.database_id` to create a page in the database
2. WHEN creating a document row THEN the system SHALL use the Notion API's `pages.create` with `parent.database_id` and include the document content as page blocks
3. WHEN creating a folder row THEN the system SHALL add an inline database block to that page's content
4. WHEN setting database properties THEN the system SHALL use the Name property as the title and Type property to distinguish folders from documents
5. WHEN creating nested structures THEN the system SHALL ensure each database row is a full page that can contain its own content

### Requirement 10: Configuration Compatibility

**User Story:** As a user, I want the existing configuration options to continue working, so that I don't need to change my setup when upgrading to this new structure.

#### Acceptance Criteria

1. WHEN configuring the migration THEN the system SHALL continue to accept root_page_id, source_folder, notion_token, and other existing parameters
2. WHEN preserve_root_title is set THEN the system SHALL keep the existing root page title
3. WHEN batch_size is configured THEN the system SHALL process documents in batches as before
4. WHEN retry_limit is set THEN the system SHALL retry failed operations according to the limit
5. WHEN using environment variables, CLI args, or config files THEN the system SHALL load configuration using the existing priority order
