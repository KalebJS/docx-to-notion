# DOCX to Notion Indexer

A Python-based document migration tool that systematically converts Microsoft Word documents (.docx) to Notion pages while preserving directory structure and document formatting.

## Overview

The DOCX to Notion Indexer helps teams migrate documentation from file systems to Notion by:

- **Directory Indexing**: Recursively scans directories to catalog all files and identify DOCX documents
- **Document Processing**: Extracts content from DOCX files and creates structured Notion pages
- **Hierarchy Preservation**: Maintains original folder structure by creating corresponding parent pages
- **Progress Tracking**: Uses SQLite database to track processing status and enable resumable operations
- **MCP Integration**: Leverages Model Context Protocol servers for Notion API and Word document processing

## Features

- ✅ One-by-one document processing to manage AI context constraints
- ✅ Graceful error handling with detailed logging and status reporting
- ✅ CLI interface with progress indicators and user prompts
- ✅ Configurable processing options (batch size, retries, timeouts)
- ✅ Support for dry-run mode and existing file skipping
- ✅ Comprehensive configuration management with validation
- ✅ Async/await architecture for concurrent operations

## Quick Start

### Prerequisites

- Python 3.13 or higher
- UV package manager (recommended) or pip
- Notion integration token
- Internet connection for Notion MCP server

### Installation

1. **Clone and install dependencies:**

    ```bash
    git clone <repository-url>
    cd docx-notion-indexer
    uv sync
    ```

2. **Run automated setup:**

    ```bash
    uv run python scripts/setup.py
    ```

3. **Start processing:**
    ```bash
    uv run python main.py /path/to/docx/files your-notion-page-id
    ```

## Usage

### Basic Usage

```bash
# Process all DOCX files in a directory
uv run python main.py /path/to/documents notion-page-id

# Use custom configuration file
uv run python main.py --config config.prod.yaml /path/to/documents notion-page-id

# Dry run to see what would be processed
uv run python main.py --dry-run /path/to/documents notion-page-id

# Enable debug logging
uv run python main.py --log-level DEBUG /path/to/documents notion-page-id
```

### Command Line Options

```
Usage: main.py [OPTIONS] INPUT_PATH NOTION_PAGE_ID

Arguments:
  INPUT_PATH      Directory to scan for DOCX files
  NOTION_PAGE_ID  Target Notion page ID (parent for created pages)

Options:
  --log-level [DEBUG|INFO|WARNING|ERROR]  Set logging level (default: INFO)
  --config PATH                           Path to configuration file (YAML/JSON)
  --database-path PATH                    Path to SQLite database file
  --dry-run                              Show what would be processed
  --validate-env                         Validate environment variables and exit
  -h, --help                             Show help message
```

### Environment Variables

Create a `.env` file in your project root:

```bash
# Required
NOTION_API_KEY=ntn_your_notion_integration_token_here

# Optional (with defaults)
WORD_MCP_SERVER_URL=http://localhost:3000/mcp/
NOTION_MCP_SERVER_URL=https://mcp.notion.com/mcp
DATABASE_PATH=indexer.db
LOG_LEVEL=INFO
DEBUG=false
```

## Configuration

### Configuration File

Create a `config.yaml` file for advanced settings:

```yaml
# Core settings
log_level: INFO
debug: false
dry_run: false

# MCP server configurations
mcp_servers:
    word:
        name: word
        transport: streamable_http
        url: http://localhost:3000/mcp/
        headers:
            Content-Type: application/json
        enabled: true
        timeout: 30
        retry_attempts: 3

    notion:
        name: notion
        transport: streamable_http
        url: https://mcp.notion.com/mcp
        headers:
            Content-Type: application/json
            Authorization: Bearer ${NOTION_API_KEY}
        enabled: true
        timeout: 30
        retry_attempts: 3

# Database settings
database:
    path: indexer.db
    backup_enabled: true
    backup_interval: 3600
    max_connections: 10
    connection_timeout: 30

# Processing behavior
processing:
    batch_size: 1
    max_retries: 3
    retry_delay: 2.0
    timeout: 300
    skip_existing: true
    preserve_hierarchy: true
```

### Getting Notion API Key

