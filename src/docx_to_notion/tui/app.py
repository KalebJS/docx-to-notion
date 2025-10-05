"""Main TUI application for DOCX to Notion migration."""

import traceback

from textual.app import App, ComposeResult
from textual.reactive import reactive
from textual.widgets import Header, Footer
from textual.screen import ModalScreen
from textual.containers import Container
from textual.widgets import Static, Button

from docx_to_notion.models.config import HierarchicalConfig
from docx_to_notion.models.tracking import HierarchicalMigrationReport
from docx_to_notion.interfaces.migration_runner import MigrationRunner
from docx_to_notion.tui.widgets.config_form import ConfigForm
from docx_to_notion.tui.widgets.progress_display import ProgressDisplay


class ErrorScreen(ModalScreen[None]):
    """Modal screen for displaying critical errors."""
    
    def __init__(self, error_message: str, stack_trace: str | None = None) -> None:
        """Initialize error screen.
        
        Args:
            error_message: Error message to display
            stack_trace: Optional stack trace
        """
        super().__init__()
        self.error_message: str = error_message
        self.stack_trace: str | None = stack_trace
    
    def compose(self) -> ComposeResult:
        """Compose error screen layout."""
        with Container(id="error-dialog"):
            yield Static("Critical Error", classes="error-title")
            yield Static(self.error_message, classes="error-message")
            
            if self.stack_trace:
                yield Static("Stack Trace:", classes="error-label")
                yield Static(self.stack_trace, classes="error-trace")
            
            with Container(classes="button-container"):
                yield Button("Exit", variant="error", id="exit-button")
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button press."""
        if event.button.id == "exit-button":
            self.app.exit()


class DocxToNotionTUI(App[None]):
    """Main TUI application for DOCX to Notion migration.
    
    This application provides an interactive terminal interface for configuring
    and executing DOCX to Notion migrations. It manages the workflow from
    configuration input through migration execution to final report display.
    """
    
    CSS_PATH = "styles/app.tcss"
    TITLE = "DOCX to Notion Migration Tool"
    
    # Reactive variables for app state
    current_screen: reactive[str] = reactive("config")  # "config" or "migration"
    config: HierarchicalConfig | None = None
    report: HierarchicalMigrationReport | None = None
    
    BINDINGS = [
        ("q", "quit", "Quit"),
        ("ctrl+c", "quit", "Quit"),
        ("ctrl+r", "reset", "Reset"),
        ("f1", "help", "Help"),
    ]
    
    def compose(self) -> ComposeResult:
        """Compose the application layout.
        
        Yields:
            Application widgets including header, config form, progress display, and footer
        """
        # Add header with app title
        yield Header()
        
        # Add ConfigForm widget
        yield ConfigForm(id="config-form-widget")
        
        # Add ProgressDisplay widget (initially hidden)
        progress_display = ProgressDisplay()
        progress_display.display = False
        yield progress_display
        
        # Add footer with keyboard shortcuts
        yield Footer()
    
    def on_mount(self) -> None:
        """Initialize application state on mount.
        
        Sets up the initial state showing the configuration form and hiding
        the progress display. Also checks terminal size and displays warning
        if terminal is too small.
        """
        # Check terminal size
        self._check_terminal_size()
        
        # Initialize state
        self.current_screen = "config"
        
        # Show ConfigForm and hide ProgressDisplay
        config_form = self.query_one("#config-form-widget", ConfigForm)
        config_form.display = True
        
        progress_display = self.query_one(ProgressDisplay)
        progress_display.display = False
    
    def _check_terminal_size(self) -> None:
        """Check if terminal meets minimum size requirements.
        
        Displays a warning message if the terminal is smaller than 80x24 characters.
        """
        # Define minimum terminal size
        MIN_WIDTH = 80
        MIN_HEIGHT = 24
        
        # Get current terminal size
        size = self.size
        
        # Check if terminal is too small
        if size.width < MIN_WIDTH or size.height < MIN_HEIGHT:
            warning_message = (
                f"Terminal size is {size.width}x{size.height}. "
                f"Minimum recommended size is {MIN_WIDTH}x{MIN_HEIGHT}.\n"
                f"Please resize your terminal for the best experience."
            )
            self.notify(warning_message, severity="warning", timeout=10)
    
    def on_config_form_submitted(self, message: ConfigForm.Submitted) -> None:
        """Handle ConfigForm.Submitted message.
        
        Args:
            message: Submitted message containing validated config
        """
        # Store submitted config in app state
        self.config = message.config
        
        # Transition to migration screen
        self._transition_to_migration()
    
    def _transition_to_migration(self) -> None:
        """Transition from config screen to migration screen.
        
        Hides the config form and shows the progress display, then starts
        the migration process.
        """
        # Update state
        self.current_screen = "migration"
        
        # Hide config form
        config_form = self.query_one("#config-form-widget", ConfigForm)
        config_form.display = False
        
        # Show progress display
        progress_display = self.query_one(ProgressDisplay)
        progress_display.display = True
        
        # Start migration in a thread worker
        _ = self.run_worker(self.start_migration, thread=True, exclusive=True)
    
    def start_migration(self) -> None:
        """Start migration with validated config using MigrationRunner.
        
        This method runs the migration in a worker thread to prevent blocking
        the UI. It creates a MigrationRunner with callbacks for progress updates
        and log messages, then executes the migration and displays the final report.
        """
        if self.config is None:
            return
        
        # Get progress display widget
        progress_display = self.query_one(ProgressDisplay)
        
        # Define update_progress callback
        def update_progress(current: int, total: int, status: str) -> None:
            """Callback for progress updates from runner.
            
            Args:
                current: Current progress value
                total: Total progress value
                status: Status message
            """
            self.call_from_thread(progress_display.update_progress, current, total, status)
        
        # Define add_log_message callback
        def add_log_message(message: str, level: str) -> None:
            """Callback for log messages from runner.
            
            Args:
                message: Log message
                level: Log level (INFO, WARNING, ERROR, etc.)
            """
            self.call_from_thread(progress_display.add_log_message, message, level)
        
        # Define update_statistics callback
        def update_statistics(
            folders_current: int, 
            folders_total: int, 
            documents_current: int, 
            documents_total: int, 
            errors: int,
            ai_optimizations: int = 0,
            ai_successes: int = 0
        ) -> None:
            """Callback for statistics updates from runner.
            
            Args:
                folders_current: Current number of folders processed
                folders_total: Total number of folders
                documents_current: Current number of documents processed
                documents_total: Total number of documents
                errors: Number of errors encountered
                ai_optimizations: Number of AI optimizations attempted
                ai_successes: Number of successful AI optimizations
            """
            self.call_from_thread(
                progress_display.update_statistics,
                folders_current=folders_current,
                folders_total=folders_total,
                documents_current=documents_current,
                documents_total=documents_total,
                errors=errors,
                ai_optimizations=ai_optimizations,
                ai_successes=ai_successes
            )
        
        # Create MigrationRunner with config and callbacks
        runner = MigrationRunner(
            config=self.config,
            progress_callback=update_progress,
            log_callback=add_log_message,
            statistics_callback=update_statistics
        )
        
        try:
            # Validate root page
            add_log_message("Validating root page...", "INFO")
            runner.validate_root_page()
            
            # Run migration
            add_log_message("Starting migration...", "INFO")
            report = runner.run()
            
            # Store report
            self.report = report
            
            # Display report
            self.call_from_thread(progress_display.show_report, report)
            
        except Exception as e:
            # Handle critical errors
            add_log_message(f"Migration failed: {str(e)}", "ERROR")
            self._handle_critical_error(e)

    
    def _handle_critical_error(self, error: Exception) -> None:
        """Handle critical errors by displaying error screen.
        
        Args:
            error: Exception that occurred
        """
        # Get stack trace
        stack_trace = "".join(traceback.format_exception(type(error), error, error.__traceback__))
        
        # Create and push error screen
        error_screen = ErrorScreen(
            error_message=str(error),
            stack_trace=stack_trace
        )
        _ = self.push_screen(error_screen)
    
    def on_resize(self) -> None:
        """Handle terminal resize events."""
        # Check terminal size on resize
        self._check_terminal_size()
    
    def on_unmount(self) -> None:
        """Ensure terminal state is restored on exit.
        
        This method is called when the app is unmounting, ensuring that
        the terminal is left in a clean state.
        """
        # Textual handles terminal restoration automatically,
        # but we can add any cleanup logic here if needed
        pass
    
    async def action_quit(self) -> None:
        """Handle quit action (Ctrl+C / Q).
        
        Exits the application cleanly.
        """
        self.exit()
    
    def action_reset(self) -> None:
        """Handle reset action (Ctrl+R).
        
        Returns to the configuration screen, allowing the user to start over.
        """
        # Only allow reset if not currently migrating
        if self.current_screen == "migration":
            # Check if migration is complete by checking if report exists
            if self.report is not None:
                # Reset state
                self.current_screen = "config"
                self.config = None
                self.report = None
                
                # Show config form
                config_form = self.query_one("#config-form-widget", ConfigForm)
                config_form.display = True
                
                # Hide progress display
                progress_display = self.query_one(ProgressDisplay)
                progress_display.display = False
    
    def action_help(self) -> None:
        """Handle help action (F1).
        
        Displays help screen with keyboard shortcuts and usage information.
        """
        help_text = """
