# DOCX to Notion Migration Tool

A Python command-line tool that migrates DOCX documents to Notion pages while preserving your folder hierarchy. The tool recursively scans a folder structure, converts DOCX files to Markdown, transforms them into Notion blocks, and creates corresponding Notion pages with proper parent-child relationships.

## Features

- 📁 **Preserves Folder Structure**: Maintains your document hierarchy in Notion with nested pages
- �️ *B*Hierarchical Databases**: Creates embedded databases in each folder for easy content management
- �️ **Itnteractive TUI**: User-friendly terminal interface with real-time validation and progress tracking
- � **Baotch Processing**: Efficiently handles large document sets
- � **Autogmatic Retry**: Handles transient failures with exponential backoff
- 📊 **Progress Tracking**: Real-time progress updates and detailed reports
- �️  **Image Support**: Extracts and uploads images from DOCX files
- ⚡ **Rate Limiting**: Respects Notion API limits automatically
- 🛡️ **Error Handling**: Graceful error handling with detailed logging
- 🤖 **AI-Powered Optimization** (Optional): Multimodal AI enhancement for better Notion formatting using Google Gemini

## Table of Contents

- [Installation](#installation)
- [Notion Setup](#notion-setup)
- [Configuration](#configuration)
- [AI-Powered Markdown Optimization](#ai-powered-markdown-optimization)
- [Usage](#usage)
  - [TUI Mode (Interactive Interface)](#tui-mode-interactive-interface)
  - [CLI Mode (Command-Line Interface)](#cli-mode-command-line-interface)
- [Folder Structure Handling](#folder-structure-handling)
- [Troubleshooting](#troubleshooting)
- [Development](#development)
- [License](#license)

## Installation

This project uses [uv](https://github.com/astral-sh/uv) for fast, reliable Python package management.

### Prerequisites

- Python 3.13 or higher
- uv package manager
- **LibreOffice** (required for AI optimization feature)
  - macOS: `brew install --cask libreoffice`
  - Linux: `apt-get install libreoffice` or `yum install libreoffice`
  - Windows: Download from [libreoffice.org](https://www.libreoffice.org/)
- **Poppler** (required for AI optimization feature)
  - macOS: `brew install poppler`
  - Linux: `apt-get install poppler-utils` or `yum install poppler-utils`
  - Windows: Download from [poppler for Windows](http://blog.alivate.com.au/poppler-windows/)
- Note: AI optimization will gracefully fall back to original markdown if system requirements are not met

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
6. Copy the **"Internal Integration Token"** (starts with `ntn_`)
   - ⚠️ Keep this token secure! It provides access to your Notion workspace

### Step 2: Create or Select a Root Page

1. In Notion, create a new page or select an existing page where you want to migrate your documents
2. This page will be the root container for your migrated folder structure
3. Open the page in Notion
4. Copy the page ID from the URL:
   ```
   https://notion.so/workspace/PAGE_ID?v=...
                              ^^^^^^^
                              Copy this 32-character ID
   ```
   The page ID is the 32-character hexadecimal string in the URL (contains only 0-9 and a-f)

### Step 3: Share the Page with Your Integration

1. Open your root page in Notion
2. Click the **"..."** menu in the top right
3. Scroll down and click **"Add connections"**
4. Search for your integration name and select it
5. Click **"Confirm"**

Your integration now has permission to create pages under this root page!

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
   NOTION_SECRET=ntn_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ROOT_PAGE_ID=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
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
     "notion_token": "ntn_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
     "root_page_id": "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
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
| `notion_token` | ✅ Yes | - | Your Notion integration token (starts with `ntn_`) |
| `root_page_id` | ✅ Yes | - | The 32-character ID of your target Notion root page |
| `source_folder` | ✅ Yes | - | Absolute path to the folder containing DOCX files |
| `batch_size` | No | 10 | Number of files to process in each batch (1-50) |
| `retry_limit` | No | 3 | Maximum retry attempts for failed operations |
| `image_upload_mode` | No | notion | How to handle images: `notion` or `external` |
| `external_storage_url` | No | - | Base URL for external image storage (if using `external` mode) |
| `log_level` | No | INFO | Logging verbosity: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `enable_ai_optimization` | No | false | Enable AI-powered markdown optimization for better Notion formatting |
| `openrouter_api_key` | No | - | OpenRouter API key (required if AI optimization is enabled) |
| `ai_model` | No | google/gemini-2.5-flash-preview-09-2025 | AI model to use for optimization |
| `ai_optimization_timeout` | No | 30 | Timeout in seconds for AI optimization requests |

## AI-Powered Markdown Optimization

The tool includes an optional AI-powered optimization feature that enhances the markdown conversion for better Notion rendering. This feature uses multimodal AI (Google Gemini 2.5 Flash Preview via OpenRouter) to analyze both the converted markdown text and a PDF rendering of the original DOCX file, producing optimized markdown that better preserves the original document's visual structure and formatting.

### How It Works

1. **DOCX to Markdown**: Standard conversion using MarkItDown
2. **DOCX to PDF**: Temporary PDF created for visual reference
3. **AI Analysis**: Both markdown and PDF sent to Google Gemini via OpenRouter
4. **Optimization**: AI returns improved markdown formatted for Notion
5. **Fallback**: If optimization fails, original markdown is used (no migration failures)

### Benefits

- **Better Formatting**: Preserves visual structure from original DOCX
- **Smarter Headings**: Appropriate heading levels for Notion
- **Enhanced Lists**: Properly structured nested lists
- **Callouts**: Important information highlighted with Notion callouts
- **Table Formatting**: Improved table readability
- **Visual Context**: AI sees the original document layout, not just text

### Setup

#### 1. Install System Requirements

Two system tools are required for AI optimization:

**LibreOffice** (for DOCX to PDF conversion):
```bash
# macOS
brew install --cask libreoffice

# Ubuntu/Debian
sudo apt-get install libreoffice

# Fedora/RHEL
sudo yum install libreoffice

# Windows
# Download and install from https://www.libreoffice.org/
```

**Poppler** (for PDF to image conversion):
```bash
# macOS
brew install poppler

# Ubuntu/Debian
sudo apt-get install poppler-utils

# Fedora/RHEL
sudo yum install poppler-utils

# Windows
# Download from http://blog.alivate.com.au/poppler-windows/
```

After installation, verify they're available:

```bash
# macOS
/Applications/LibreOffice.app/Contents/MacOS/soffice --version
pdftoppm -v

# Linux
soffice --version
pdftoppm -v
```

#### 2. Get an OpenRouter API Key

1. Go to [https://openrouter.ai/](https://openrouter.ai/)
2. Sign up or log in
3. Navigate to "Keys" in your account settings
4. Create a new API key
5. Copy the key (starts with `sk-or-v1-`)

#### 3. Enable AI Optimization

Add to your `.env` file:

```bash
# Enable AI optimization
ENABLE_AI_OPTIMIZATION=true
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# Optional: Customize model and timeout
AI_MODEL=google/gemini-2.5-flash-preview-09-2025
AI_OPTIMIZATION_TIMEOUT=30
```

Or use CLI flags:

```bash
docx-to-notion --source /path/to/docs \
  --enable-ai-optimization \
  --openrouter-api-key sk-or-v1-xxxxx
```

### Performance Impact

**Additional Time Per Document:**
- PDF conversion: ~1-2 seconds
- AI API call: ~3-10 seconds
- **Total overhead: ~4-12 seconds per document**

**For a 100-document migration:**
- Without AI: ~5-10 minutes
- With AI: ~12-30 minutes

### Cost Estimates

Google Gemini 2.5 Flash Preview pricing via OpenRouter:
- Input: ~$0.075 per 1M tokens
- Output: ~$0.30 per 1M tokens

**Typical document costs:**
- Small document (1-2 pages): ~$0.001-$0.002
- Medium document (5-10 pages): ~$0.003-$0.005
- Large document (20+ pages): ~$0.008-$0.015

**For a 100-document migration:**
- Estimated cost: **$0.30-$0.80**

### Data Privacy Warning

⚠️ **Important**: When AI optimization is enabled, your document content is transmitted to:
- **OpenRouter** (API gateway)
- **Google Gemini API** (AI model provider)

Please review their data policies:
- OpenRouter Privacy: [https://openrouter.ai/privacy](https://openrouter.ai/privacy)
- Google Cloud Privacy: [https://cloud.google.com/terms/cloud-privacy-notice](https://cloud.google.com/terms/cloud-privacy-notice)

**Recommendations:**
- Only enable for non-sensitive documents
- Review your organization's data policies before using
- Consider using local models for sensitive content (not currently supported)

### Behavior

**When Enabled:**
- Each document is optimized with AI before creating Notion page
- Progress shows "Optimizing with AI..." status
- Falls back to original markdown if optimization fails
- Migration never fails due to AI issues

**When Disabled (Default):**
- Standard DOCX → Markdown → Notion conversion
- No external API calls
- Faster processing
- No additional costs

### Troubleshooting AI Optimization

**"LibreOffice not found" Warning:**
- Install LibreOffice using the instructions above
- Verify installation: `soffice --version` (Linux) or check `/Applications/LibreOffice.app/` (macOS)
- Restart your terminal after installation
- AI will fall back to original markdown if LibreOffice is unavailable

**"PDF conversion failed" Warning:**
- Ensure LibreOffice is installed and accessible
- Check that the DOCX file is not corrupted
- Verify you have write permissions in the temp directory
- AI will fall back to original markdown on PDF conversion failure

**"pdf2image library required" or "Failed to extract images" Error:**
- Install Poppler using the instructions above
- Verify installation: `pdftoppm -v`
- Restart your terminal after installation
- AI will fall back to original markdown if Poppler is unavailable

**"Invalid API key" Error:**
- Verify your OpenRouter API key is correct
- Ensure it starts with `sk-or-v1-`
- Check that the key hasn't been revoked

**"AI optimization timeout" Warning:**
- Increase timeout: `AI_OPTIMIZATION_TIMEOUT=60`
- Check your internet connection
- Try again later (API may be experiencing issues)

**"Using original markdown" Messages:**
- This is normal fallback behavior
- Migration continues successfully
- Check logs for specific error details

**High API Costs:**
- Reduce batch size to monitor costs incrementally
- Test with a small folder first
- Consider disabling for simple documents

## Usage

The tool offers two interfaces: a traditional command-line interface (CLI) and an interactive Terminal User Interface (TUI).

### TUI Mode (Interactive Interface)

Launch the interactive TUI for a guided, form-based experience:

```bash
docx-to-notion --tui
```

The TUI provides:
- 📝 **Interactive Configuration Form**: Fill in settings with real-time validation
- 📊 **Live Progress Display**: Watch migration progress with visual indicators
- 📋 **Scrollable Log View**: See detailed operation logs as they happen
- ⌨️ **Keyboard Shortcuts**: Navigate efficiently with keyboard commands
- 🎨 **Visual Feedback**: Clear error messages and status updates

#### TUI Interface Preview

```
┌─────────────────────────────────────────────────────────────┐
│ DOCX to Notion Migration Tool                               │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Configuration                                              │
│  ─────────────────────────────────────────────────────────  │
│                                                             │
│  Notion API Key: [**************************]              │
│                                                             │
│  Source Folder:  [/path/to/documents        ]              │
│                                                             │
│  Root Page ID:   [a1b2c3d4e5f6789012345678]                │
│                                                             │
│                                    [Start Migration]        │
│                                                             │
├─────────────────────────────────────────────────────────────┤
│ Q: Quit | F1: Help | Ctrl+R: Reset                          │
└─────────────────────────────────────────────────────────────┘
```

#### TUI Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Tab` / `Shift+Tab` | Navigate between fields |
| `Enter` | Submit form / Activate button |
| `F1` | Show help screen |
| `Ctrl+R` | Return to configuration screen |
| `Q` / `Ctrl+C` | Quit application |
| `↑` / `↓` | Scroll through logs |

#### When to Use TUI Mode

Use the TUI when you:
- Prefer visual interfaces over command-line arguments
- Want real-time validation of configuration values
- Need to see live progress updates during migration
- Want to review logs interactively
- Are new to the tool and want guided setup

### CLI Mode (Command-Line Interface)

For automation, scripting, or when you prefer traditional CLI:

#### Basic Usage

```bash
# Using environment variables from .env file
docx-to-notion --source /path/to/docs

# Using a config file
docx-to-notion --source /path/to/docs --config config.json
```

#### Advanced Usage

```bash
# Custom batch size and retry limit
docx-to-notion --source /path/to/docs --batch-size 20 --retry-limit 5

# With verbose logging
LOG_LEVEL=DEBUG docx-to-notion --source /path/to/docs

# Process a specific subdirectory
docx-to-notion --source /path/to/docs/project-a
```

#### Command-Line Options

```
usage: docx-to-notion [-h] [--tui] [--source SOURCE] [--config CONFIG] 
                      [--batch-size BATCH_SIZE] [--retry-limit RETRY_LIMIT]

Migrate DOCX files to Notion pages while preserving folder hierarchy

optional arguments:
  -h, --help            Show this help message and exit
  --tui                 Launch interactive TUI mode
  --source SOURCE       Path to the source folder containing DOCX files
  --config CONFIG       Path to configuration file (JSON format)
  --batch-size BATCH_SIZE
                        Number of files to process in each batch (default: 10)
  --retry-limit RETRY_LIMIT
                        Maximum number of retry attempts (default: 3)
```

#### When to Use CLI Mode

Use the CLI when you:
- Want to automate migrations with scripts
- Prefer command-line arguments over interactive forms
- Need to integrate with CI/CD pipelines
- Want to redirect output to files or other commands
- Are running migrations in non-interactive environments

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
  AI Optimization: Enabled (Google Gemini 2.5 Flash Preview)

Initializing migration orchestrator...
✓ Orchestrator initialized

Starting migration...
------------------------------------------------------------
Scanning folder structure...
Found 45 DOCX files in 12 folders

Processing: project-a (folder)
Processing: project-a/overview.docx [1/45]
  Converting DOCX to markdown...
  Optimizing with AI...
  AI optimization complete
✓ Created page: https://notion.so/overview-abc123

Processing: project-a/details (folder)
Processing: project-a/details/specs.docx [2/45]
  Converting DOCX to markdown...
  Optimizing with AI...
  AI optimization complete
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

AI Optimization:  42 optimized, 1 fallback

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

The tool preserves your folder hierarchy using Notion's database-as-storage model, where all content exists as database rows that are also full pages.

### How It Works

1. **Scanning**: Recursively scans all subdirectories for DOCX files
2. **Mapping**: Builds a tree structure that preserves parent-child relationships
3. **Processing**: Creates pages as database rows in parent-first order
4. **Storage**: Each page is stored directly as a database row (not a separate linked page)

### Database-as-Storage Architecture

The tool uses Notion's inline databases where **database rows ARE pages**:

- **Folder rows**: When you click a folder row, it opens a page containing an inline database with that folder's contents
- **Document rows**: When you click a document row, it opens a page containing the converted DOCX content
- **Navigation**: Browse through the hierarchy by clicking database rows, using Notion's breadcrumb navigation to go back
- **No status tracking**: Databases contain only Name and Type properties, focusing on content organization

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
📄 Your Root Page
└── 📊 Contents (inline database)
    ├── 📁 project-a (row → opens page with inline database)
    │   └── 📊 Contents (inline database)
    │       ├── 📄 overview (row → opens page with document content)
    │       ├── 📄 budget (row → opens page with document content)
    │       └── 📁 details (row → opens page with inline database)
    │           └── 📊 Contents (inline database)
    │               ├── 📄 specs (row → opens page with document content)
    │               └── 📄 timeline (row → opens page with document content)
    ├── 📁 project-b (row → opens page with inline database)
    │   └── 📊 Contents (inline database)
    │       ├── 📄 readme (row → opens page with document content)
    │       └── 📄 notes (row → opens page with document content)
    └── 📁 archive (row → opens page with inline database)
        └── 📊 Contents (inline database)
            └── 📁 old-project (row → opens page with inline database)
                └── 📊 Contents (inline database)
                    └── 📄 legacy (row → opens page with document content)
```

**Key Points:**
- Each folder's inline database shows all its immediate children (subfolders and documents)
- Clicking any row opens that row as a full page
- Folder pages contain only an inline database (no extra content)
- Document pages contain the converted DOCX content (no database)
- The Type property (Folder/Document) helps distinguish row types visually

### Processing Order

The tool processes files in a specific order to ensure parent databases exist before creating child rows:

1. Create root inline database in the root page
2. Create root-level folder rows (each with its own inline database)
3. Create root-level document rows
4. Create second-level folder rows (in their parent folder's database)
5. Create second-level document rows
6. Continue recursively...

This ensures that every database row has a valid parent database when it's created.

### Depth Handling

- The tool handles arbitrarily deep folder structures
- Each folder level is processed before moving to the next level
- No limit on nesting depth (subject to Notion's limits)
- Failed document conversions don't create database rows (clean error handling)

## Troubleshooting

### Common Issues

#### 1. "Invalid Notion token" Error

**Problem**: The tool cannot authenticate with Notion.

**Solutions**:
- Verify your token starts with `ntn_`
- Check that you copied the entire token without spaces
- Ensure the token hasn't been revoked in Notion settings
- Try creating a new integration and token

#### 2. "Page not found" or "Root page not accessible" Error

**Problem**: The tool cannot access the target root page.

**Solutions**:
- Verify the page ID is correct (32 hexadecimal characters)
- Ensure you've shared the page with your integration:
  1. Open the page in Notion
  2. Click "..." → "Add connections"
  3. Select your integration
- Check that the page hasn't been deleted or moved
- Verify the page ID format (should only contain 0-9 and a-f)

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
