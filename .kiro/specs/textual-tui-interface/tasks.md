# Implementation Plan

- [x] 1. Add Textual dependency
  - Add `textual>=0.47.0` to `pyproject.toml` dependencies
  - _Requirements: 5.1_

- [x] 2. Create shared interfaces layer
  - _Requirements: 6.1, 6.2_

- [x] 2.1 Implement OutputFormatter
  - Create `src/docx_to_notion/interfaces/__init__.py`
  - Create `src/docx_to_notion/interfaces/output_formatter.py`
  - Implement `format_report()` method to format HierarchicalMigrationReport as string
  - Implement `format_summary()` method to return key-value statistics
  - Implement `format_duration()` method for human-readable time formatting
  - Implement `calculate_percentage()` static method
  - Extract formatting logic from existing `cli.py` `print_migration_report()` function
  - _Requirements: 6.1, 6.2_

- [x] 2.2 Implement MigrationRunner
  - Create `src/docx_to_notion/interfaces/migration_runner.py`
  - Implement `__init__()` to accept config and optional callbacks
  - Implement `validate_root_page()` method using ConfigManager logic
  - Implement `run()` method that creates orchestrator and executes migration
  - Add progress callback invocations during migration execution
  - Add log callback invocations for key events
  - Extract common migration logic from existing `cli.py` `run_migration()` function
  - _Requirements: 4.1, 4.2, 4.3, 6.1, 6.2_

- [x] 3. Refactor CLI to use shared interfaces
  - _Requirements: 6.1, 6.2_

- [x] 3.1 Update cli.py to use MigrationRunner
  - Modify `run_migration()` to instantiate MigrationRunner with config
  - Replace direct orchestrator usage with runner.run()
  - Add log callback that writes to logger
  - Remove duplicated migration execution logic
  - _Requirements: 6.1, 6.2_

- [x] 3.2 Update cli.py to use OutputFormatter
  - Replace `print_migration_report()` implementation with OutputFormatter.format_report()
  - Remove `_percentage()` helper function (now in OutputFormatter)
  - Ensure output format remains identical to previous implementation
  - _Requirements: 6.1, 6.2_

- [x] 4. Create TUI base structure
  - _Requirements: 5.1, 5.2, 5.3_

- [x] 4.1 Create TUI module structure
  - Create `src/docx_to_notion/tui/__init__.py`
  - Create `src/docx_to_notion/tui/widgets/__init__.py`
  - Create `src/docx_to_notion/tui/styles/` directory
  - _Requirements: 5.1_

- [x] 4.2 Create base Textual CSS styling
  - Create `src/docx_to_notion/tui/styles/app.tcss`
  - Define base screen styling with background color
  - Define input field styling with width and margin
  - Define button styling with primary variant
  - Define error message styling with red color
  - Define progress bar and log styling
  - _Requirements: 8.1, 8.2, 8.3_

- [x] 5. Implement ConfigForm widget
  - _Requirements: 1.1, 1.2, 1.3, 2.1, 2.2, 2.3, 3.1, 3.2, 3.3, 6.1, 6.2, 7.1, 7.2, 7.4_

- [x] 5.1 Create ConfigForm widget structure
  - Create `src/docx_to_notion/tui/widgets/config_form.py`
  - Define `ConfigForm` class extending Textual Widget
  - Define `Submitted` message class for form submission events
  - Implement `compose()` method with Container layout
  - _Requirements: 1.1, 2.1, 3.1_

- [x] 5.2 Add form input fields
  - Add Input widget for API key with password mode
  - Add Input widget for folder path
  - Add Input widget for Notion page ID
  - Add Static widgets for field labels
  - Add Button widget for form submission
  - Add Static widgets for displaying validation errors (initially hidden)
  - _Requirements: 1.1, 1.2, 1.3, 2.1, 2.2, 2.3, 3.1, 3.2, 3.3_

- [x] 5.3 Implement configuration loading
  - Implement `load_existing_config()` method
  - Use ConfigManager to load from environment variables and config files
  - Pre-populate input fields with loaded values
  - Mask API key display if pre-populated
  - Call `load_existing_config()` in widget mount lifecycle
  - _Requirements: 6.1, 6.2_

- [x] 5.4 Implement form validation
  - Implement `validate_form()` method returning tuple of (is_valid, errors)
  - Validate API key is not empty
  - Validate folder path exists and is a directory
  - Validate page ID format using HierarchicalConfig._is_valid_notion_page_id()
  - Return dictionary of field-specific error messages
  - _Requirements: 1.4, 2.2, 2.3, 3.2, 3.3, 7.1, 7.2_

