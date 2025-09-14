# Project Structure

## Directory Organization

### Root Level
- `main.py` - Application entry point, delegates to CLI interface
- `config.yaml` - Main configuration file with database, MCP, and processing settings
- `pyproject.toml` - Python project configuration and dependencies
- `.env.template` - Environment variable template for sensitive config

### Source Code (`src/`)
```
src/
├── __init__.py
├── main_runner.py          # ApplicationRunner - main orchestration logic
├── cli/                    # Command-line interface
│   ├── __init__.py
│   └── interface.py        # CLIInterface class with Click commands
├── config/                 # Configuration management
│   ├── __init__.py
│   ├── config_manager.py   # ConfigurationManager for loading settings
│   └── env_validator.py    # EnvironmentValidator for env var validation
├── models/                 # Data models and schemas
│   ├── __init__.py
│   └── data_models.py      # FileInfo, ProcessingResult, etc.
├── services/               # Core business logic services
│   ├── __init__.py
│   ├── database.py         # DatabaseManager for SQLite operations
│   ├── indexer.py          # IndexerService for directory scanning
│   ├── mcp_client.py       # MCPClientManager for MCP server connections
│   ├── orchestrator.py     # AssistantOrchestrator for AI coordination
│   ├── processor.py        # ProcessorService for document processing
│   └── scanner.py          # DirectoryScanner for file system operations
```

### Testing (`tests/`)
- Unit tests: `test_<module>.py` for individual components
- Integration tests: `test_<module>_integration.py` for cross-component testing
- Test structure mirrors `src/` directory organization

### Configuration (`config/`)
- Template files for different configuration formats (JSON, YAML)

### Documentation (`docs/`)
- `SETUP.md` - Setup and installation instructions
- `CONFIGURATION.md` - Configuration options and examples

### Scripts (`scripts/`)
- `install_mcp_servers.sh` - MCP server installation script
- `setup.py` - Project setup utilities

## Architectural Patterns

### Service Layer Pattern
- Each service has a single responsibility (indexing, processing, database, etc.)
- Services are initialized with dependencies injected
- Clear interfaces between services

### Configuration Management
- Centralized configuration in `config.yaml`
- Environment variable overrides via `.env` file
- Validation and type checking for all config values

### Error Handling
- Custom exception classes for different error types
- Graceful degradation and cleanup on failures
- Comprehensive logging throughout the application

### Database Schema
- SQLite database with tables for files, processing status, and metadata
- Async database operations using SQLAlchemy + aiosqlite
- Migration support for schema changes