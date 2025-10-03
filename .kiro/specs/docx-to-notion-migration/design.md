# Design Document

## Overview

The DOCX to Notion Migration tool is a Python-based command-line application that converts a folder hierarchy of DOCX files into Notion pages while preserving the document structure and folder relationships. The system uses a three-stage pipeline: (1) DOCX to Markdown conversion using MarkItDown, (2) Markdown to Notion blocks transformation using md2notionpage, and (3) Notion page creation using the notion-client library.

The design prioritizes reliability, progress tracking, and graceful error handling to support large-scale migrations. All processing happens locally, eliminating dependencies on external services like Google APIs.

## Development Setup

This project uses **`uv`** for all package management and execution during development.

### Installing uv

```bash
# Install uv if not already installed
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Common Development Commands

```bash
# Create virtual environment
uv venv

# Activate virtual environment
source .venv/bin/activate  # macOS/Linux

# Install dependencies
uv pip install -e ".[dev]"

# Run the application
uv run python -m docx_to_notion.main --source /path/to/docs

# Run tests
uv run pytest

# Format code
uv run black .

# Lint code
uv run ruff check .
```

### Project Dependencies

**Core Dependencies**:
- `markitdown[docx]>=0.1.0` - DOCX to Markdown conversion
- `md2notionpage>=0.1.0` - Markdown to Notion blocks transformation
- `notion-client>=2.0.0` - Notion API client
- `python-dotenv>=1.0.0` - Environment variable management

**Development Dependencies**:
- `pytest>=7.0.0` - Testing framework
- `pytest-mock>=3.10.0` - Mocking for tests
- `responses>=0.23.0` - HTTP mocking
- `black>=23.0.0` - Code formatting
- `ruff>=0.1.0` - Linting

## Architecture

### High-Level Architecture

```mermaid
graph TD
    A[DOCX Folder Structure] --> B[Folder Scanner]
    B --> C[Hierarchy Mapper]
    C --> D[Conversion Queue]
    D --> E[DOCX to Markdown Converter]
    E --> F[Markdown to Notion Blocks]
    F --> G[Notion Page Creator]
    G --> H[Rate Limiter]
    H --> I[Notion API]
    J[Progress Tracker] -.-> E
    J -.-> F
    J -.-> G
    K[Error Handler] -.-> E
    K -.-> F
    K -.-> G
    L[Config Manager] -.-> B
    L -.-> I
```

### Processing Pipeline

1. **Discovery Phase**: Scan folder structure and build a hierarchical map of DOCX files
2. **Conversion Phase**: Convert each DOCX file to Markdown, then to Notion blocks
3. **Upload Phase**: Create Notion pages in hierarchical order with rate limiting
4. **Reporting Phase**: Generate summary report of successes and failures

### Recursive Folder Handling

The system handles recursive folder structures by:

1. **Scanning**: Using `os.walk()` to recursively traverse all subdirectories, creating FileNode objects for both folders and DOCX files
2. **Mapping**: Building a tree structure that preserves parent-child relationships using the `parent_path` attribute
3. **Ordering**: Generating a breadth-first processing order that ensures parents are always created before children
4. **Creating**: For each folder, creating a Notion page that serves as a parent for its contents
5. **Linking**: Using the parent folder's `notion_page_id` when creating child pages

**Example Processing Flow**:
```
Source: /docs/project/phase1/plan.docx

Step 1 - Scan: Create FileNodes
  - FileNode(path="/docs", is_folder=True, depth=0)
  - FileNode(path="/docs/project", is_folder=True, depth=1, parent_path="/docs")
  - FileNode(path="/docs/project/phase1", is_folder=True, depth=2, parent_path="/docs/project")
  - FileNode(path="/docs/project/phase1/plan.docx", is_folder=False, depth=3, parent_path="/docs/project/phase1")

Step 2 - Build Hierarchy: Link nodes into tree

Step 3 - Process in Order:
  1. Create Notion page "docs" (root) → page_id_1
  2. Create Notion page "project" (parent: page_id_1) → page_id_2
  3. Create Notion page "phase1" (parent: page_id_2) → page_id_3
  4. Convert plan.docx and create page (parent: page_id_3) → page_id_4

