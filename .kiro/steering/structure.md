---
inclusion: always
---

# Project Structure

## Architecture

Service-oriented with clear separation:
- **Models**: Dataclasses for data structures
- **Services**: Business logic (single responsibility)
- **Interfaces**: Shared CLI/TUI logic (DRY)
- **TUI**: Textual-based terminal interface
- **Utils**: Cross-cutting concerns (logging, config)
- **CLI**: Command-line execution
- **Main**: Entry point and argument parsing

## Directory Layout

```
src/docx_to_notion/
├── models/                      # Dataclasses
│   ├── config.py               # Config, HierarchicalConfig
│   ├── conversion.py           # Conversion results
│   ├── database.py             # Database schemas
│   ├── file_system.py          # File/folder nodes
│   └── tracking.py             # Progress tracking
├── services/                    # Business logic
│   ├── docx_converter.py       # DOCX → Markdown
│   ├── docx_to_pdf_converter.py # DOCX → PDF (for AI visual analysis)
│   ├── langchain_client.py     # LangChain/OpenRouter API client
│   ├── ai_markdown_optimizer.py # AI-powered markdown optimization
│   ├── markdown_transformer.py # Markdown → Notion blocks
│   ├── notion_page_creator.py  # Notion API page creation
│   ├── hierarchical_migration_orchestrator.py  # Pipeline coordinator
│   ├── hierarchical_page_creator.py  # Hierarchical page creation
│   ├── embedded_database_creator.py  # Inline database creation
│   ├── database_entry_manager.py     # Database row management
│   ├── root_page_manager.py    # Root page setup
│   ├── folder_scanner.py       # Recursive folder scanning
│   ├── hierarchy_mapper.py     # Tree structure building
│   ├── progress_tracker.py     # Progress tracking
│   ├── error_handler.py        # Error handling
│   └── rate_limiter.py         # API rate limiting
├── interfaces/                  # Shared CLI/TUI logic
│   ├── migration_runner.py     # Migration execution
│   └── output_formatter.py     # Report formatting
├── tui/                         # Terminal UI (Textual)
│   ├── app.py                  # Main TUI app
│   ├── widgets/                # Custom widgets
│   │   ├── config_form.py      # Configuration form
│   │   └── progress_display.py # Progress display
│   └── styles/
│       └── app.tcss            # Textual CSS
├── utils/
│   ├── config_manager.py       # Config loading/validation
│   └── logger.py               # Logging setup
├── cli.py                       # CLI execution
└── main.py                      # Entry point
```

## Code Conventions

- **Type Hints**: Required. Use Python 3.13+ syntax (`|` not `Union`, `str | None` not `Optional[str]`)
- **Docstrings**: Google-style for classes and public methods
- **Logging**: Module-level only: `logger = logging.getLogger(__name__)`
- **Error Handling**: Explicit try-except with detailed logging
- **Line Length**: 120 characters (Black/Ruff enforced)
- **Naming**: 
  - Classes: `PascalCase`
  - Functions/methods: `snake_case`
  - Constants: `UPPER_SNAKE_CASE`
  - Private: `_prefix`
- **Dataclasses**: Use `@dataclass` for data models with default values
- **Callbacks**: Services accept optional callbacks for progress/logging (enables real-time UI)

## Design Patterns

- **Dependency Injection**: Services receive dependencies via constructor
- **Single Responsibility**: Each service has one purpose
- **Shared Interfaces**: `MigrationRunner` and `OutputFormatter` eliminate CLI/TUI duplication
- **Orchestration**: `HierarchicalMigrationOrchestrator` coordinates without business logic
- **Immutable Config**: Load once, pass through system
- **Parent-First Processing**: Process parents before children for hierarchy
- **Callback Pattern**: Optional callbacks for real-time updates
- **Worker Threads**: TUI uses Textual's `run_worker` to prevent blocking
- **Graceful Degradation**: AI optimization always falls back to original markdown on failure
- **Multimodal AI**: Combines text (markdown) and visual (PDF) analysis for better results

## Processing Pipeline

1. **Configuration**
   - Parse CLI args or collect TUI form input
   - Load from env vars or JSON file
   - Validate (page ID format, folder existence, etc.)

2. **Initialization**
   - Create `MigrationRunner` with config and callbacks
   - Initialize `HierarchicalMigrationOrchestrator`
   - Validate root page accessibility

3. **Migration**
   - Setup root page → `RootPageManager` (clear content, preserve title, create root database)
   - Scan folders → `FolderScanner`
   - Build tree → `HierarchyMapper`
   - Process folders → `HierarchicalPageCreator` + `DatabaseEntryManager` (create row, add inline database)
   - Process documents → `HierarchicalPageCreator` + `DatabaseEntryManager`:
     - Convert DOCX → Markdown (`DocxConverter`)
     - **Optional**: Optimize markdown with AI (`AiMarkdownOptimizer` → `DocxToPdfConverter` + `LangChainClient`)
     - Transform markdown → Notion blocks (`MarkdownTransformer`)
     - Create database row with content
   - Track progress → `HierarchicalProgressTracker`

4. **Reporting**
   - Generate report → `HierarchicalMigrationReport`
   - Format output → `OutputFormatter`
   - Display (CLI: stdout, TUI: progress display)

## Interface Modes

**TUI** (`--tui`): Interactive scrollable form with all configuration options (required, optional, AI optimization), real-time validation, live progress, scrollable logs, keyboard shortcuts (Q/Ctrl+C: quit, Ctrl+R: reset, F1: help), worker threads. Loads settings from `.env` file and allows editing all values.

**CLI** (default): Traditional command-line, args override env vars, stdout output, automation-friendly, exit codes (0: success, 1: error, 130: interrupted). Supports all configuration options via flags.
