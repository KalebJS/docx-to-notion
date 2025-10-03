# Design Document

## Overview

The Hierarchical Notion Structure feature transforms the existing DOCX to Notion migration tool from a flat database approach to a true hierarchical structure. Each folder becomes a Notion page containing an embedded (inline) database that lists its contents, while DOCX files become individual pages linked from their parent folder's database. This creates an intuitive navigation experience that mirrors the source folder structure within Notion.

The design leverages Notion's inline database capability (`is_inline: true`) to embed databases directly within folder pages, creating a seamless browsing experience where users can navigate through the hierarchy by clicking database entries.

## Architecture

### High-Level Architecture

```mermaid
graph TD
    A[Source Folder Structure] --> B[Folder Scanner]
    B --> C[Hierarchy Mapper]
    C --> D[Root Page Processor]
    D --> E[Folder Page Creator]
    E --> F[Embedded Database Creator]
    F --> G[Document Processor]
    G --> H[Database Entry Creator]
    H --> I[Notion API]
    J[Progress Tracker] -.-> E
    J -.-> G
    K[Error Handler] -.-> E
    K -.-> G
    L[Config Manager] -.-> D
    L -.-> I
```

### Processing Pipeline

1. **Discovery Phase**: Scan folder structure and build hierarchical map
2. **Root Setup Phase**: Clear and configure the specified root page
3. **Hierarchy Creation Phase**: Create folder pages with embedded databases in parent-first order
4. **Document Processing Phase**: Convert DOCX files and create linked pages
5. **Database Population Phase**: Add entries to parent folder databases for both subfolders and documents
6. **Reporting Phase**: Generate summary of created pages and database entries

### Key Architectural Changes

**From Flat Database to Hierarchical Pages**:
- **Old**: All documents added to a single database
- **New**: Each folder becomes a page with its own embedded database

**Navigation Model**:
- **Old**: Filter/search within single database
- **New**: Click through database entries to navigate folder hierarchy

**Parent-Child Relationships**:
- **Old**: Database properties indicate folder structure
- **New**: Notion page hierarchy directly represents folder structure

## Components and Interfaces

### 1. Root Page Manager

**Responsibility**: Manage the root page configuration and content clearing

**Interface**:
```python
class RootPageManager:
    def __init__(self, notion_client: Client, root_page_id: str):
        """Initialize with Notion client and root page ID"""
        
    def validate_root_page(self) -> bool:
        """Validate that root page exists and is accessible"""
        
    def clear_page_content(self) -> None:
        """Clear all existing content from the root page while preserving title"""
        
    def get_page_title(self) -> str:
        """Get the current title of the root page"""
        
    def create_root_database(self, schema: DatabaseSchema) -> str:
        """Create the root embedded database and return database ID"""
```

**Implementation Details**:
- Uses Notion API to retrieve page blocks
- Deletes all existing blocks except title
- Creates new inline database as first block in page
- Preserves original page title unless explicitly configured otherwise

### 2. Embedded Database Creator

**Responsibility**: Create inline databases within folder pages with consistent schema

**Interface**:
```python
class EmbeddedDatabaseCreator:
    def __init__(self, notion_client: Client):
        """Initialize with Notion client"""
        
    def create_inline_database(
        self, 
        parent_page_id: str, 
        database_title: str = "Contents"
    ) -> str:
        """Create inline database within parent page, return database ID"""
        
    def get_database_schema(self) -> DatabaseSchema:
        """Get the standard schema for all folder databases"""
        
    def create_default_view(self, database_id: str) -> None:
        """Create default view sorted by Type then Name"""
```

**Database Schema**:
```python
@dataclass
class DatabaseSchema:
    properties: Dict[str, Dict] = field(default_factory=lambda: {
        "Name": {
            "title": {}
        },
        "Type": {
            "select": {
                "options": [
                    {"name": "Folder", "color": "blue"},
                    {"name": "Document", "color": "green"}
                ]
            }
        },
        "Last Modified": {
            "date": {}
        },
        "Status": {
            "select": {
                "options": [
                    {"name": "Processed", "color": "green"},
                    {"name": "Failed", "color": "red"},
                    {"name": "Skipped", "color": "yellow"}
                ]
            }
        }
    })
```

