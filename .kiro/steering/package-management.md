---
inclusion: always
---

# Package Management

## Package Manager

Use `uv` for all package management and development commands. Fast Python package manager handling virtual environments, dependencies, and command execution.

## Common Patterns

### Running Commands
Prefix development commands with `uv run`:

```bash
# Testing
uv run pytest
uv run pytest --cov=src

# Code Quality
uv run black .
uv run ruff check .
uv run ruff check --fix .

# Running Application
uv run python -m docx_to_notion.main --tui
```

### Installation
```bash
# Create virtual environment
uv venv

# Activate virtual environment
source .venv/bin/activate  # macOS/Linux
.venv\Scripts\activate     # Windows

# Install in editable mode
uv pip install -e .

# Install with dev dependencies
uv pip install -e ".[dev]"
```

### Adding Dependencies
Update `pyproject.toml`:

```toml
# Core dependencies
dependencies = [
    "package-name>=version",
]

# Development dependencies
[project.optional-dependencies]
dev = [
    "dev-package>=version",
]
```

Then reinstall:
```bash
uv pip install -e ".[dev]"
```

## Why uv?

- Fast dependency resolution
- Built-in venv management
- Standard Python packaging compatible
- Reliable lock file (`uv.lock`)
- Consistent across environments