Result: Nested Notion pages matching folder structure
```

### Key Design Decisions

**Decision 1: Local Processing**
- Rationale: Eliminates network dependencies during conversion, improves reliability
- Trade-off: Cannot leverage cloud-based conversion services

**Decision 2: Three-Stage Pipeline**
- Rationale: Separation of concerns allows for easier debugging and retry logic
- Trade-off: Slightly more memory usage to store intermediate representations

**Decision 3: Parent-First Processing**
- Rationale: Notion requires parent pages to exist before creating children
- Trade-off: Cannot parallelize page creation across hierarchy levels

## Components and Interfaces

### 1. Configuration Manager

**Responsibility**: Load and validate configuration from environment variables and config files

**Interface**:
```python
class ConfigManager:
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with optional config file path"""
        
    def load_config(self) -> Config:
        """Load configuration from env vars and config file"""
        
    def validate_config(self, config: Config) -> bool:
        """Validate required fields are present"""
        
    def get_notion_token(self) -> str:
        """Get Notion API token"""
        
    def get_database_id(self) -> str:
        """Get target Notion database ID"""
        
    def get_batch_size(self) -> int:
        """Get batch processing size (default: 10)"""
        
    def get_retry_limit(self) -> int:
        """Get max retry attempts (default: 3)"""
```

**Configuration Schema**:
```python
@dataclass
class Config:
    notion_token: str
    database_id: str
    source_folder: str
    batch_size: int = 10
    retry_limit: int = 3
    image_upload_mode: str = "notion"  # "notion" or "external"
    external_storage_url: Optional[str] = None
```

### 2. Folder Scanner

**Responsibility**: Recursively scan folder structure and identify DOCX files

**Interface**:
```python
class FolderScanner:
    def __init__(self, root_path: str):
        """Initialize with root folder path"""
        
    def scan(self) -> List[FileNode]:
        """Recursively scan folder structure and return file nodes.
        Uses os.walk() to traverse all subdirectories.
        Creates FileNode for both folders and DOCX files to preserve hierarchy."""
        
    def get_total_file_count(self) -> int:
        """Get total number of DOCX files found"""
```

**Data Structure**:
```python
@dataclass
class FileNode:
    path: str              # Full path to file/folder
    name: str              # File/folder name
    parent_path: Optional[str]  # Path to parent folder (None for root)
    depth: int             # Depth in hierarchy (0 for root)
    is_folder: bool        # True for folders, False for DOCX files
```

**Recursive Scanning Algorithm**:
1. Start at root folder (depth 0)
2. Use `os.walk()` to traverse all subdirectories
3. For each directory encountered:
   - Create a FileNode with `is_folder=True`
   - Track its depth based on path components
4. For each DOCX file encountered:
   - Create a FileNode with `is_folder=False`
   - Link to parent folder via `parent_path`
5. Return flat list of all FileNodes (both folders and files)

### 3. Hierarchy Mapper

**Responsibility**: Build a hierarchical representation of files and folders for Notion

**Interface**:
```python
class HierarchyMapper:
    def __init__(self, file_nodes: List[FileNode]):
        """Initialize with scanned file nodes"""
        
    def build_hierarchy(self) -> HierarchyTree:
        """Build hierarchical tree structure from flat list of FileNodes.
        Links children to parents based on parent_path."""
        
    def get_processing_order(self) -> List[FileNode]:
        """Return files in parent-first, breadth-first order.
        Ensures parent folders/pages are created before children.
        Example order for structure:
          root/
            folder1/
              doc1.docx
              subfolder/
                doc2.docx
            folder2/
              doc3.docx
        Returns: [folder1, doc1.docx, subfolder, doc2.docx, folder2, doc3.docx]"""
```

**Data Structure**:
```python
@dataclass
class HierarchyTree:
    root: TreeNode
    node_map: Dict[str, TreeNode]  # path -> node mapping for quick lookup
    
@dataclass
class TreeNode:
    file_node: FileNode
    children: List[TreeNode]
    notion_page_id: Optional[str] = None  # Set after Notion page creation
```

**Hierarchy Building Algorithm**:
1. Create TreeNode for each FileNode
2. Build `node_map` for O(1) lookups by path
3. Link children to parents using `parent_path`:
   - For each node, find parent in `node_map`
   - Add node to parent's `children` list
4. Identify root nodes (nodes with no parent)
5. Perform breadth-first traversal to generate processing order
6. This ensures parents are always processed before children

**Example Hierarchy**:
```
Source Folder Structure:
/documents/
  ├── project-a/
  │   ├── overview.docx
  │   └── details/
  │       └── specs.docx
  └── project-b/
      └── readme.docx

Notion Page Structure Created:
Database Root
  ├── project-a (page)
  │   ├── overview (page with content)
  │   └── details (page)
  │       └── specs (page with content)
  └── project-b (page)
      └── readme (page with content)
```

### 4. DOCX to Markdown Converter

**Responsibility**: Convert DOCX files to Markdown using MarkItDown

**Interface**:
```python
class DocxToMarkdownConverter:
    def __init__(self):
        """Initialize MarkItDown converter"""
        
    def convert(self, docx_path: str) -> ConversionResult:
        """Convert DOCX file to Markdown"""
        
    def extract_images(self, docx_path: str) -> List[ImageData]:
        """Extract images from DOCX file"""
```

**Data Structure**:
```python
@dataclass
class ConversionResult:
    markdown_content: str
    images: List[ImageData]
    success: bool
    error_message: Optional[str] = None
    
@dataclass
class ImageData:
    filename: str
    data: bytes
    format: str
```

### 5. Markdown to Notion Blocks Transformer

**Responsibility**: Transform Markdown content into Notion block format

**Interface**:
```python
class MarkdownToNotionTransformer:
    def __init__(self):
        """Initialize transformer"""
        
    def transform(self, markdown: str) -> List[Dict]:
        """Transform Markdown to Notion blocks"""
        
    def validate_blocks(self, blocks: List[Dict]) -> bool:
        """Validate blocks conform to Notion API spec"""
```

### 6. Notion Page Creator

**Responsibility**: Create Notion pages with proper hierarchy and content

**Interface**:
```python
class NotionPageCreator:
    def __init__(self, notion_client: Client, database_id: str):
        """Initialize with Notion client and database ID"""
        
    def create_page(
        self, 
        title: str, 
        blocks: List[Dict],
        parent_id: Optional[str] = None
    ) -> str:
        """Create Notion page and return page ID"""
        
    def upload_image(self, image_data: ImageData) -> str:
        """Upload image and return URL"""
```

### 7. Rate Limiter

**Responsibility**: Manage Notion API rate limits (2700 calls per 15 minutes)

**Interface**:
```python
class RateLimiter:
    def __init__(self, max_calls: int = 2700, window_seconds: int = 900):
        """Initialize with rate limit parameters"""
        
    def acquire(self) -> None:
        """Block until a request slot is available"""
        
    def handle_rate_limit_error(self, retry_after: int) -> None:
        """Handle 429 response with Retry-After header"""
        
    def get_remaining_quota(self) -> int:
        """Get remaining API calls in current window"""
```

**Implementation Strategy**:
- Use sliding window algorithm to track API calls
- Implement exponential backoff for 429 responses
- Respect Retry-After header from Notion API
- Conservative approach: limit to 2 requests per second to stay well under limit

### 8. Progress Tracker

**Responsibility**: Track and display migration progress

**Interface**:
```python
class ProgressTracker:
    def __init__(self, total_files: int):
        """Initialize with total file count"""
        
    def update(self, file_name: str, status: str) -> None:
        """Update progress for a file"""
        
    def log_success(self, file_name: str, page_url: str) -> None:
        """Log successful conversion"""
        
    def log_error(self, file_name: str, error: str) -> None:
        """Log conversion error"""
        
    def generate_report(self) -> MigrationReport:
        """Generate final migration report"""
```

**Data Structure**:
```python
@dataclass
class MigrationReport:
    total_files: int
    successful: int
    failed: int
    skipped: int
    failed_files: List[Tuple[str, str]]  # (filename, error)
    duration_seconds: float
```

### 9. Error Handler

**Responsibility**: Centralized error handling and retry logic

**Interface**:
```python
class ErrorHandler:
    def __init__(self, max_retries: int = 3):
        """Initialize with max retry count"""
        
    def handle_conversion_error(
        self, 
        file_path: str, 
        error: Exception
    ) -> ErrorAction:
        """Handle conversion errors"""
        
    def handle_api_error(
        self, 
        error: Exception, 
        attempt: int
    ) -> ErrorAction:
        """Handle Notion API errors with retry logic"""
        
    def should_retry(self, error: Exception, attempt: int) -> bool:
        """Determine if operation should be retried"""
```

**Data Structure**:
```python
@dataclass
class ErrorAction:
    action: str  # "retry", "skip", "abort"
    wait_seconds: int = 0
    message: str = ""
```

### 10. Migration Orchestrator

**Responsibility**: Coordinate the entire migration process

**Interface**:
```python
class MigrationOrchestrator:
    def __init__(self, config: Config):
        """Initialize with configuration"""
        
    def run(self) -> MigrationReport:
        """Execute the full migration pipeline:
        1. Scan source folder recursively
        2. Build hierarchy tree
        3. Get processing order (parent-first)
        4. Process each node in order:
           - For folders: Create empty Notion page
           - For DOCX files: Convert and create page with content
        5. Track notion_page_id for each created page
        6. Use parent's notion_page_id when creating children
        7. Generate final report"""
        
    def _process_folder(self, folder_node: FileNode, parent_page_id: Optional[str]) -> str:
        """Create empty Notion page for folder, return page ID"""
        
    def _process_file(self, file_node: FileNode, parent_page_id: Optional[str]) -> bool:
        """Process DOCX file through conversion pipeline, create Notion page"""
```

**Recursive Processing Flow**:
```
For each node in processing order:
  1. Get parent's notion_page_id from hierarchy tree
  2. If node is folder:
     - Create Notion page with folder name as title
     - Store notion_page_id in tree node
  3. If node is DOCX file:
     - Convert DOCX → Markdown
     - Transform Markdown → Notion blocks
     - Create Notion page with blocks
     - Store notion_page_id in tree node
  4. Children will use this notion_page_id as their parent
```

## Data Models

### File System Models

```python
@dataclass
class FileNode:
    """Represents a file or folder in the source hierarchy"""
    path: str
    name: str
    parent_path: Optional[str]
    depth: int
    is_folder: bool

@dataclass
class TreeNode:
    """Represents a node in the hierarchical tree"""
    file_node: FileNode
    children: List[TreeNode]
    notion_page_id: Optional[str] = None
```

### Conversion Models

```python
@dataclass
class ConversionResult:
    """Result of DOCX to Markdown conversion"""
    markdown_content: str
    images: List[ImageData]
    success: bool
    error_message: Optional[str] = None

@dataclass
class ImageData:
    """Represents an extracted image"""
    filename: str
    data: bytes
    format: str
```

### Notion Models

```python
@dataclass
class NotionPage:
    """Represents a Notion page to be created"""
    title: str
    blocks: List[Dict]
    parent_id: Optional[str]
    file_path: str  # Original DOCX path for tracking
```

### Tracking Models

```python
@dataclass
class ProcessingStatus:
    """Tracks processing status of a file"""
    file_path: str
    status: str  # "pending", "processing", "success", "failed"
    notion_page_id: Optional[str] = None
    error_message: Optional[str] = None
    attempts: int = 0

@dataclass
class MigrationReport:
    """Final migration report"""
    total_files: int
    successful: int
    failed: int
    skipped: int
    failed_files: List[Tuple[str, str]]
    duration_seconds: float
```

## Error Handling

### Error Categories

1. **Configuration Errors**
   - Missing required environment variables
   - Invalid Notion token or database ID
   - Invalid source folder path
   - Action: Fail fast with clear error message

2. **File System Errors**
   - DOCX file not found or inaccessible
   - Permission denied
   - Action: Log error, skip file, continue processing

3. **Conversion Errors**
   - MarkItDown conversion failure
   - Corrupted DOCX file
   - Unsupported DOCX features
   - Action: Log error, skip file, continue processing

4. **Transformation Errors**
   - Invalid Markdown syntax
   - Unsupported Markdown features
   - Action: Log warning, use fallback conversion, continue

5. **API Errors**
   - Rate limit (429): Wait and retry with exponential backoff
   - Authentication (401): Fail fast with clear message
   - Not found (404): Log error, skip file
   - Server error (500): Retry with exponential backoff
   - Network timeout: Retry with exponential backoff

### Retry Strategy

```python
def exponential_backoff(attempt: int, base_delay: float = 1.0) -> float:
    """Calculate backoff delay: base_delay * 2^attempt"""
    return base_delay * (2 ** attempt)
```

**Retry Rules**:
- Max 3 retry attempts for transient errors
- Exponential backoff: 1s, 2s, 4s
- Respect Retry-After header for 429 responses
- No retry for permanent errors (401, 404, invalid data)

### Error Logging

All errors logged with:
- Timestamp
- File path
- Operation (conversion, transformation, upload)
- Error type and message
- Stack trace for unexpected errors

## Testing Strategy

### Unit Tests

1. **Configuration Manager Tests**
   - Test loading from environment variables
   - Test loading from config file
   - Test validation of required fields
   - Test default value handling

2. **Folder Scanner Tests**
   - Test scanning flat folder structure
   - Test scanning nested folders
   - Test filtering DOCX files
   - Test handling empty folders

3. **Hierarchy Mapper Tests**
   - Test building tree from file nodes
   - Test parent-first ordering
   - Test depth calculation

4. **Converter Tests**
   - Test DOCX to Markdown conversion
   - Test image extraction
   - Test error handling for corrupted files

5. **Transformer Tests**
   - Test Markdown to Notion blocks
   - Test handling various Markdown features
   - Test block validation

6. **Rate Limiter Tests**
   - Test request throttling
   - Test sliding window algorithm
   - Test 429 response handling

7. **Error Handler Tests**
   - Test retry logic
   - Test exponential backoff calculation
   - Test error categorization

### Integration Tests

1. **End-to-End Pipeline Test**
   - Test complete migration of sample folder
   - Verify Notion pages created correctly
   - Verify hierarchy preserved

2. **Rate Limiting Integration Test**
   - Test handling of actual rate limits
   - Verify backoff and retry behavior

3. **Error Recovery Test**
   - Test recovery from transient failures
   - Verify failed files tracked correctly

### Test Data

- Sample DOCX files with various content types
- Nested folder structure (3-4 levels deep)
- Files with images, tables, formatting
- Corrupted DOCX file for error testing
- Mock Notion API responses

### Testing Tools

- pytest for test framework
- pytest-mock for mocking
- responses library for HTTP mocking
- tempfile for temporary test directories

## Dependencies

### Package Management

This project uses `uv` for fast, reliable Python package management and execution. All dependencies are managed through `pyproject.toml` and installed/run using `uv` commands.

### Core Dependencies

```toml
[project]
dependencies = [
    "markitdown[docx]>=0.1.0",
    "md2notionpage>=0.1.0",
    "notion-client>=2.0.0",
    "python-dotenv>=1.0.0",
]
```

### Development Dependencies

```toml
[project.optional-dependencies]
dev = [
    "pytest>=7.0.0",
    "pytest-mock>=3.10.0",
    "responses>=0.23.0",
    "black>=23.0.0",
    "ruff>=0.1.0",
]
```

### Installation Commands

```bash
# Install dependencies using uv
uv pip install -e .

# Install with development dependencies
uv pip install -e ".[dev]"

# Run the application using uv
uv run python -m docx_to_notion.main

# Run tests using uv
uv run pytest
```

## Configuration

### Environment Variables

```bash
# Required
NOTION_SECRET=secret_xxxxxxxxxxxxx
NOTION_DATABASE_ID=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
SOURCE_FOLDER=/path/to/docx/files

# Optional
BATCH_SIZE=10
RETRY_LIMIT=3
IMAGE_UPLOAD_MODE=notion  # or "external"
EXTERNAL_STORAGE_URL=https://example.com/images/
LOG_LEVEL=INFO
```

### Config File (Optional)

```json
{
  "notion_token": "secret_xxxxxxxxxxxxx",
  "database_id": "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "source_folder": "/path/to/docx/files",
  "batch_size": 10,
  "retry_limit": 3,
  "image_upload_mode": "notion"
}
```

## Performance Considerations

### Rate Limiting

- Notion API limit: 2700 calls per 15 minutes (3 per second average)
- Conservative approach: 2 requests per second
- Expected throughput: ~7,200 pages per hour (with overhead)

### Memory Usage

- Process files in batches to limit memory footprint
- Stream large DOCX files rather than loading entirely
- Clear intermediate data after each file

### Optimization Opportunities

1. **Parallel Processing**: Process multiple files in parallel up to rate limit
2. **Caching**: Cache parent page IDs to avoid lookups
3. **Batch API Calls**: Use Notion's batch endpoints where available
4. **Resume Capability**: Save progress to allow resuming interrupted migrations

## Security Considerations

1. **API Token Storage**: Store Notion token in environment variables, never in code
2. **Input Validation**: Validate all file paths to prevent directory traversal
3. **Error Messages**: Avoid exposing sensitive information in error logs
4. **Rate Limiting**: Prevent abuse by respecting API limits
5. **File Access**: Validate DOCX files before processing to prevent malicious content
