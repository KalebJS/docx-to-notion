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
│   ├── notion_page_creator.py  # Notion API page creation
│   ├── folder_scanner.py       # Recursive folder scanning
│   ├── hierarchy_mapper.py     # Tree structure building
│   ├── progress_tracker.py     # Progress and reporting
│   ├── error_handler.py        # Error handling strategies
│   └── rate_limiter.py         # API rate limiting
├── utils/                       # Utilities
│   ├── config_manager.py       # Config loading/validation
│   └── logger.py               # Logging setup
├── orchestrator.py              # Main orchestration logic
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
- **Orchestration**: `MigrationOrchestrator` coordinates the pipeline without business logic
- **Immutable Config**: Configuration is loaded once and passed through the system
- **Breadth-First Processing**: Parent nodes processed before children to maintain hierarchy

## Processing Pipeline

1. Scan folder structure → `FolderScanner`
2. Build hierarchy tree → `HierarchyMapper`
3. Get processing order (parent-first) → `HierarchyMapper`
4. For each node:
   - If folder: Create empty Notion page
   - If file: Convert DOCX → Markdown → Notion blocks → Create page
5. Track progress and errors → `ProgressTracker`
6. Generate final report → `MigrationReport`
