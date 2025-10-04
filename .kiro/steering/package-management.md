# Package Management

## Package Manager

Use `uv` for all package management and local development execution. `uv` is a fast Python package manager that handles virtual environments, dependency installation, and command execution.

## Common Patterns

### Running Commands
Always prefix development commands with `uv run`:

```bash
# Testing
uv run pytest .
uv run pytest --cov=src

# Code Quality
uv run black .
uv run ruff check .
uv run ruff check --fix .

# Running the Application
uv run python -m docx_to_notion.main --tui
```

### Installation
```bash
# Create virtual environment
uv venv

# Activate virtual environment
source .venv/bin/activate  # macOS/Linux
.venv\Scripts\activate     # Windows

# Install package in editable mode
uv pip install -e .

# Install with development dependencies
uv pip install -e ".[dev]"
```

### Adding Dependencies
When adding new dependencies, update `pyproject.toml`:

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

- Fast dependency resolution and installation
- Built-in virtual environment management
- Compatible with standard Python packaging
- Reliable lock file generation (`uv.lock`)
- Consistent across development environments