╔══════════════════════════════════════════════════════════════════════╗
║           DOCX to Notion Migration Tool - Help                       ║
╚══════════════════════════════════════════════════════════════════════╝

KEYBOARD SHORTCUTS
──────────────────────────────────────────────────────────────────────
  Q / Ctrl+C         Quit the application
  Ctrl+R             Return to configuration screen (after migration)
  F1                 Show this help screen
  Tab / Shift+Tab    Navigate between form fields
  Enter              Submit form / Activate button
  ↑ / ↓              Scroll through logs during migration

CONFIGURATION FIELDS
──────────────────────────────────────────────────────────────────────
  Notion API Key
    • Your Notion integration token (starts with 'ntn_')
    • Get it from: https://www.notion.so/my-integrations
    • Create a new integration and copy the token
    • Keep this token secure!

  Source Folder
    • Absolute path to folder containing DOCX files
    • Example: /Users/username/Documents/migration-files
    • The tool will recursively scan all subdirectories
    • Folder structure will be preserved in Notion

  Root Page ID
    • 32-character hexadecimal ID of target Notion page
    • Find it in the page URL: notion.so/workspace/PAGE_ID
    • Must share the page with your integration first
    • Click "..." → "Add connections" → Select your integration

MIGRATION PROCESS
──────────────────────────────────────────────────────────────────────
  1. Fill in all required configuration fields
  2. The form validates inputs in real-time
  3. Click "Start Migration" when all fields are valid
  4. Monitor progress with live updates and logs
  5. Review the final report when complete
  6. Press Ctrl+R to start a new migration

