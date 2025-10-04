# Design Document: Textual TUI Interface

## Overview

This design introduces a Terminal User Interface (TUI) for the DOCX to Notion migration tool using the Textual framework. The TUI provides an interactive, form-based alternative to the existing CLI, making the tool more accessible to users who prefer visual interfaces. The design maintains separation of concerns by creating a new TUI module that reuses existing business logic from the orchestrator and services.

## Architecture

### High-Level Structure

```
src/docx_to_notion/
├── interfaces/                  # New shared interface layer
│   ├── __init__.py
│   ├── migration_runner.py      # Shared migration execution logic
│   └── output_formatter.py      # Shared report formatting
├── tui/                         # New TUI module
│   ├── __init__.py
│   ├── app.py                   # Main Textual application
│   ├── widgets/                 # Custom widgets
│   │   ├── __init__.py
│   │   ├── config_form.py       # Configuration form widget
│   │   └── progress_display.py # Migration progress widget
│   └── styles/                  # CSS styling
│       └── app.tcss             # Textual CSS
├── cli.py                       # Refactored CLI (uses interfaces/)
├── main.py                      # Updated entry point (add TUI mode)
└── [existing modules...]
```

### Component Interaction

```mermaid
graph TD
    A[main.py] -->|--tui flag| B[TUI App]
    A -->|default| C[CLI]
    B --> D[ConfigForm Widget]
    B --> E[ProgressDisplay Widget]
    C --> H[Shared Interfaces]
    B --> H
    H --> F[ConfigManager]
    H --> G[HierarchicalMigrationOrchestrator]
    H --> I[OutputFormatter]
    D --> F
    E --> I
```

The shared interfaces layer provides:
1. **MigrationRunner** - Common logic for executing migrations with progress tracking
2. **OutputFormatter** - Shared report formatting for both CLI and TUI
3. Both CLI and TUI use these abstractions to avoid code duplication

## Components and Interfaces

### 0. Shared Interface Layer

#### MigrationRunner (`interfaces/migration_runner.py`)

**Purpose:** Encapsulate common migration execution logic used by both CLI and TUI.

**Key Responsibilities:**
- Initialize orchestrator with configuration
- Execute migration with progress callbacks
- Handle errors consistently
- Return standardized results

**Interface:**
```python
from typing import Callable, Optional
from docx_to_notion.models.config import HierarchicalConfig
from docx_to_notion.models.tracking import HierarchicalMigrationReport

class MigrationRunner:
    """Shared migration execution logic for CLI and TUI."""
    
    def __init__(
        self,
        config: HierarchicalConfig,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        log_callback: Optional[Callable[[str, str], None]] = None
    ):
        """Initialize migration runner.
        
        Args:
            config: Validated hierarchical configuration
            progress_callback: Optional callback for progress updates (current, total, status)
            log_callback: Optional callback for log messages (message, level)
        """
        
    def validate_root_page(self) -> None:
        """Validate root page accessibility.
        
        Raises:
            ValueError: If root page is not accessible
        """
        
    def run(self) -> HierarchicalMigrationReport:
        """Execute migration and return report.
        
        Returns:
            Migration report with results
            
        Raises:
            Exception: If migration fails critically
        """
```

#### OutputFormatter (`interfaces/output_formatter.py`)

**Purpose:** Provide consistent report formatting for both CLI and TUI.

**Key Responsibilities:**
- Format migration reports
- Calculate statistics and percentages
- Generate human-readable summaries
- Format error lists

**Interface:**
```python
from docx_to_notion.models.tracking import HierarchicalMigrationReport

class OutputFormatter:
    """Shared output formatting for migration reports."""
    
    @staticmethod
    def format_report(report: HierarchicalMigrationReport) -> str:
        """Format migration report as string.
        
        Args:
            report: Migration report to format
            
        Returns:
            Formatted report string
        """
        
    @staticmethod
    def format_summary(report: HierarchicalMigrationReport) -> dict[str, str]:
        """Format report summary as key-value pairs.
        
        Args:
            report: Migration report
            
        Returns:
            Dictionary of formatted statistics
        """
        
    @staticmethod
    def format_duration(seconds: float) -> str:
        """Format duration in human-readable format.
        
        Args:
            seconds: Duration in seconds
            
        Returns:
            Formatted duration string (e.g., "2.5 minutes")
        """
        
    @staticmethod
    def calculate_percentage(count: int, total: int) -> str:
        """Calculate and format percentage.
        
        Args:
            count: Count value
            total: Total value
            
        Returns:
            Formatted percentage string (e.g., "75.0%")
        """
```

