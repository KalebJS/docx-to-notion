# Design Document

## Overview

The DOCX to Notion Indexer is a Python application that systematically migrates Microsoft Word documents to Notion while preserving both directory hierarchy and document structure. The system uses a SQLite database for progress tracking, integrates with MCP servers through LangChain for document processing, and implements a one-at-a-time processing approach to manage memory and context constraints.

## Architecture

The system follows a modular architecture with clear separation of concerns:

```mermaid
graph TB
    A[CLI Interface] --> B[Indexer Service]
    A --> C[Processor Service]
    B --> D[File Scanner]
    B --> E[Database Manager]
    C --> F[Assistant Orchestrator]
    F --> G[MCP Client Manager]
    G --> H[Word MCP Server]
    G --> I[Notion MCP Server]
    F --> J[AI Assistant]
    E --> K[(SQLite Database)]
    
    subgraph "External Services"
        H
        I
        J
    end
```

## Components and Interfaces

### 1. CLI Interface (`cli.py`)
**Purpose:** Entry point for user interaction and configuration
**Responsibilities:**
- Parse command line arguments (input directory, target Notion page)
- Validate input parameters
- Orchestrate the indexing and processing workflow
- Display progress and results

**Interface:**
```python
class CLIInterface:
    def run(self, input_path: str, notion_page_id: str) -> None
    def validate_inputs(self, input_path: str, notion_page_id: str) -> bool
    def display_progress(self, current: int, total: int) -> None
```

### 2. File Scanner (`scanner.py`)
**Purpose:** Recursively scan directory structure and identify DOCX files
**Responsibilities:**
- Traverse directory tree
- Identify file types
- Extract relative path structure
- Return structured file information

**Interface:**
```python
class FileScanner:
    def scan_directory(self, root_path: str) -> List[FileInfo]
    def is_docx_file(self, file_path: str) -> bool
    def get_relative_structure(self, file_path: str, root_path: str) -> str
```

### 3. Database Manager (`database.py`)
**Purpose:** Manage SQLite database for tracking processing status
**Responsibilities:**
- Create and maintain database schema
- Store file index with metadata
- Track processing status
- Provide query interface for unprocessed files

**Interface:**
```python
class DatabaseManager:
    def initialize_database(self) -> None
    def insert_files(self, files: List[FileInfo]) -> None
    def get_next_unprocessed_file(self) -> Optional[FileInfo]
    def update_file_status(self, file_id: int, status: ProcessingStatus) -> None
    def get_processing_summary(self) -> ProcessingSummary
```

### 4. MCP Client Manager (`mcp_client.py`)
**Purpose:** Manage connections to multiple MCP servers and provide tools to assistant
**Responsibilities:**
- Initialize MultiServerMCPClient with Word and Notion MCP server configurations
- Handle authentication and connection management with custom headers
- Provide MCP tools to the assistant for document processing
- Implement retry logic and error handling
- Manage server lifecycle and cleanup

**Interface:**
```python
class MCPClientManager:
    def initialize_client(self) -> MultiServerMCPClient
    def get_tools_for_assistant(self) -> List[Tool]
    def get_session(self, server_name: str) -> AsyncContextManager[ClientSession]
    def test_connections(self) -> bool
    def cleanup_connections(self) -> None
    def create_server_config(self) -> Dict[str, Dict[str, Any]]
```

### 5. Assistant Orchestrator (`orchestrator.py`)
**Purpose:** Coordinate with AI assistant to process documents using MCP tools
**Responsibilities:**
- Prepare prompts for the assistant with document context
- Provide MCP tools to the assistant for Word and Notion operations
- Handle assistant responses and tool calls
- Manage conversation context and memory limits
- Reset context between documents

**Interface:**
```python
class AssistantOrchestrator:
    def process_document_with_assistant(self, file_info: FileInfo, parent_notion_id: str) -> ProcessingResult
    def create_processing_prompt(self, file_path: str, parent_id: str) -> str
    def handle_assistant_response(self, response: Any) -> ProcessingResult
    def reset_context(self) -> None
```

### 6. Processor Service (`processor.py`)
**Purpose:** Orchestrate the document processing workflow
**Responsibilities:**
- Get next unprocessed document from database
- Coordinate with Assistant Orchestrator for processing
- Handle processing errors and retries
- Update database status
- Manage one-at-a-time processing flow

**Interface:**
```python
class ProcessorService:
    def process_next_document(self) -> ProcessingResult
    def handle_processing_error(self, error: Exception, file_info: FileInfo) -> None
    def create_notion_hierarchy(self, file_path: str) -> str
    def delegate_to_assistant(self, file_info: FileInfo, parent_id: str) -> ProcessingResult
```

## Data Models