- [x] 5.5 Implement real-time validation feedback
  - Implement `on_input_changed()` handler for Input.Changed events
  - Debounce validation to avoid excessive checks (use Textual's set_timer)
  - Update error message Static widgets based on validation results
  - Show/hide error messages dynamically
  - Disable submit button when validation errors exist
  - _Requirements: 1.4, 2.2, 2.3, 3.2, 3.3, 7.1, 7.2, 7.4_

- [x] 5.6 Implement form submission
  - Implement `on_button_pressed()` handler for submit button
  - Run full form validation on submit
  - Create HierarchicalConfig from form values if valid
  - Post Submitted message with config to parent app
  - Display validation errors if form is invalid
  - _Requirements: 4.1, 7.1, 7.2_

- [x] 6. Implement ProgressDisplay widget
  - _Requirements: 4.2, 4.3, 4.4, 7.2, 7.3_

- [x] 6.1 Create ProgressDisplay widget structure
  - Create `src/docx_to_notion/tui/widgets/progress_display.py`
  - Define `ProgressDisplay` class extending Textual Widget
  - Implement `compose()` method with layout containers
  - _Requirements: 4.2, 4.3_

- [x] 6.2 Add progress display components
  - Add Static widget for status text
  - Add ProgressBar widget for visual progress
  - Add Static widgets for statistics (folders, documents, errors)
  - Add RichLog widget for scrollable log messages
  - Add Container for final report display (initially hidden)
  - _Requirements: 4.2, 4.3, 4.4_

- [x] 6.3 Implement progress update methods
  - Implement `update_progress()` method accepting current, total, status
  - Update ProgressBar with current/total values
  - Update status Static widget with status text
  - Update statistics Static widgets
  - _Requirements: 4.2, 4.3_

- [x] 6.4 Implement log message handling
  - Implement `add_log_message()` method accepting message and level
  - Format log messages with timestamp and level
  - Add formatted messages to RichLog widget
  - Apply color coding based on log level (ERROR=red, WARNING=yellow, INFO=white)
  - _Requirements: 4.3, 7.2, 7.3_

- [x] 6.5 Implement report display
  - Implement `show_report()` method accepting HierarchicalMigrationReport
  - Use OutputFormatter.format_report() to format report
  - Display formatted report in report container
  - Show root page URL as clickable link if available
  - List failed files with error messages
  - _Requirements: 4.4_

- [x] 7. Implement main TUI application
  - _Requirements: 4.1, 4.2, 4.3, 4.4, 5.1, 5.2, 5.3, 8.1, 8.2, 8.3_

- [x] 7.1 Create TUI app structure
  - Create `src/docx_to_notion/tui/app.py`
  - Define `DocxToNotionTUI` class extending Textual App
  - Set CSS_PATH to "styles/app.tcss"
  - Set TITLE to "DOCX to Notion Migration Tool"
  - Define reactive variables for app state (current_screen, config, report)
  - _Requirements: 5.1, 5.2_

- [x] 7.2 Implement app composition and layout
  - Implement `compose()` method
  - Add Header widget with app title
  - Add ConfigForm widget
  - Add ProgressDisplay widget (initially hidden)
  - Add Footer widget with keyboard shortcuts
  - _Requirements: 5.1, 5.2, 8.1_

- [x] 7.3 Implement configuration screen logic
  - Implement `on_mount()` to initialize app state
  - Show ConfigForm and hide ProgressDisplay on mount
  - Implement handler for ConfigForm.Submitted message
  - Store submitted config in app state
  - Transition to migration screen when config is submitted
  - _Requirements: 4.1, 5.1, 5.2_

- [x] 7.4 Implement migration execution
  - Implement `start_migration()` async method
  - Create MigrationRunner with config and callbacks
  - Define `update_progress()` callback to update ProgressDisplay
  - Define `add_log_message()` callback to add logs to ProgressDisplay
  - Run migration in worker thread using run_worker()
  - Handle migration completion and display report
  - _Requirements: 4.1, 4.2, 4.3, 4.4_

- [x] 7.5 Implement error handling
  - Wrap migration execution in try-except block
  - Display critical errors in modal dialog or error screen
  - Provide option to view detailed logs on error
  - Ensure terminal state is restored on exit
  - _Requirements: 5.3, 7.3, 7.5_

- [x] 7.6 Implement keyboard shortcuts
  - Implement `action_quit()` for Ctrl+C / Q to exit
  - Add keybinding for returning to config screen (Ctrl+R)
  - Add keybinding for viewing help (F1)
  - Document shortcuts in footer
  - _Requirements: 5.1, 5.3_

- [x] 8. Update main entry point
  - _Requirements: 5.1, 5.2_

- [x] 8.1 Add TUI flag to argument parser
  - Modify `create_parser()` in `src/docx_to_notion/main.py`
  - Add `--tui` argument with action="store_true"
  - Add help text explaining TUI mode
  - Update examples in epilog to include TUI usage
  - _Requirements: 5.1, 5.2_

- [x] 8.2 Add TUI launch logic
  - Modify `main()` function in `src/docx_to_notion/main.py`
  - Check if `args.tui` is True
  - Import DocxToNotionTUI if TUI mode is requested
  - Instantiate and run TUI app
  - Return without calling CLI run_migration()
  - _Requirements: 5.1, 5.2_

- [x] 9. Add responsive layout handling
  - _Requirements: 8.1, 8.2, 8.3, 8.4_

- [x] 9.1 Implement terminal size detection
  - Add minimum terminal size check in TUI app on_mount()
  - Define minimum size as 80x24 characters
  - Display warning message if terminal is too small
  - Provide instructions to resize terminal
  - _Requirements: 8.3, 8.4_

- [x] 9.2 Implement responsive widget sizing
  - Use Textual's responsive units (fr, %) in CSS
  - Ensure widgets scale with terminal size
  - Add scrolling to containers that may overflow
  - Test layout at various terminal sizes (80x24, 120x40, 200x60)
  - _Requirements: 8.1, 8.2_

- [x] 10. Documentation and examples
  - _Requirements: 5.1, 5.2_

- [x] 10.1 Update README with TUI usage
  - Add section describing TUI mode
  - Add example command: `docx-to-notion --tui`
  - Add screenshot or ASCII art of TUI interface
  - Document keyboard shortcuts
  - _Requirements: 5.1, 5.2_

- [x] 10.2 Add inline help to TUI
  - Add help text to ConfigForm explaining each field
  - Add tooltips or help messages for validation errors
  - Add help screen accessible via F1 key
  - Document all keyboard shortcuts in help screen
  - _Requirements: 5.1, 5.2_