### 1. TUI Application (`tui/app.py`)

**Purpose:** Main Textual application that manages the overall TUI lifecycle and screen composition.

**Key Responsibilities:**
- Initialize and compose the TUI layout
- Manage screen transitions (config → migration → results)
- Handle keyboard shortcuts and navigation
- Coordinate between widgets

**Interface:**
```python
class DocxToNotionTUI(App):
    """Main TUI application for DOCX to Notion migration."""
    
    CSS_PATH = "styles/app.tcss"
    TITLE = "DOCX to Notion Migration Tool"
    
    def compose(self) -> ComposeResult:
        """Compose the application layout."""
        
    def on_mount(self) -> None:
        """Initialize application state on mount."""
        
    def action_quit(self) -> None:
        """Handle quit action."""
        
    async def start_migration(self, config: HierarchicalConfig) -> None:
        """Start migration with validated config using MigrationRunner."""
```

### 2. Configuration Form Widget (`tui/widgets/config_form.py`)

**Purpose:** Interactive form for collecting migration configuration parameters.

**Key Responsibilities:**
- Display input fields for API key, folder path, and page ID
- Load and pre-populate values from environment/config files
- Validate inputs in real-time
- Emit events when form is submitted

**Interface:**
```python
class ConfigForm(Widget):
    """Configuration form widget with validation."""
    
    class Submitted(Message):
        """Message emitted when form is submitted with valid data."""
        def __init__(self, config: HierarchicalConfig) -> None:
            self.config = config
            super().__init__()
    
    def compose(self) -> ComposeResult:
        """Compose form inputs."""
        
    def on_input_changed(self, event: Input.Changed) -> None:
        """Handle input changes and validate."""
        
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle form submission."""
        
    def validate_form(self) -> tuple[bool, list[str]]:
        """Validate all form fields."""
        
    def load_existing_config(self) -> None:
        """Load config from environment/files."""
```

**Widget Composition:**
- `Input` widget for API key (password mode for masking)
- `Input` widget for folder path with validation
- `Input` widget for Notion page ID with format validation
- `Static` widgets for labels and help text
- `Button` for form submission
- `Static` for displaying validation errors

### 3. Progress Display Widget (`tui/widgets/progress_display.py`)

**Purpose:** Real-time display of migration progress and results.

**Key Responsibilities:**
- Show current migration status
- Display progress bar and statistics
- Stream log messages
- Show final report

**Interface:**
```python
class ProgressDisplay(Widget):
    """Migration progress display widget."""
    
    def compose(self) -> ComposeResult:
        """Compose progress display elements."""
        
    def update_progress(
        self,
        current: int,
        total: int,
        status: str
    ) -> None:
        """Update progress bar and status."""
        
    def add_log_message(self, message: str, level: str = "INFO") -> None:
        """Add a log message to the display."""
        
    def show_report(self, report: HierarchicalMigrationReport) -> None:
        """Display final migration report."""
```

**Widget Composition:**
- `ProgressBar` for visual progress indication
- `Static` for status text
- `RichLog` for streaming log messages
- `Static` for final report display

### 4. Refactored CLI (`cli.py`)

**Purpose:** Update CLI to use shared MigrationRunner and OutputFormatter.

**Changes:**
```python
def run_migration(args: argparse.Namespace) -> int:
    """Execute the migration process using shared runner."""
    try:
        # ... existing setup code ...
        
        # Create migration runner with CLI-specific callbacks
        runner = MigrationRunner(
            config=config,
            log_callback=lambda msg, level: logger.log(
                getattr(logging, level), msg
            )
        )
        
        # Validate root page
        runner.validate_root_page()
        
        # Run migration
        report = runner.run()
        
        # Display report using shared formatter
        formatter = OutputFormatter()
        print(formatter.format_report(report))
        
        # Return exit code
        return 0 if report.failed_documents == 0 else 1
        
    except Exception as e:
        # ... error handling ...
```

### 5. Updated Main Entry Point (`main.py`)

**Purpose:** Add TUI mode to the existing CLI entry point.