### FileInfo
```python
@dataclass
class FileInfo:
    id: Optional[int]
    file_path: str
    relative_path: str
    file_type: str
    size: int
    status: ProcessingStatus
    created_at: datetime
    processed_at: Optional[datetime]
    error_message: Optional[str]
```

### ProcessingResult
```python
@dataclass
class ProcessingResult:
    success: bool
    notion_page_id: Optional[str]
    error_message: Optional[str]
    processing_time: float
```

### AssistantPrompt
```python
@dataclass
class AssistantPrompt:
    instruction: str
    file_path: str
    parent_notion_id: str
    available_tools: List[str]
```

### ProcessingStatus
```python
class ProcessingStatus(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
```

## Error Handling

### Connection Errors
- **MCP Server Unavailable:** Graceful shutdown with clear error message
- **Authentication Failures:** Prompt for credential verification
- **Network Timeouts:** Implement exponential backoff retry logic

### Processing Errors
- **File Access Issues:** Log error and mark file as failed
- **Parsing Failures:** Attempt fallback parsing methods
- **Notion API Errors:** Retry with rate limiting, escalate if persistent

### Data Integrity
- **Database Corruption:** Implement backup and recovery mechanisms
- **Partial Processing:** Resume capability from last successful state
- **Duplicate Prevention:** Check for existing Notion pages before creation

## Testing Strategy

### Unit Tests
- **File Scanner:** Test directory traversal and file type detection
- **Assistant Orchestrator:** Test prompt generation and response handling
- **MCP Client Manager:** Test tool provisioning and connection management
- **Database Manager:** Test CRUD operations and status tracking

### Integration Tests
- **MCP Integration:** Test connections to both Word and Notion MCP servers
- **Assistant Integration:** Test assistant tool usage with mock responses
- **End-to-End Processing:** Test complete workflow with sample documents
- **Error Scenarios:** Test handling of various failure conditions

### Test Data
- **Sample Directory Structure:** Create test directories with various DOCX files
- **Mock MCP Servers:** Implement mock servers for isolated testing
- **Database Fixtures:** Prepare test databases with known states

### Performance Tests
- **Large Directory Handling:** Test with directories containing many files
- **Memory Usage:** Monitor memory consumption during processing
- **Processing Speed:** Benchmark document conversion rates

## Configuration Management

### Environment Variables
```python
NOTION_API_KEY: str  # Notion integration token (passed as header)
WORD_MCP_SERVER_URL: str  # Word MCP server endpoint (streamable HTTP)
NOTION_MCP_SERVER_URL: str  # Notion MCP server endpoint (streamable HTTP)
DATABASE_PATH: str  # SQLite database file path
LOG_LEVEL: str  # Logging verbosity level
```

### MCP Server Configuration
```python
server_config = {
    "word": {
        "transport": "streamable_http",
        "url": "http://localhost:3000/mcp/",  # Default port for Word MCP server
        "headers": {
            "Content-Type": "application/json"
        }
    },
    "notion": {
        "transport": "streamable_http", 
        "url": "https://mcp.notion.com/mcp",  # Official Notion MCP endpoint
        "headers": {
            "Authorization": f"Bearer {NOTION_API_KEY}",
            "Content-Type": "application/json"
        }
    }
}
```

### Alternative Notion MCP Configurations
```python
# Option 1: Official Notion MCP (Streamable HTTP)
"notion": {
    "transport": "streamable_http",
    "url": "https://mcp.notion.com/mcp"
}

# Option 2: Official Notion MCP (SSE)
"notion": {
    "transport": "sse",
    "url": "https://mcp.notion.com/sse"
}

# Option 3: Local Notion MCP Server (if using open-source version)
"notion": {
    "command": "npx",
    "args": ["-y", "mcp-remote", "https://mcp.notion.com/mcp"],
    "transport": "stdio"
}
```

### Word MCP Server Setup
```bash
# Start Word MCP server locally
cd /path/to/Office-Word-MCP-Server
python word_mcp_server.py --port 3000

# Or using uvx (if available)
uvx --from office-word-mcp-server word_mcp_server --port 3000
```
```

### Configuration File Support
- Support for JSON/YAML configuration files
- Override environment variables with config file values
- Validation of configuration parameters

## Deployment Considerations

### Dependencies
- **Core:** Python 3.13+, SQLite, langchain-mcp-adapters
- **MCP Servers:** Notion MCP (streamable HTTP), Microsoft Office Word MCP (streamable HTTP)
- **Additional:** Click for CLI, SQLAlchemy for database ORM, asyncio for async operations

### Installation
- Use UV for dependency management and virtual environment
- Provide clear installation instructions for MCP servers
- Include configuration templates and examples

### Monitoring
- Comprehensive logging with configurable levels
- Progress tracking and status reporting
- Error aggregation and reporting capabilities