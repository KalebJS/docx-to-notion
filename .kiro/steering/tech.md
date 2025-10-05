---
inclusion: always
---

# Technology Stack

## Build System

- **Package Manager**: `uv` (fast Python package manager)
- **Python Version**: 3.13+
- **Build Tool**: Standard Python packaging with `pyproject.toml`
- **Entry Point**: `docx-to-notion` command (defined in `pyproject.toml`)

## System Requirements

- **LibreOffice**: Required for AI optimization feature (DOCX to PDF conversion)
  - macOS: `brew install --cask libreoffice`
  - Linux: `apt-get install libreoffice` or `yum install libreoffice`
  - Windows: Download from [libreoffice.org](https://www.libreoffice.org/)
  - Note: AI optimization will gracefully fall back to text-only analysis if LibreOffice is not installed

- **Poppler**: Required for AI optimization feature (PDF to image conversion)
  - macOS: `brew install poppler`
  - Linux: `apt-get install poppler-utils` or `yum install poppler-utils`
  - Windows: Download from [poppler for Windows](http://blog.alivate.com.au/poppler-windows/)
  - Note: AI optimization will fail without poppler, but migration will continue with original markdown

## Core Dependencies

- `markitdown[docx]>=0.1.0` - DOCX to Markdown conversion
- `md2notionpage>=0.1.0` - Markdown to Notion blocks transformation
- `notion-client>=2.0.0` - Official Notion Python SDK
- `python-dotenv>=1.0.0` - Environment variable management
- `python-docx>=1.0.0` - DOCX file handling
- `textual>=0.47.0` - Terminal user interface framework
- `langchain-openai>=0.1.0` - LangChain OpenAI integration for AI optimization
- `langchain-core>=0.1.0` - LangChain core functionality
- `pdf2image>=1.16.0` - PDF to image conversion for AI visual analysis

## Development Dependencies

- `pytest>=7.0.0` - Testing framework
- `pytest-mock>=3.10.0` - Mocking for tests
- `responses>=0.23.0` - HTTP response mocking
- `black>=23.0.0` - Code formatting (line length: 120, target: py313)
- `ruff>=0.1.0` - Linting and code quality (line length: 120, target: py313)

## Common Commands

```bash
# Setup
uv venv                                    # Create virtual environment
source .venv/bin/activate                  # Activate venv (macOS/Linux)
uv pip install -e .                        # Install in editable mode
uv pip install -e ".[dev]"                 # Install with dev dependencies

# Running - TUI Mode
docx-to-notion --tui                       # Launch interactive TUI
python -m docx_to_notion.main --tui        # Run as module

# Running - CLI Mode
docx-to-notion --root-page-id <id> --source /path    # With arguments
docx-to-notion --source /path              # With env vars from .env
docx-to-notion --root-page-id <id> --source /path --preserve-root-title    # Preserve title
docx-to-notion --source /path --enable-ai-optimization --openrouter-api-key <key>  # With AI optimization

# Development
uv run pytest                              # Run tests
uv run pytest --cov=src                    # Run with coverage
uv run black .                             # Format code
uv run ruff check .                        # Lint code
uv run ruff check --fix .                  # Auto-fix linting issues
```

## Configuration

Three methods with priority: CLI args > Environment variables > JSON config file

### Required
- `NOTION_SECRET` / `notion_token`: Notion integration token (starts with `ntn_`)
- `ROOT_PAGE_ID` / `root_page_id`: 32-character hexadecimal page ID (with or without hyphens)
- `SOURCE_FOLDER` / `source_folder`: Absolute path to DOCX files

### Optional
- `PRESERVE_ROOT_TITLE` / `preserve_root_title`: Keep existing root page title (default: true)
- `BATCH_SIZE` / `batch_size`: Files per batch (default: 10, min: 1)
- `RETRY_LIMIT` / `retry_limit`: Max retry attempts (default: 3, min: 0)
- `IMAGE_UPLOAD_MODE` / `image_upload_mode`: "notion" or "external" (default: "notion")
- `EXTERNAL_STORAGE_URL` / `external_storage_url`: Required if image_upload_mode is "external"
- `LOG_LEVEL` / `log_level`: DEBUG, INFO, WARNING, ERROR, CRITICAL (default: INFO)

### AI Optimization (Optional)
- `ENABLE_AI_OPTIMIZATION` / `enable_ai_optimization`: Enable AI-powered markdown optimization (default: false)
- `OPENROUTER_API_KEY` / `openrouter_api_key`: OpenRouter API key (required if AI enabled, get from openrouter.ai)
- `AI_MODEL` / `ai_model`: AI model identifier (default: "google/gemini-2.5-flash-preview-09-2025")
- `AI_OPTIMIZATION_TIMEOUT` / `ai_optimization_timeout`: Timeout in seconds (default: 30)

### CLI Arguments
- `--tui`: Launch TUI mode
- `--root-page-id <id>`: Root page ID
- `--source <path>`: Source folder path
- `--config <path>`: JSON config file path
- `--batch-size <n>`: Batch size
- `--retry-limit <n>`: Retry limit
- `--preserve-root-title`: Preserve root page title (flag)
- `--enable-ai-optimization`: Enable AI-powered markdown optimization (flag)
- `--openrouter-api-key <key>`: OpenRouter API key for AI optimization
- `--ai-model <model>`: AI model identifier
- `--ai-timeout <seconds>`: AI optimization timeout

Logs written to `.docx_to_notion_logs/` in source folder.
