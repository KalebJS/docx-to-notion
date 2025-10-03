# DOCX to Notion Migration Tool

A Python command-line tool that migrates DOCX documents to Notion pages while preserving your folder hierarchy. The tool recursively scans a folder structure, converts DOCX files to Markdown, transforms them into Notion blocks, and creates corresponding Notion pages with proper parent-child relationships.

## Features

- 📁 **Preserves Folder Structure**: Maintains your document hierarchy in Notion
- 🔄 **Batch Processing**: Efficiently handles large document sets
- 🔁 **Automatic Retry**: Handles transient failures with exponential backoff
- 📊 **Progress Tracking**: Real-time progress updates and detailed reports
- 🖼️ **Image Support**: Extracts and uploads images from DOCX files
- ⚡ **Rate Limiting**: Respects Notion API limits automatically
- 🛡️ **Error Handling**: Graceful error handling with detailed logging

## Table of Contents

- [Installation](#installation)
- [Notion Setup](#notion-setup)
- [Configuration](#configuration)
- [Usage](#usage)
- [Folder Structure Handling](#folder-structure-handling)
- [Troubleshooting](#troubleshooting)
- [Development](#development)
- [License](#license)

## Installation

This project uses [uv](https://github.com/astral-sh/uv) for fast, reliable Python package management.

### Prerequisites

- Python 3.13 or higher
- uv package manager

### Install uv

```bash
# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

# Or with pip
pip install uv
```

### Install the Tool

```bash
# Clone the repository
git clone <repository-url>
cd docx-to-notion

# Create virtual environment
uv venv

# Activate virtual environment
source .venv/bin/activate  # macOS/Linux
# or
.venv\Scripts\activate  # Windows

# Install the package
uv pip install -e .

# For development (includes testing and linting tools)
uv pip install -e ".[dev]"
```

## Notion Setup

Before using the tool, you need to set up a Notion integration and prepare your workspace.

### Step 1: Create a Notion Integration

1. Go to [https://www.notion.so/my-integrations](https://www.notion.so/my-integrations)
2. Click **"+ New integration"**
3. Give it a name (e.g., "DOCX Migration Tool")
4. Select the workspace where you want to create pages
5. Click **"Submit"**
6. Copy the **"Internal Integration Token"** (starts with `secret_`)
   - ⚠️ Keep this token secure! It provides access to your Notion workspace

### Step 2: Create a Target Database

1. In Notion, create a new database (or use an existing one)
2. This database will be the parent container for your migrated documents
3. Open the database as a full page
4. Copy the database ID from the URL:
   ```
   https://notion.so/workspace/DATABASE_ID?v=...
                              ^^^^^^^^^^^^^^^^
                              Copy this 32-character ID
   ```

### Step 3: Share the Database with Your Integration

1. Open your target database in Notion
2. Click the **"..."** menu in the top right
3. Scroll down and click **"Add connections"**
4. Search for your integration name and select it
5. Click **"Confirm"**

Your integration now has permission to create pages in this database!

## Configuration

The tool can be configured using environment variables or a JSON configuration file.

### Option 1: Environment Variables (Recommended)

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` and fill in your values:
   ```bash
   # Required
   NOTION_SECRET=secret_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   NOTION_DATABASE_ID=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   SOURCE_FOLDER=/path/to/your/docx/files

   # Optional
   BATCH_SIZE=10
   RETRY_LIMIT=3
   IMAGE_UPLOAD_MODE=notion
   LOG_LEVEL=INFO
   ```

### Option 2: JSON Configuration File

1. Copy the example config file:
   ```bash
   cp config.json.example config.json
   ```

2. Edit `config.json` and fill in your values:
   ```json
   {
     "notion_token": "secret_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
     "database_id": "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
     "source_folder": "/path/to/your/docx/files",
     "batch_size": 10,
     "retry_limit": 3,
     "image_upload_mode": "notion",
     "log_level": "INFO"
   }
   ```

### Configuration Options

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `notion_token` | ✅ Yes | - | Your Notion integration token (starts with `secret_`) |
| `database_id` | ✅ Yes | - | The 32-character ID of your target Notion database |
| `source_folder` | ✅ Yes | - | Absolute path to the folder containing DOCX files |
| `batch_size` | No | 10 | Number of files to process in each batch (1-50) |
| `retry_limit` | No | 3 | Maximum retry attempts for failed operations |
| `image_upload_mode` | No | notion | How to handle images: `notion` or `external` |
| `external_storage_url` | No | - | Base URL for external image storage (if using `external` mode) |
| `log_level` | No | INFO | Logging verbosity: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |

## Usage

### Basic Usage

```bash
# Using environment variables from .env file
docx-to-notion --source /path/to/docs

# Using a config file
docx-to-notion --source /path/to/docs --config config.json
```

### Advanced Usage

```bash
# Custom batch size and retry limit
docx-to-notion --source /path/to/docs --batch-size 20 --retry-limit 5

# With verbose logging
LOG_LEVEL=DEBUG docx-to-notion --source /path/to/docs

# Process a specific subdirectory
docx-to-notion --source /path/to/docs/project-a
```

### Command-Line Options

```
usage: docx-to-notion [-h] --source SOURCE [--config CONFIG] 
                      [--batch-size BATCH_SIZE] [--retry-limit RETRY_LIMIT]

Migrate DOCX files to Notion pages while preserving folder hierarchy

required arguments:
  --source SOURCE       Path to the source folder containing DOCX files

optional arguments:
  -h, --help            Show this help message and exit
  --config CONFIG       Path to configuration file (JSON format)
  --batch-size BATCH_SIZE
                        Number of files to process in each batch (default: 10)
  --retry-limit RETRY_LIMIT
                        Maximum number of retry attempts (default: 3)
```

### Example Output

```
============================================================
DOCX to Notion Migration Tool
============================================================

Loading configuration...
Validating configuration...
✓ Configuration loaded successfully
  Source folder: /Users/username/Documents/migration-files
  Batch size: 10
  Retry limit: 3
  Log level: INFO

Initializing migration orchestrator...
✓ Orchestrator initialized

Starting migration...
------------------------------------------------------------
Scanning folder structure...
Found 45 DOCX files in 12 folders

Processing: project-a (folder)
Processing: project-a/overview.docx [1/45]
✓ Created page: https://notion.so/overview-abc123

Processing: project-a/details (folder)
Processing: project-a/details/specs.docx [2/45]
✓ Created page: https://notion.so/specs-def456

...

------------------------------------------------------------

============================================================
MIGRATION REPORT
============================================================

Total files:      45
Successful:       43 (95.6%)
Failed:           2 (4.4%)
Skipped:          0 (0.0%)

Duration:         3.2 minutes (192.5 seconds)

Failed Files:
------------------------------------------------------------
  • project-b/corrupted.docx
    Error: Failed to convert DOCX: file is corrupted

  • project-c/large-file.docx
    Error: API error: Request timeout after 3 retries

✓ Migration completed successfully!
```

## Folder Structure Handling

The tool preserves your folder hierarchy by creating Notion pages for both folders and documents.

### How It Works

1. **Scanning**: Recursively scans all subdirectories for DOCX files
2. **Mapping**: Builds a tree structure that preserves parent-child relationships
3. **Processing**: Creates pages in breadth-first order (parents before children)
4. **Linking**: Each child page is linked to its parent folder page

### Example

**Source Folder Structure:**
```
documents/
├── project-a/
│   ├── overview.docx
│   ├── budget.docx
│   └── details/
│       ├── specs.docx
│       └── timeline.docx
├── project-b/
│   ├── readme.docx
│   └── notes.docx
└── archive/
    └── old-project/
        └── legacy.docx
```

**Resulting Notion Structure:**
```
📊 Your Database
├── 📁 project-a
│   ├── 📄 overview
│   ├── 📄 budget
│   └── 📁 details
│       ├── 📄 specs
│       └── 📄 timeline
├── 📁 project-b
│   ├── 📄 readme
│   └── 📄 notes
└── 📁 archive
    └── 📁 old-project
        └── 📄 legacy
```

### Processing Order

The tool processes files in a specific order to ensure parents exist before children:

1. Create root-level folders
2. Create documents in root-level folders
3. Create second-level folders
4. Create documents in second-level folders
5. Continue recursively...

This ensures that every page has a valid parent when it's created.

### Depth Handling

- The tool handles arbitrarily deep folder structures
- Each folder level is processed before moving to the next level
- No limit on nesting depth (subject to Notion's limits)

## Troubleshooting

### Common Issues

#### 1. "Invalid Notion token" Error

**Problem**: The tool cannot authenticate with Notion.

**Solutions**:
- Verify your token starts with `secret_`
- Check that you copied the entire token without spaces
- Ensure the token hasn't been revoked in Notion settings
- Try creating a new integration and token

#### 2. "Database not found" Error

**Problem**: The tool cannot access the target database.

**Solutions**:
- Verify the database ID is correct (32 characters)
- Ensure you've shared the database with your integration:
  1. Open the database in Notion
  2. Click "..." → "Add connections"
  3. Select your integration
- Check that the database hasn't been deleted

#### 3. "Rate limit exceeded" Error

**Problem**: Too many API requests in a short time.

**Solutions**:
- The tool automatically handles rate limits with retries
- If you see this repeatedly, reduce `batch_size`:
  ```bash
  docx-to-notion --source /path/to/docs --batch-size 5
  ```
- Wait a few minutes and try again

#### 4. "Failed to convert DOCX" Error

**Problem**: A DOCX file cannot be converted to Markdown.

**Solutions**:
- Check if the file is corrupted (try opening it in Word)
- Ensure the file is a valid DOCX format (not DOC or RTF)
- Check file permissions
- Try converting the file manually with Word
- The tool will skip corrupted files and continue with others

#### 5. "Source folder not found" Error

**Problem**: The specified source folder doesn't exist.

**Solutions**:
- Verify the path is correct and absolute
- Check for typos in the path
- Ensure you have read permissions for the folder
- On Windows, use forward slashes or escaped backslashes:
  ```bash
  # Good
  --source C:/Users/username/Documents
  --source C:\\Users\\username\\Documents
  
  # Bad
  --source C:\Users\username\Documents
  ```

#### 6. Images Not Appearing

**Problem**: Images from DOCX files don't show up in Notion.

**Solutions**:
- Check `image_upload_mode` is set to `notion`
- Verify images are embedded in the DOCX (not linked externally)
- Check Notion's image size limits (5MB per image)
- Review logs for image upload errors

### Debugging

#### Enable Debug Logging

```bash
# Set log level to DEBUG for detailed output
LOG_LEVEL=DEBUG docx-to-notion --source /path/to/docs
```

#### Check Log Files

Logs are saved to `.docx_to_notion_logs/` in your source folder:

```bash
# View the latest log file
tail -f /path/to/docs/.docx_to_notion_logs/migration_YYYYMMDD_HHMMSS.log
```

#### Test with a Small Folder

Before migrating a large document set, test with a small sample:

```bash
# Create a test folder with a few files
mkdir test-migration
cp sample1.docx sample2.docx test-migration/

# Run migration on test folder
docx-to-notion --source test-migration
```

### Getting Help

If you encounter issues not covered here:

1. Check the log files for detailed error messages
2. Enable DEBUG logging for more information
3. Verify your Notion integration has proper permissions
4. Try with a minimal test case to isolate the problem
5. Open an issue on GitHub with:
   - Error message
   - Relevant log excerpts
   - Steps to reproduce

## Development

### Setup Development Environment

```bash
# Install with development dependencies
uv pip install -e ".[dev]"

# Run tests
uv run pytest

# Run tests with coverage
uv run pytest --cov=src/docx_to_notion

# Format code
uv run black .

# Lint code
uv run ruff check .

# Fix linting issues automatically
uv run ruff check --fix .
```

### Project Structure

```
docx-to-notion/
├── src/
│   └── docx_to_notion/
│       ├── models/          # Data models
│       ├── services/        # Core services
│       ├── utils/           # Utilities
│       ├── cli.py           # CLI execution logic
│       ├── main.py          # Entry point
│       └── orchestrator.py  # Migration orchestrator
├── tests/                   # Test files
├── .env.example             # Example environment config
├── config.json.example      # Example JSON config
├── pyproject.toml           # Project metadata and dependencies
└── README.md                # This file
```

### Running from Source

```bash
# Run directly with uv
uv run python -m docx_to_notion.main --source /path/to/docs

# Or activate venv and run
source .venv/bin/activate
python -m docx_to_notion.main --source /path/to/docs
```

### Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Ensure all tests pass
6. Format code with Black
7. Submit a pull request

## License

[Add your license information here]

## Acknowledgments

This tool uses the following open-source libraries:

- [MarkItDown](https://github.com/microsoft/markitdown) - DOCX to Markdown conversion
- [md2notionpage](https://github.com/Cobertos/md2notion) - Markdown to Notion blocks transformation
- [notion-client](https://github.com/ramnes/notion-sdk-py) - Official Notion Python SDK
- [python-dotenv](https://github.com/theskumar/python-dotenv) - Environment variable management
