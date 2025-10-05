# Project Structure

## Architecture Pattern

Service-oriented architecture with clear separation of concerns:
- **Models**: Data classes and type definitions
- **Services**: Business logic components (single responsibility)
- **Interfaces**: Shared logic for CLI and TUI (migration runner, output formatting)
- **TUI**: Terminal user interface components (Textual framework)
- **Utils**: Cross-cutting utilities (logging, config)
- **CLI**: Command-line execution logic
- **Main**: Entry point and argument parsing

## Directory Layout

```
src/docx_to_notion/
├── models/                      # Data models (dataclasses)
│   ├── config.py               # Configuration models (Config, HierarchicalConfig)
│   ├── conversion.py           # Conversion result models
│   ├── database.py             # Database schema models (FolderPageResult, DatabaseSchema)
│   ├── file_system.py          # File/folder node models
│   └── tracking.py             # Progress tracking models
├── services/                    # Core business logic
│   ├── docx_converter.py       # DOCX → Markdown conversion
│   ├── markdown_transformer.py # Markdown → Notion blocks
│   ├── notion_page_creator.py  # Notion page creation
│   ├── hierarchical_migration_orchestrator.py  # Main orchestration logic
│   ├── hierarchical_page_creator.py  # Hierarchical page creation
│   ├── embedded_database_creator.py  # Embedded database creation
│   ├── database_entry_manager.py     # Database entry management
│   ├── root_page_manager.py    # Root page management
│   ├── folder_scanner.py       # Recursive folder scanning
│   ├── hierarchy_mapper.py     # Tree structure building
│   ├── progress_tracker.py     # Progress and reporting
│   ├── error_handler.py        # Error handling strategies
│   └── rate_limiter.py         # API rate limiting
├── interfaces/                  # Shared logic for CLI and TUI
│   ├── migration_runner.py     # Shared migration execution logic
│   └── output_formatter.py     # Shared report formatting
├── tui/                         # Terminal User Interface
│   ├── app.py                  # Main TUI application (Textual App)
│   ├── widgets/                # Custom TUI widgets
│   │   ├── config_form.py      # Configuration form widget
│   │   └── progress_display.py # Progress display widget
│   └── styles/                 # TUI styling (TCSS)
│       └── app.tcss            # Application styles
├── utils/                       # Utilities
│   ├── config_manager.py       # Config loading/validation
│   └── logger.py               # Logging setup
├── cli.py                       # CLI execution logic
└── main.py                      # Entry point and argument parsing
```

## Code Conventions

- **Type Hints**: Use type hints for all function signatures (Python 3.13+ syntax with `|` for unions)
- **Docstrings**: Google-style docstrings for classes and public methods
- **Logging**: Use module-level loggers (`logger = logging.getLogger(__name__)`)
- **Error Handling**: Explicit try-except blocks with detailed logging
- **Line Length**: 120 characters (enforced by Black and Ruff)
- **Naming**: 
  - Classes: PascalCase
  - Functions/methods: snake_case
  - Constants: UPPER_SNAKE_CASE
  - Private methods: prefix with `_`
- **Reactive State**: TUI uses Textual's `reactive` for state management
- **Callbacks**: Services accept optional callbacks for progress and logging

## Key Design Patterns

- **Dependency Injection**: Services receive dependencies via constructor
- **Separation of Concerns**: Each service has a single, well-defined responsibility
- **Shared Interfaces**: `MigrationRunner` and `OutputFormatter` provide common logic for CLI and TUI
- **Orchestration**: `HierarchicalMigrationOrchestrator` coordinates the pipeline without business logic
- **Immutable Config**: Configuration is loaded once and passed through the system
- **Breadth-First Processing**: Parent nodes processed before children to maintain hierarchy
- **Callback Pattern**: Progress and log callbacks enable real-time UI updates
- **Worker Threads**: TUI runs migration in worker threads to prevent UI blocking

## Processing Pipeline

1. **Configuration Phase**
   - Parse CLI arguments or collect TUI form input
   - Load config from environment variables or JSON file
   - Validate configuration (root page ID format, folder existence, etc.)

2. **Initialization Phase**
   - Create `MigrationRunner` with config and callbacks
   - Initialize `HierarchicalMigrationOrchestrator`
   - Validate root page accessibility

3. **Migration Phase**
   - Setup root page and create root database → `RootPageManager`
     - Clear root page content (preserving title)
     - Create root inline database with simplified schema (Name + Type only)
   - Scan folder structure → `FolderScanner`
   - Build hierarchy tree → `HierarchyMapper`
   - Process folders in parent-first order → `HierarchicalPageCreator` + `DatabaseEntryManager`
     - Create folder page as database row in parent database
     - Add inline database as page content
     - Store database ID for processing children
   - Process documents → `HierarchicalPageCreator` + `DatabaseEntryManager`
     - Convert DOCX → Markdown → Notion blocks
     - Create document page as database row in parent database
     - Add converted content as page blocks
     - Failed conversions don't create database rows
   - Track progress and errors → `HierarchicalProgressTracker`

4. **Reporting Phase**
   - Generate final report → `HierarchicalMigrationReport`
   - Format output → `OutputFormatter`
   - Display results (CLI prints to stdout, TUI shows in progress display)

## Interface Modes

### TUI Mode (`--tui`)
- Interactive form-based configuration with real-time validation
- Live progress display with visual indicators
- Scrollable log viewer
- Keyboard shortcuts (Q/Ctrl+C: quit, Ctrl+R: reset, F1: help)
- Modal screens for errors and help
- Runs migration in worker thread to keep UI responsive

### CLI Mode (default)
- Traditional command-line interface
- Arguments override environment variables
- Progress printed to stdout
- Suitable for automation and scripting
- Returns appropriate exit codes (0: success, 1: error, 130: interrupted)