**Notion API Call Structure**:
```python
# Create inline database
database_response = notion_client.databases.create(
    parent={
        "type": "page_id",
        "page_id": parent_page_id
    },
    title=[
        {
            "type": "text",
            "text": {"content": database_title}
        }
    ],
    properties=schema.properties,
    is_inline=True  # Key property for embedded database
)
```

### 3. Hierarchical Page Creator

**Responsibility**: Create folder pages and manage the hierarchical structure

**Interface**:
```python
class HierarchicalPageCreator:
    def __init__(self, notion_client: Client, database_creator: EmbeddedDatabaseCreator):
        """Initialize with Notion client and database creator"""
        
    def create_folder_page(
        self, 
        folder_name: str, 
        parent_page_id: str
    ) -> FolderPageResult:
        """Create folder page with embedded database, return page and database IDs"""
        
    def create_document_page(
        self, 
        title: str, 
        blocks: List[Dict], 
        parent_page_id: str
    ) -> str:
        """Create document page as child of folder page"""
```

**Data Structure**:
```python
@dataclass
class FolderPageResult:
    page_id: str
    database_id: str
    page_title: str
```

### 4. Database Entry Manager

**Responsibility**: Add entries to folder databases for both subfolders and documents

**Interface**:
```python
class DatabaseEntryManager:
    def __init__(self, notion_client: Client):
        """Initialize with Notion client"""
        
    def add_folder_entry(
        self, 
        database_id: str, 
        folder_name: str, 
        folder_page_id: str,
        last_modified: Optional[datetime] = None
    ) -> str:
        """Add folder entry to database, return entry page ID"""
        
    def add_document_entry(
        self, 
        database_id: str, 
        document_name: str, 
        document_page_id: str,
        status: str = "Processed",
        last_modified: Optional[datetime] = None
    ) -> str:
        """Add document entry to database, return entry page ID"""
        
    def update_entry_status(
        self, 
        entry_page_id: str, 
        status: str, 
        error_message: Optional[str] = None
    ) -> None:
        """Update the status of a database entry"""
```

**Database Entry Creation**:
```python
# Add folder entry
entry_response = notion_client.pages.create(
    parent={"database_id": database_id},
    properties={
        "Name": {
            "title": [
                {
                    "text": {"content": folder_name, "link": {"url": f"/{folder_page_id}"}}
                }
            ]
        },
        "Type": {"select": {"name": "Folder"}},
        "Last Modified": {"date": {"start": last_modified.isoformat() if last_modified else None}},
        "Status": {"select": {"name": "Processed"}}
    }
)
```

### 5. Enhanced Migration Orchestrator

**Responsibility**: Coordinate the hierarchical migration process

**Interface**:
```python
class HierarchicalMigrationOrchestrator:
    def __init__(self, config: HierarchicalConfig):
        """Initialize with hierarchical configuration"""
        
    def run(self) -> HierarchicalMigrationReport:
        """Execute the hierarchical migration pipeline"""
        
    def _setup_root_page(self) -> str:
        """Setup root page and return root database ID"""
        
    def _process_folder_hierarchy(self, hierarchy: HierarchyTree) -> None:
        """Process folders in parent-first order"""
        
    def _process_documents(self, hierarchy: HierarchyTree) -> None:
        """Process DOCX files and add to parent databases"""
```

**Processing Flow**:
```python
def run(self) -> HierarchicalMigrationReport:
    # 1. Validate and setup root page
    root_db_id = self._setup_root_page()
    
    # 2. Scan and build hierarchy
    file_nodes = self.folder_scanner.scan()
    hierarchy = self.hierarchy_mapper.build_hierarchy(file_nodes)
    
    # 3. Process folders first (parent-first order)
    processing_order = hierarchy.get_folder_processing_order()
    for folder_node in processing_order:
        parent_page_id = self._get_parent_page_id(folder_node)
        folder_result = self.page_creator.create_folder_page(
            folder_node.name, 
            parent_page_id
        )
        # Store page_id and database_id in hierarchy tree
        folder_node.notion_page_id = folder_result.page_id
        folder_node.database_id = folder_result.database_id
        
        # Add folder entry to parent's database
        if folder_node.parent_path:
            parent_db_id = self._get_parent_database_id(folder_node)
            self.entry_manager.add_folder_entry(
                parent_db_id, 
                folder_node.name, 
                folder_result.page_id
            )
    
    # 4. Process documents
    document_nodes = hierarchy.get_document_nodes()
    for doc_node in document_nodes:
        # Convert DOCX to Notion blocks
        conversion_result = self.converter.convert(doc_node.path)
        blocks = self.transformer.transform(conversion_result.markdown_content)
        
        # Create document page
        parent_page_id = self._get_parent_page_id(doc_node)
        doc_page_id = self.page_creator.create_document_page(
            doc_node.name, 
            blocks, 
            parent_page_id
        )
        
        # Add document entry to parent's database
        parent_db_id = self._get_parent_database_id(doc_node)
        self.entry_manager.add_document_entry(
            parent_db_id, 
            doc_node.name, 
            doc_page_id
        )
    
    return self._generate_report()
```