**Changes:**
```python
def create_parser() -> argparse.ArgumentParser:
    """Create and configure the argument parser."""
    parser = argparse.ArgumentParser(...)
    
    # Add new TUI flag
    parser.add_argument(
        "--tui",
        action="store_true",
        help="Launch interactive TUI mode instead of CLI"
    )
    
    return parser

def main():
    """Main entry point for the CLI."""
    parser = create_parser()
    args = parser.parse_args()
    
    # Launch TUI if flag is set
    if args.tui:
        from docx_to_notion.tui.app import DocxToNotionTUI
        app = DocxToNotionTUI()
        app.run()
        return
    
    # Otherwise, continue with existing CLI logic
    validate_arguments(args)
    from docx_to_notion.cli import run_migration
    sys.exit(run_migration(args))
```

## Data Models

### TUI State Model

```python
from enum import Enum
from dataclasses import dataclass

class TUIState(Enum):
    """TUI application states."""
    CONFIG = "config"           # Collecting configuration
    VALIDATING = "validating"   # Validating inputs
    MIGRATING = "migrating"     # Migration in progress
    COMPLETED = "completed"     # Migration finished
    ERROR = "error"             # Error state

@dataclass
class FormData:
    """Form input data."""
    api_key: str = ""
    folder_path: str = ""
    page_id: str = ""
    batch_size: int = 10
    retry_limit: int = 3
    preserve_root_title: bool = True
```

### Validation Result Model

```python
@dataclass
class ValidationResult:
    """Result of form validation."""
    is_valid: bool
    errors: dict[str, str]  # field_name -> error_message
    
    def add_error(self, field: str, message: str) -> None:
        """Add a validation error."""
        self.errors[field] = message
```

## Error Handling

### Validation Errors

**Strategy:** Display inline validation errors next to the relevant input field.

**Implementation:**
- Each input field has an associated `Static` widget for error messages
- Validation runs on input change (debounced) and on submit
- Error messages are styled with red text
- Submit button is disabled when validation errors exist

**Example Error Messages:**
- API Key: "API key cannot be empty"
- Folder Path: "Folder does not exist or is not accessible"
- Page ID: "Invalid format. Must be 32-character hexadecimal string"

### Migration Errors

**Strategy:** Display errors in the progress log and final report.

**Implementation:**
- Errors are caught from the orchestrator
- Error messages are logged to the `RichLog` widget with ERROR level
- Failed files are listed in the final report
- User can scroll through error log
- Option to save error log to file

### Critical Errors

**Strategy:** Show modal dialog for critical errors that prevent operation.

**Implementation:**
- Use Textual's `Screen` with modal behavior
- Display error message and stack trace (if available)
- Provide options: "View Logs", "Exit"
- Ensure terminal state is restored on exit

## Testing Strategy

### Unit Tests

**Target:** Individual widget behavior and validation logic

**Test Cases:**
1. **ConfigForm Validation**
   - Test empty field validation
   - Test page ID format validation
   - Test folder path existence validation
   - Test config loading from environment

2. **ProgressDisplay Updates**
   - Test progress bar updates
   - Test log message addition
   - Test report rendering

3. **State Management**
   - Test state transitions
   - Test form data persistence

**Tools:** pytest with textual testing utilities

### Integration Tests

**Target:** TUI interaction with existing services

**Test Cases:**
1. **Config Loading**
   - Test loading from .env file
   - Test loading from config.json
   - Test CLI argument override

2. **Migration Execution**
   - Test successful migration flow
   - Test error handling during migration
   - Test progress updates

**Tools:** pytest with mocked Notion API

### Manual Testing

**Target:** User experience and visual appearance

**Test Scenarios:**
1. Launch TUI and verify layout
2. Test keyboard navigation
3. Test form validation feedback
4. Test migration progress display
5. Test terminal resize behavior
6. Test on different terminal emulators

## Layout and Styling

### Main Layout

```
┌─────────────────────────────────────────────────────────────┐
│ DOCX to Notion Migration Tool                               │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Configuration                                              │
│  ─────────────────────────────────────────────────────────  │
│                                                             │
│  Notion API Key: [**************************]              │
│                                                             │
│  Source Folder:  [/path/to/documents        ] [Browse]     │
│                                                             │
│  Root Page ID:   [a1b2c3d4e5f6789012345678] [Validate]     │
│                                                             │
│  Advanced Options:                                          │
│    Batch Size: [10]  Retry Limit: [3]                      │
│    [✓] Preserve Root Title                                  │
│                                                             │
│                                    [Start Migration]        │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### Progress Layout

```
┌─────────────────────────────────────────────────────────────┐
│ Migration in Progress                                       │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Status: Processing documents...                            │
│  ████████████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░  45%         │
│                                                             │
│  Folders:   12/15                                           │
│  Documents: 45/100                                          │
│  Errors:    2                                               │
│                                                             │
│  ─────────────────────────────────────────────────────────  │
│  Log:                                                       │
│  ┌───────────────────────────────────────────────────────┐ │
│  │ [INFO] Processing folder: /docs/project-a             │ │
│  │ [INFO] Created page: Project A Overview              │ │
│  │ [ERROR] Failed to convert: document.docx              │ │
│  │ [INFO] Processing folder: /docs/project-b             │ │
│  │                                                       │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                             │
│                                          [Cancel]           │
└─────────────────────────────────────────────────────────────┘
```

### Textual CSS Styling (`tui/styles/app.tcss`)

```css
Screen {
    background: $surface;
}

