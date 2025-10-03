# Project Structure

## Architecture Pattern

Service-oriented architecture with clear separation of concerns:
- **Models**: Data classes and type definitions
- **Services**: Business logic components (single responsibility)
- **Utils**: Cross-cutting utilities (logging, config)
- **Orchestrator**: Coordinates service interactions
- **CLI**: User interface and command-line handling

## Directory Layout

```
src/docx_to_notion/
├── models/                      # Data models (dataclasses)
│   ├── config.py               # Configuration model
│   ├── conversion.py           # Conversion result models
│   ├── file_system.py          # File/folder node models
│   └── tracking.py             # Progress tracking models
├── services/                    # Core business logic
│   ├── docx_converter.py       # DOCX → Markdown conversion
│   ├── markdown_transformer.py # Markdown → Notion blocks
│   ├── hierarchical_migration_orchestrator.py  # Main orchestration logic
│   ├── hierarchical_page_creator.py  # Hierarchical page creation
│   ├── embedded_database_creator.py  # Embedded database creation
│   ├── database_entry_manager.py     # Database entry management
│   ├── root_page_manager.py     # Root page management
│   ├── folder_scanner.py       # Recursive folder scanning
│   ├── hierarchy_mapper.py     # Tree structure building
│   ├── progress_tracker.py     # Progress and reporting
│   ├── error_handler.py        # Error handling strategies
│   └── rate_limiter.py         # API rate limiting
├── utils/                       # Utilities
│   ├── config_manager.py       # Config loading/validation
│   └── logger.py               # Logging setup
├── cli.py                       # CLI execution logic
└── main.py                      # Entry point
```

## Code Conventions

- **Type Hints**: Use type hints for all function signatures
- **Docstrings**: Google-style docstrings for classes and public methods
- **Logging**: Use module-level loggers (`logger = logging.getLogger(__name__)`)
- **Error Handling**: Explicit try-except blocks with detailed logging
- **Line Length**: 120 characters (enforced by Black and Ruff)
- **Naming**: 
  - Classes: PascalCase
  - Functions/methods: snake_case
  - Constants: UPPER_SNAKE_CASE
  - Private methods: prefix with `_`

## Key Design Patterns

- **Dependency Injection**: Services receive dependencies via constructor
- **Separation of Concerns**: Each service has a single, well-defined responsibility
- **Orchestration**: `HierarchicalMigrationOrchestrator` coordinates the pipeline without business logic
- **Immutable Config**: Configuration is loaded once and passed through the system
- **Breadth-First Processing**: Parent nodes processed before children to maintain hierarchy

## Processing Pipeline

1. Setup root page and create root database → `RootPageManager`
2. Scan folder structure → `FolderScanner`
3. Build hierarchy tree → `HierarchyMapper`
4. Process folders in parent-first order → `HierarchicalPageCreator`
   - Create folder pages with embedded databases
   - Add folder entries to parent databases
5. Process documents → `HierarchicalPageCreator` + `DatabaseEntryManager`
   - Convert DOCX → Markdown → Notion blocks → Create document pages
   - Add document entries to parent folder databases
6. Track progress and errors → `HierarchicalProgressTracker`
7. Generate final report → `HierarchicalMigrationReport`