## Data Models

### Hierarchical Configuration

```python
@dataclass
class HierarchicalConfig:
    """Configuration for hierarchical migration"""
    notion_token: str
    root_page_id: str  # Required: existing page to use as root
    source_folder: str
    preserve_root_title: bool = True
    batch_size: int = 10
    retry_limit: int = 3
    
    def validate(self) -> bool:
        """Validate required configuration"""
        return all([
            self.notion_token,
            self.root_page_id,
            self.source_folder
        ])
```

### Enhanced File System Models

```python
@dataclass
class FileNode:
    """Enhanced file node with database tracking"""
    path: str
    name: str
    parent_path: Optional[str]
    depth: int
    is_folder: bool
    # New fields for hierarchical structure
    notion_page_id: Optional[str] = None
    database_id: Optional[str] = None  # For folders only
    last_modified: Optional[datetime] = None
    
@dataclass
class HierarchyTree:
    """Enhanced hierarchy tree with database mapping"""
    root: TreeNode
    node_map: Dict[str, TreeNode]
    database_map: Dict[str, str] = field(default_factory=dict)  # path -> database_id
    
    def get_folder_processing_order(self) -> List[FileNode]:
        """Get folders in parent-first order"""
        
    def get_document_nodes(self) -> List[FileNode]:
        """Get all document nodes"""
        
    def get_parent_database_id(self, node_path: str) -> Optional[str]:
        """Get database ID of parent folder"""
```

### Migration Tracking Models

```python
@dataclass
class HierarchicalMigrationReport:
    """Enhanced migration report for hierarchical structure"""
    total_folders: int
    total_documents: int
    folders_created: int
    documents_processed: int
    databases_created: int
    database_entries_added: int
    successful_documents: int
    failed_documents: int
    failed_files: List[Tuple[str, str]]
    duration_seconds: float
    root_page_url: str
    
@dataclass
class FolderProcessingStatus:
    """Track folder processing status"""
    folder_path: str
    page_created: bool = False
    database_created: bool = False
    entries_added: int = 0
    notion_page_id: Optional[str] = None
    database_id: Optional[str] = None
    error_message: Optional[str] = None
```

## Error Handling

### Enhanced Error Categories

1. **Root Page Errors**
   - Root page not found or inaccessible
   - Insufficient permissions to modify root page
   - Action: Fail fast with clear error message

2. **Database Creation Errors**
   - Failed to create inline database
   - Invalid database schema
   - Action: Log error, skip folder, continue with siblings

3. **Page Creation Errors**
   - Failed to create folder page
   - Failed to create document page
   - Action: Log error, mark as failed, continue processing

4. **Database Entry Errors**
   - Failed to add folder entry to parent database
   - Failed to add document entry to parent database
   - Action: Log warning, page still created but not linked in database

5. **Hierarchy Consistency Errors**
   - Parent page missing when creating child
   - Database ID not found for parent folder
   - Action: Attempt to recover by creating missing parents, or skip if unrecoverable

### Recovery Strategies

**Missing Parent Recovery**:
```python
def ensure_parent_exists(self, node: FileNode) -> str:
    """Ensure parent page exists, create if missing"""
    if not node.parent_path:
        return self.config.root_page_id
        
    parent_node = self.hierarchy.get_node(node.parent_path)
    if not parent_node.notion_page_id:
        # Recursively create missing parents
        grandparent_page_id = self.ensure_parent_exists(parent_node)
        folder_result = self.page_creator.create_folder_page(
            parent_node.name, 
            grandparent_page_id
        )
        parent_node.notion_page_id = folder_result.page_id
        parent_node.database_id = folder_result.database_id
        
    return parent_node.notion_page_id
```

## Testing Strategy

### Unit Tests

1. **Root Page Manager Tests**
   - Test page validation and access
   - Test content clearing while preserving title
   - Test root database creation