#config-form {
    width: 80;
    height: auto;
    margin: 2 4;
    padding: 2;
    border: solid $primary;
}

Input {
    width: 100%;
    margin: 1 0;
}

Input.-password {
    background: $surface-darken-1;
}

.error-message {
    color: $error;
    text-style: italic;
}

Button {
    margin: 1 2;
}

Button.-primary {
    background: $primary;
}

#progress-display {
    width: 100%;
    height: 100%;
    padding: 2;
}

ProgressBar {
    width: 100%;
    margin: 1 0;
}

RichLog {
    width: 100%;
    height: 1fr;
    border: solid $accent;
    margin: 1 0;
}
```

## Integration with Existing Architecture

### Reuse of Existing Components

The TUI design maximizes reuse of existing components:

1. **ConfigManager** - Used for loading and validating configuration
2. **HierarchicalMigrationOrchestrator** - Used for executing migration
3. **HierarchicalConfig** - Used as the configuration data model
4. **HierarchicalMigrationReport** - Used for displaying results

### Async Execution

The TUI runs the migration in an async context to prevent blocking the UI:

```python
async def start_migration(self, config: HierarchicalConfig) -> None:
    """Start migration without blocking UI."""
    # Create runner with TUI-specific callbacks
    runner = MigrationRunner(
        config=config,
        progress_callback=self.update_progress,
        log_callback=self.add_log_message
    )
    
    # Run in worker thread
    await self.run_worker(
        runner.run,
        thread=True
    )

def update_progress(self, current: int, total: int, status: str) -> None:
    """Callback for progress updates from runner."""
    self.query_one(ProgressDisplay).update_progress(current, total, status)

def add_log_message(self, message: str, level: str) -> None:
    """Callback for log messages from runner."""
    self.query_one(ProgressDisplay).add_log_message(message, level)
```

### Shared Logic Benefits

By extracting common logic into the `interfaces/` layer:

1. **No Code Duplication** - Migration execution logic exists in one place
2. **Consistent Behavior** - Both CLI and TUI behave identically
3. **Easier Testing** - Test shared logic once, not twice
4. **Easier Maintenance** - Bug fixes and improvements benefit both interfaces
5. **Clear Separation** - Interface-specific code (CLI printing, TUI widgets) stays separate from business logic

## Dependencies

### New Dependencies

Add to `pyproject.toml`:

```toml
[project]
dependencies = [
    # ... existing dependencies ...
    "textual>=0.47.0",
]
```

### Textual Framework Features Used

- **App**: Main application class
- **Widget**: Base class for custom widgets
- **Input**: Text input with validation and password mode
- **Button**: Clickable buttons
- **Static**: Static text display
- **ProgressBar**: Visual progress indication
- **RichLog**: Scrollable log display with rich formatting
- **Container**: Layout container
- **Reactive**: Reactive variables for state management
- **Message**: Custom event system
- **Worker**: Background task execution

## Accessibility Considerations

1. **Keyboard Navigation**: All interactive elements accessible via Tab/Shift+Tab
2. **Screen Reader Support**: Proper labels and ARIA-like attributes
3. **Color Contrast**: High contrast color scheme for readability
4. **Resize Handling**: Responsive layout that adapts to terminal size
5. **Error Feedback**: Clear, descriptive error messages
6. **Focus Indicators**: Visual indication of focused element

## Future Enhancements

Potential improvements for future iterations:

1. **Folder Browser Widget**: Visual tree-based folder selection
2. **Config Profiles**: Save and load configuration presets
3. **Dry Run Mode**: Preview migration without executing
4. **Pause/Resume**: Ability to pause and resume migrations
5. **Dark/Light Themes**: User-selectable color schemes
6. **Export Reports**: Save migration reports to file
7. **Interactive Help**: Context-sensitive help system
