# Implementation Plan

- [x] 1. Set up project structure and dependencies
  - Create pyproject.toml with project metadata and core dependencies (markitdown, md2notionpage, notion-client, python-dotenv)
  - Add development dependencies (pytest, pytest-mock, responses, black, ruff)
  - Create directory structure: src/docx_to_notion/ with subdirectories for models, services, and utils
  - Create __init__.py files for package structure
  - Use `uv venv` to create virtual environment
  - Use `uv pip install -e ".[dev]"` to install dependencies
  - _Requirements: 8.1, 8.2_

- [x] 2. Implement configuration management
  - [x] 2.1 Create Config data model
    - Write Config dataclass with all configuration fields (notion_token, database_id, source_folder, etc.)
    - Add default values for optional fields
    - _Requirements: 8.1, 8.2, 8.3_
  
  - [x] 2.2 Implement ConfigManager class
    - Write load_config() method to read from environment variables and optional config file
    - Implement validate_config() to check required fields are present
    - Add getter methods for each config value
    - Handle missing configuration with clear error messages
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5_

- [ ] 3. Implement data models
  - [ ] 3.1 Create file system models
    - Write FileNode dataclass with path, name, parent_path, depth, is_folder fields
    - Write TreeNode dataclass with file_node, children, notion_page_id fields
    - Write HierarchyTree dataclass with root and node_map
    - _Requirements: 1.1, 1.2, 1.3_
  
  - [ ] 3.2 Create conversion models
    - Write ConversionResult dataclass for DOCX conversion results
    - Write ImageData dataclass for extracted images
    - Write NotionPage dataclass for page creation
    - _Requirements: 2.1, 2.2, 2.3_
  
  - [ ] 3.3 Create tracking models
    - Write ProcessingStatus dataclass for tracking file processing
    - Write MigrationReport dataclass for final report
    - Write ErrorAction dataclass for error handling decisions
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

- [ ] 4. Implement folder scanning
  - [ ] 4.1 Create FolderScanner class
    - Implement __init__ to accept root_path
    - Write scan() method using os.walk() to recursively traverse directories
    - Create FileNode for each folder encountered (is_folder=True)
    - Create FileNode for each .docx file encountered (is_folder=False)
    - Calculate depth based on path components relative to root
    - Set parent_path for each node based on directory structure
    - Implement get_total_file_count() to count DOCX files
    - _Requirements: 1.1, 1.2, 1.3, 1.4_

- [ ] 5. Implement hierarchy mapping
  - [ ] 5.1 Create HierarchyMapper class
    - Implement __init__ to accept list of FileNodes
    - Write build_hierarchy() to construct tree structure from flat list
    - Create node_map dictionary for O(1) lookups by path
    - Link children to parents using parent_path attribute
    - Identify root nodes (nodes with no parent)
    - _Requirements: 1.2, 1.3, 1.4_
  
  - [ ] 5.2 Implement processing order generation
    - Write get_processing_order() using breadth-first traversal
    - Ensure parents appear before children in the list
    - Handle multiple root nodes if present
    - _Requirements: 1.4, 1.5_

- [ ] 6. Implement DOCX to Markdown conversion
  - [ ] 6.1 Create DocxToMarkdownConverter class
    - Implement __init__ to initialize MarkItDown converter
    - Write convert() method to convert DOCX file to Markdown
    - Handle conversion errors and return ConversionResult with success flag
    - Extract text content from conversion result
    - _Requirements: 2.1, 2.2, 2.4_
  
  - [ ] 6.2 Implement image extraction
    - Write extract_images() method to get images from DOCX
    - Create ImageData objects for each extracted image
    - Handle cases where no images are present
    - _Requirements: 2.3, 7.1_

- [ ] 7. Implement Markdown to Notion blocks transformation
  - [ ] 7.1 Create MarkdownToNotionTransformer class
    - Implement __init__ to initialize transformer
    - Write transform() method using md2notionpage library
    - Convert Markdown string to list of Notion block dictionaries
    - Handle transformation errors gracefully
    - _Requirements: 3.1, 3.2, 3.3_
  
  - [ ] 7.2 Add block validation
    - Write validate_blocks() to check block structure conforms to Notion API
    - Verify required fields are present in each block
    - Log warnings for potentially problematic blocks
    - _Requirements: 3.4, 3.5_

- [ ] 8. Implement rate limiting
  - [ ] 8.1 Create RateLimiter class
    - Implement __init__ with configurable max_calls and window_seconds
    - Use sliding window algorithm to track API calls over time
    - Store timestamps of recent requests in a deque
    - _Requirements: 5.1, 5.2_
  
  - [ ] 8.2 Implement rate limit enforcement
    - Write acquire() method that blocks until request slot is available
    - Remove expired timestamps from tracking window
    - Sleep if necessary to stay under rate limit (2 requests per second)
    - _Requirements: 5.1, 5.2_
  
  - [ ] 8.3 Handle rate limit errors
    - Write handle_rate_limit_error() to process 429 responses
    - Respect Retry-After header value from API
    - Implement exponential backoff for retries
    - Write get_remaining_quota() to check available requests
    - _Requirements: 5.1, 5.2, 5.3_