VALIDATION ERRORS
──────────────────────────────────────────────────────────────────────
  • Error messages appear below each field in red
  • Fix errors before submitting the form
  • Common issues:
    - API key doesn't start with 'ntn_'
    - Folder path doesn't exist or isn't accessible
    - Page ID format is incorrect (must be 32 hex characters)
    - Page hasn't been shared with your integration

TIPS
──────────────────────────────────────────────────────────────────────
  • Test with a small folder first before migrating large sets
  • Ensure your terminal is at least 80x24 characters
  • Check logs during migration for detailed progress
  • Failed files are listed in the final report
  • You can scroll through logs using arrow keys

For more information, see the README or project documentation.
        """
        
        # Create help screen
        help_screen = HelpScreen(help_text)
        _ = self.push_screen(help_screen)


class HelpScreen(ModalScreen[None]):
    """Modal screen for displaying help information."""
    
    def __init__(self, help_text: str) -> None:
        """Initialize help screen.
        
        Args:
            help_text: Help text to display
        """
        super().__init__()
        self.help_text: str = help_text
    
    def compose(self) -> ComposeResult:
        """Compose help screen layout."""
        with Container(id="help-dialog"):
            yield Static("Help", classes="help-title")
            yield Static(self.help_text, classes="help-text")
            yield Button("Close", variant="primary", id="close-button")
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button press."""
        if event.button.id == "close-button":
            _ = self.dismiss()
