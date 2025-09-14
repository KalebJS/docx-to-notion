# Technology Stack

## Build System & Package Management
- **Package Manager**: UV (Python package manager)
- **Build Tool**: pyproject.toml with standard Python packaging
- **Python Version**: >=3.13 required

## Core Dependencies
- **CLI Framework**: Click 8.0+ for command-line interface
- **Database**: SQLAlchemy 2.0+ with aiosqlite for async SQLite operations
- **AI/LLM Integration**: 
  - LangChain 0.3.27+ for AI orchestration
  - LangGraph 0.6.7+ for workflow management
  - LangChain-OpenAI 0.3.33+ for OpenAI integration
  - LangChain-MCP-Adapters 0.1.0+ for Model Context Protocol
- **HTTP Client**: httpx 0.28.1+ and requests 2.32.5+ for API calls
- **Configuration**: PyYAML 6.0.2+ for YAML config parsing
- **Testing**: pytest 7.0+ with pytest-asyncio 0.21+ for async testing

## Architecture Patterns
- **Service Layer Architecture**: Clear separation between CLI, services, and data layers
- **Async/Await**: Extensive use of asyncio for concurrent operations
- **Dependency Injection**: Services initialized and passed to dependent components
- **Configuration Management**: Centralized config with environment variable support
- **Error Handling**: Structured exception handling with custom error types

## Common Commands

### Development Setup
```bash
# Install dependencies
uv sync

# Activate virtual environment
source .venv/bin/activate

# Run application
python main.py --input-path /path/to/docs --notion-page-id <page-id>
```

### Testing
```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src

# Run specific test categories
pytest tests/test_*_integration.py  # Integration tests
pytest tests/test_*.py -k "not integration"  # Unit tests only
```

### Configuration
- Main config: `config.yaml`
- Environment template: `.env.template`
- MCP server setup: `scripts/install_mcp_servers.sh`