1. Go to [Notion Developers](https://developers.notion.com/)
2. Create a new integration
3. Copy the "Internal Integration Token"
4. Add it to your `.env` file as `NOTION_API_KEY`
5. Share your target Notion page with the integration

## Examples

### Basic Document Migration

```bash
# Migrate all DOCX files from a documentation folder
uv run python main.py ~/Documents/CompanyDocs abc123-def456-ghi789

# Output:
# Configuration:
#   Input Directory: /Users/you/Documents/CompanyDocs
#   Target Notion Page: abc123-def456-ghi789
#   Database Path: indexer.db
#   Log Level: INFO
#   Debug Mode: False
#   MCP Servers:
#     word: http://localhost:3000/mcp/ (enabled)
#     notion: https://mcp.notion.com/mcp (enabled)
#
# Indexing: 15 files found - Scanning: CompanyDocs/Policies
# Progress: [██████████████████████████████] 15/15 (100.0%)
#
# ============================================================
# PROCESSING SUMMARY
# ============================================================
# Total Files Scanned: 15
# Successfully Processed: 12
# Failed: 1
# Skipped (non-DOCX): 2
# Pending: 0
# Total Processing Time: 45.32 seconds
# Average Time per File: 3.78 seconds
# Success Rate: 92.3%
# ============================================================
```

### Development Workflow

```bash
# Validate environment setup
uv run python main.py --validate-env

# Test with dry run first
uv run python main.py --dry-run ~/test-docs notion-page-id

# Process with debug logging
uv run python main.py --log-level DEBUG ~/test-docs notion-page-id

# Use custom database location
uv run python main.py --database-path /tmp/test.db ~/test-docs notion-page-id
```

### Production Deployment

```bash
# Use production configuration
uv run python main.py --config config.prod.yaml /data/documents notion-page-id

# With custom logging and database
uv run python main.py \
  --config config.prod.yaml \
  --log-level WARNING \
  --database-path /var/lib/indexer/prod.db \
  /data/documents notion-page-id
```

## Development

### Setup Development Environment

```bash
# Install dependencies
uv sync

# Install MCP servers
./scripts/install_mcp_servers.sh

# Validate setup
uv run python scripts/setup.py --validate
```

### Running Tests

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=src

# Run specific test categories
uv run pytest tests/test_*_integration.py  # Integration tests
uv run pytest tests/test_*.py -k "not integration"  # Unit tests

# Run with verbose output
uv run pytest -v

# Stop on first failure
uv run pytest -x
```

### Project Structure

```
src/
├── cli/                    # Command-line interface
├── config/                 # Configuration management
├── models/                 # Data models and schemas
├── services/               # Core business logic
│   ├── database.py         # SQLite operations
│   ├── indexer.py          # Directory scanning
│   ├── mcp_client.py       # MCP server connections
│   ├── orchestrator.py     # AI coordination
│   ├── processor.py        # Document processing
│   └── scanner.py          # File system operations
└── main_runner.py          # Application orchestration
```

## Troubleshooting

### Common Issues

#### "NOTION_API_KEY is not set"

```bash
# Check environment variables
uv run python main.py --validate-env

# Create .env file from template
cp .env.template .env
# Edit .env with your API key
```

#### "Word MCP server not accessible"

```bash
# Check if server is running
curl http://localhost:3000/mcp/

# Install and start MCP servers
./scripts/install_mcp_servers.sh
```

#### "Configuration validation failed"

```bash
# Validate configuration
uv run python scripts/setup.py --validate

# Create configuration template
uv run python scripts/setup.py --config-template
```

### Debug Mode

Enable detailed logging:

```bash
# Environment variable
export LOG_LEVEL=DEBUG
export DEBUG=true

# Command line option
uv run python main.py --log-level DEBUG /path/to/docs notion-page-id

# Configuration file
echo "log_level: DEBUG\ndebug: true" >> config.yaml
```

### Database Issues

```bash
# Check database permissions
ls -la indexer.db

# Use custom database location
uv run python main.py --database-path /tmp/test.db /path/to/docs notion-page-id

# Reset database (caution: loses progress)
rm indexer.db
```

## Architecture

### Service Layer Pattern

- **CLI Interface**: User interaction and argument parsing
- **Configuration Manager**: Centralized configuration with validation
- **Database Manager**: SQLite operations with async support
- **MCP Client Manager**: Model Context Protocol server connections
- **Directory Scanner**: File system operations and indexing
- **Document Processor**: DOCX content extraction and processing
- **Assistant Orchestrator**: AI workflow coordination

### Technology Stack

- **Package Manager**: UV (Python package manager)
- **CLI Framework**: Click 8.0+ for command-line interface
- **Database**: SQLAlchemy 2.0+ with aiosqlite for async SQLite
- **AI Integration**: LangChain 0.3.27+ with LangGraph 0.6.7+
- **HTTP Client**: httpx 0.28.1+ for API calls
- **Configuration**: PyYAML 6.0.2+ for YAML parsing
- **Testing**: pytest 7.0+ with pytest-asyncio 0.21+

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Run the test suite
6. Submit a pull request

## License

[Add your license information here]

## Support

For issues and questions:

1. Check the [troubleshooting section](#troubleshooting)
2. Review the [configuration documentation](docs/CONFIGURATION.md)
3. Check the [setup guide](docs/SETUP.md)
4. Open an issue with detailed error messages and configuration (redact sensitive data)
