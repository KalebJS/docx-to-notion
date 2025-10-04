# Technology Stack

## Build System

- **Package Manager**: `uv` (fast Python package manager)
- **Python Version**: 3.13+
- **Build Tool**: Standard Python packaging with `pyproject.toml`

## Core Dependencies

- `markitdown[docx]` - DOCX to Markdown conversion
- `md2notionpage` - Markdown to Notion blocks transformation
- `notion-client` - Official Notion Python SDK
- `python-dotenv` - Environment variable management
- `python-docx` - DOCX file handling
- `textual` - Terminal user interface framework (TUI)

## Development Dependencies

- `pytest` - Testing framework
- `pytest-mock` - Mocking for tests
- `responses` - HTTP response mocking
- `black` - Code formatting (line length: 120)
- `ruff` - Linting and code quality

## Common Commands

```bash
# Setup
uv venv                                    # Create virtual environment
source .venv/bin/activate                  # Activate venv (macOS/Linux)
uv pip install -e .                        # Install package in editable mode
uv pip install -e ".[dev]"                 # Install with dev dependencies

# Running - TUI Mode (Interactive)
docx-to-notion --tui                       # Launch interactive TUI

# Running - CLI Mode (Traditional)
docx-to-notion --root-page-id <id> --source /path    # Run with arguments
docx-to-notion --source /path              # Run with env vars from .env
python -m docx_to_notion.main --tui        # Run as module

# Development
uv run pytest                              # Run tests
uv run pytest --cov=src                    # Run tests with coverage
uv run black .                             # Format code
uv run ruff check .                        # Lint code
uv run ruff check --fix .                  # Auto-fix linting issues
```

## Configuration

Supports three configuration methods (priority order: CLI args > environment variables > config file):
1. **Command-line arguments**: `--root-page-id`, `--source`, `--batch-size`, etc.
2. **Environment variables**: `.env` file with `ROOT_PAGE_ID`, `SOURCE_FOLDER`, `NOTION_SECRET`, etc.
3. **JSON configuration**: `config.json` file with structured settings

### Required Configuration
- `NOTION_SECRET` / `notion_token`: Notion integration token (starts with `ntn_`)
- `ROOT_PAGE_ID` / `root_page_id`: 32-character hexadecimal page ID
- `SOURCE_FOLDER` / `source_folder`: Absolute path to DOCX files

### Optional Configuration
- `batch_size`: Files per batch (default: 10)
- `retry_limit`: Max retry attempts (default: 3)
- `preserve_root_title`: Keep existing root page title (default: true)
- `image_upload_mode`: "notion" or "external" (default: "notion")
- `log_level`: DEBUG, INFO, WARNING, ERROR, CRITICAL (default: INFO)

Logs are written to `.docx_to_notion_logs/` in the source folder.