- [ ] 9. Implement Notion page creation
  - [ ] 9.1 Create NotionPageCreator class
    - Implement __init__ with notion_client and database_id
    - Store reference to rate limiter
    - _Requirements: 4.1, 4.2_
  
  - [ ] 9.2 Implement page creation
    - Write create_page() method to create Notion page
    - Set title property from provided title
    - Set parent to database_id or parent page_id
    - Add blocks as children of the page
    - Use rate limiter before each API call
    - Return created page ID
    - Handle API errors and log them
    - _Requirements: 4.2, 4.3, 4.4, 4.5, 4.6_
  
  - [ ] 9.3 Implement image upload
    - Write upload_image() method for Notion image upload
    - Handle external storage option if configured
    - Return image URL for embedding in blocks
    - _Requirements: 7.2, 7.3, 7.4_

- [ ] 10. Implement error handling
  - [ ] 10.1 Create ErrorHandler class
    - Implement __init__ with max_retries configuration
    - Define error categories (config, filesystem, conversion, API)
    - _Requirements: 5.3, 5.4_
  
  - [ ] 10.2 Implement error handling methods
    - Write handle_conversion_error() for DOCX conversion failures
    - Write handle_api_error() for Notion API errors with retry logic
    - Implement should_retry() to determine if error is retryable
    - Calculate exponential backoff delays (1s, 2s, 4s)
    - Return ErrorAction with action type (retry, skip, abort)
    - _Requirements: 5.3, 5.4, 5.5_

- [ ] 11. Implement progress tracking
  - [ ] 11.1 Create ProgressTracker class
    - Implement __init__ with total_files count
    - Initialize counters for successful, failed, skipped files
    - Create list to track failed files with error messages
    - Store start time for duration calculation
    - _Requirements: 6.1, 6.2_
  
  - [ ] 11.2 Implement tracking methods
    - Write update() to log current progress (e.g., "Processing 5/100")
    - Write log_success() to record successful conversion with page URL
    - Write log_error() to record failed conversion with error details
    - Add failed files to tracking list
    - _Requirements: 6.2, 6.3, 6.4_
  
  - [ ] 11.3 Implement report generation
    - Write generate_report() to create MigrationReport
    - Calculate duration from start time
    - Include all counters and failed file list
    - Format report for display
    - _Requirements: 6.5_

- [ ] 12. Implement migration orchestrator
  - [ ] 12.1 Create MigrationOrchestrator class
    - Implement __init__ to accept Config and initialize all components
    - Create instances of all service classes (scanner, mapper, converter, etc.)
    - Initialize Notion client with token from config
    - _Requirements: 1.1, 2.1, 4.1_
  
  - [ ] 12.2 Implement folder processing
    - Write _process_folder() to create empty Notion page for folder
    - Use folder name as page title
    - Pass parent_page_id if folder has parent
    - Return created page ID
    - Store page ID in tree node for children to use
    - _Requirements: 1.2, 1.3, 4.4_
  
  - [ ] 12.3 Implement file processing
    - Write _process_file() to handle DOCX file conversion
    - Call DocxToMarkdownConverter to convert DOCX
    - Call MarkdownToNotionTransformer to create blocks
    - Call NotionPageCreator to create page with blocks
    - Pass parent_page_id from parent folder
    - Handle errors using ErrorHandler
    - Update ProgressTracker with results
    - Return success/failure boolean
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.2, 3.3, 4.5_
  
  - [ ] 12.4 Implement main run method
    - Write run() to orchestrate entire migration
    - Call FolderScanner to scan source folder
    - Call HierarchyMapper to build tree and get processing order
    - Initialize ProgressTracker with total file count
    - Iterate through nodes in processing order
    - For each folder node, call _process_folder()
    - For each file node, call _process_file()
    - Track notion_page_id for each created page in tree
    - Generate and return final MigrationReport
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 6.1, 6.5_

- [ ] 13. Create command-line interface
  - [ ] 13.1 Create CLI entry point
    - Write main.py with argument parser
    - Add arguments for source folder, config file path
    - Add optional arguments for batch size, retry limit
    - Parse command-line arguments
    - _Requirements: 8.1, 8.4_
  
  - [ ] 13.2 Implement CLI execution
    - Load configuration using ConfigManager
    - Validate configuration and fail fast if invalid
    - Create MigrationOrchestrator instance
    - Call run() method to start migration
    - Display progress updates to console
    - Print final MigrationReport
    - Handle keyboard interrupt gracefully
    - Exit with appropriate status code
    - _Requirements: 8.1, 8.2, 8.3, 8.5, 6.1, 6.5_

- [ ] 14. Add logging infrastructure
  - Write logging configuration with file and console handlers
  - Set log levels based on config (INFO, DEBUG, ERROR)
  - Format log messages with timestamp, level, and message
  - Log all errors with context (file path, operation)
  - Log progress updates at INFO level
  - _Requirements: 5.4, 6.2, 6.3, 6.4_

- [ ] 15. Create example configuration files
  - Write .env.example with all environment variables
  - Create config.json.example with sample configuration
  - Add comments explaining each configuration option
  - Document required vs optional settings
  - _Requirements: 8.1, 8.2, 8.4_

- [ ] 16. Write README documentation
  - Document installation instructions
  - Explain how to set up Notion API token and database
  - Provide usage examples for CLI
  - Document configuration options
  - Include troubleshooting section
  - Add examples of folder structure handling
  - _Requirements: 8.1, 8.2, 8.3_