2. **Embedded Database Creator Tests**
   - Test inline database creation with correct schema
   - Test database property configuration
   - Test default view creation

3. **Database Entry Manager Tests**
   - Test folder entry creation with proper linking
   - Test document entry creation
   - Test status updates

4. **Hierarchical Page Creator Tests**
   - Test folder page creation with embedded database
   - Test document page creation as child pages

### Integration Tests

1. **End-to-End Hierarchical Migration Test**
   - Test complete migration of nested folder structure
   - Verify all folder pages created with embedded databases
   - Verify all documents linked in parent databases
   - Verify navigation works through database entries

2. **Root Page Integration Test**
   - Test using existing page as root
   - Verify content clearing and database creation
   - Test with different root page configurations

3. **Error Recovery Test**
   - Test recovery from missing parent pages
   - Test handling of database creation failures
   - Verify partial migration can be resumed

### Test Data Structure

```
test_documents/
├── project-alpha/
│   ├── overview.docx
│   ├── requirements/
│   │   ├── functional.docx
│   │   └── technical.docx
│   └── design/
│       ├── architecture.docx
│       └── ui-mockups/
│           └── wireframes.docx
└── project-beta/
    ├── readme.docx
    └── specs.docx
```

**Expected Notion Structure**:
```
Root Page (specified by root_page_id)
├── Contents Database
│   ├── project-alpha (Folder) → links to project-alpha page
│   └── project-beta (Folder) → links to project-beta page
│
project-alpha Page
├── Contents Database
│   ├── overview.docx (Document) → links to overview page
│   ├── requirements (Folder) → links to requirements page
│   └── design (Folder) → links to design page
│
requirements Page
├── Contents Database
│   ├── functional.docx (Document) → links to functional page
│   └── technical.docx (Document) → links to technical page
│
[... and so on]
```

## Performance Considerations

### API Call Optimization

**Estimated API Calls per Folder**:
- Create folder page: 1 call
- Create embedded database: 1 call
- Add folder entry to parent database: 1 call
- **Total per folder**: 3 calls

**Estimated API Calls per Document**:
- Create document page: 1 call
- Add document entry to parent database: 1 call
- **Total per document**: 2 calls

**Example Calculation**:
- 10 folders, 50 documents = (10 × 3) + (50 × 2) = 130 API calls
- At 2 calls/second = ~65 seconds processing time

### Memory Optimization

- Process folders and documents in separate phases to reduce memory footprint
- Clear intermediate conversion data after each document
- Store only essential hierarchy information in memory

### Batch Processing Considerations

- Folder creation must be sequential (parent-first) due to dependencies
- Document processing within each folder can be parallelized
- Database entry creation can be batched where possible

## Configuration

### Environment Variables

```bash
# Required
NOTION_SECRET=secret_xxxxxxxxxxxxx
ROOT_PAGE_ID=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx  # New required field
SOURCE_FOLDER=/path/to/docx/files

# Optional
PRESERVE_ROOT_TITLE=true
BATCH_SIZE=10
RETRY_LIMIT=3
LOG_LEVEL=INFO
```

### Config File Example

```json
{
  "notion_token": "secret_xxxxxxxxxxxxx",
  "root_page_id": "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "source_folder": "/path/to/docx/files",
  "preserve_root_title": true,
  "batch_size": 10,
  "retry_limit": 3
}
```

## Migration from Existing Implementation

### Backward Compatibility

This feature completely replaces the flat database approach. Users wanting the old behavior would need to use the previous version of the tool.

### Configuration Changes

- **Removed**: `database_id` (no longer needed)
- **Added**: `root_page_id` (required)
- **Added**: `preserve_root_title` (optional)

### Code Structure Changes

- New components: `RootPageManager`, `EmbeddedDatabaseCreator`, `DatabaseEntryManager`
- Enhanced: `MigrationOrchestrator` → `HierarchicalMigrationOrchestrator`
- Modified: All existing components to work with hierarchical structure

## Security Considerations

1. **Root Page Access**: Validate that the integration has write access to the specified root page
2. **Content Clearing**: Warn users that existing root page content will be cleared
3. **Permission Validation**: Check that integration can create pages and databases in the workspace
4. **Input Validation**: Validate root_page_id format and existence before starting migration
5. **Error Exposure**: Avoid exposing sensitive page IDs or content in error messages