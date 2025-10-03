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

## Development Dependencies

- `pytest` - Testing framework
- `pytest-mock` - Mocking for tests
- `responses` - HTTP response mocking
- `black` - Code formatting (line length: 120)
- `ruff` - Linting and code quality

## Common Commands

```bash
# Setup
uv venv                          # Create virtual environment
source .venv/bin/activate        # Activate venv (macOS/Linux)
uv pip install -e .              # Install package in editable mode
uv pip install -e ".[dev]"       # Install with dev dependencies

# Running
docx-to-notion --source /path    # Run CLI tool
python -m docx_to_notion.main    # Run as module

# Development
uv run pytest                    # Run tests
uv run pytest --cov=src          # Run tests with coverage
uv run black .                   # Format code
uv run ruff check .              # Lint code
uv run ruff check --fix .        # Auto-fix linting issues
```

## Configuration

Supports two configuration methods (environment variables take precedence):
- `.env` file with environment variables
- `config.json` file with JSON configuration

Logs are written to `.docx_to_notion_logs/` in the source folder.
