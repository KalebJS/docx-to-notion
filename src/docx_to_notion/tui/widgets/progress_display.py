"""Progress display widget for migration execution."""

from datetime import datetime
from textual.app import ComposeResult
from textual.containers import Container, Vertical
from textual.widgets import ProgressBar, RichLog, Static
from textual.widget import Widget

from docx_to_notion.models.tracking import HierarchicalMigrationReport
from docx_to_notion.interfaces.output_formatter import OutputFormatter


class ProgressDisplay(Widget):
    """Migration progress display widget."""

    def __init__(self) -> None:
        """Initialize progress display."""
        super().__init__()
        self._folders_current = 0
        self._folders_total = 0
        self._documents_current = 0
        self._documents_total = 0
        self._errors = 0
        self._ai_optimizations = 0
        self._ai_successes = 0

    def compose(self) -> ComposeResult:
        """Compose progress display elements."""
        with Vertical(id="progress-container"):
            yield Static("Status: Initializing...", id="status-text")
            yield ProgressBar(total=100, show_eta=False, id="progress-bar")
            
            with Container(id="stats-container"):
                yield Static("Folders: 0/0", id="stat-folders")
                yield Static("Documents: 0/0", id="stat-documents")
                yield Static("Errors: 0", id="stat-errors")
                yield Static("AI Optimizations: 0/0", id="stat-ai-optimizations", classes="hidden")
            
            yield Static("Log Messages:", id="log-header")
            yield RichLog(id="log-messages", wrap=True, highlight=True, markup=True)
            
            yield Container(id="report-container", classes="hidden")

    def update_progress(self, current: int, total: int, status: str) -> None:
        """
        Update progress bar and status.

        Args:
            current: Current progress value
            total: Total progress value
            status: Status message to display
        """
        # Update progress bar
        progress_bar = self.query_one("#progress-bar", ProgressBar)
        progress_bar.update(total=total if total > 0 else 100)
        progress_bar.update(progress=current)

        # Update status text
        status_text = self.query_one("#status-text", Static)
        status_text.update(f"Status: {status}")

    def update_statistics(
        self,
        folders_current: int = None,
        folders_total: int = None,
        documents_current: int = None,
        documents_total: int = None,
        errors: int = None,
        ai_optimizations: int = None,
        ai_successes: int = None,
    ) -> None:
        """
        Update statistics display.

        Args:
            folders_current: Current number of folders processed
            folders_total: Total number of folders
            documents_current: Current number of documents processed
            documents_total: Total number of documents
            errors: Number of errors encountered
            ai_optimizations: Number of AI optimizations attempted
            ai_successes: Number of successful AI optimizations
        """
        # Update internal state
        if folders_current is not None:
            self._folders_current = folders_current
        if folders_total is not None:
            self._folders_total = folders_total
        if documents_current is not None:
            self._documents_current = documents_current
        if documents_total is not None:
            self._documents_total = documents_total
        if errors is not None:
            self._errors = errors
        if ai_optimizations is not None:
            self._ai_optimizations = ai_optimizations
        if ai_successes is not None:
            self._ai_successes = ai_successes

        # Update display
        stat_folders = self.query_one("#stat-folders", Static)
        stat_folders.update(f"Folders: {self._folders_current}/{self._folders_total}")

        stat_documents = self.query_one("#stat-documents", Static)
        stat_documents.update(f"Documents: {self._documents_current}/{self._documents_total}")

        stat_errors = self.query_one("#stat-errors", Static)
        stat_errors.update(f"Errors: {self._errors}")
        
        # Show AI optimization stats if any optimizations have been attempted
        stat_ai = self.query_one("#stat-ai-optimizations", Static)
        if self._ai_optimizations > 0:
            stat_ai.remove_class("hidden")
            stat_ai.update(f"AI Optimizations: {self._ai_successes}/{self._ai_optimizations}")

    def add_log_message(self, message: str, level: str = "INFO") -> None:
        """
        Add a log message to the display.

        Args:
            message: Log message to display
            level: Log level (ERROR, WARNING, INFO)
        """
        # Format timestamp
        timestamp = datetime.now().strftime("%H:%M:%S")

        # Apply color coding based on log level
        level_colors = {
            "ERROR": "red",
            "WARNING": "yellow",
            "INFO": "white",
            "DEBUG": "dim",
        }

        color = level_colors.get(level.upper(), "white")

        # Format message with markup
        formatted_message = f"[{color}][{timestamp}] [{level}] {message}[/{color}]"

        # Add to RichLog
        log_widget = self.query_one("#log-messages", RichLog)
        log_widget.write(formatted_message)

    def show_report(self, report: HierarchicalMigrationReport) -> None:
        """
        Display final migration report.

        Args:
            report: Migration report to display
        """
        # Format report using OutputFormatter
        formatted_report = OutputFormatter.format_report(report)

        # Get report container
        report_container = self.query_one("#report-container", Container)

        # Clear existing content
        report_container.remove_children()

        # Create report display with proper formatting
        report_lines = formatted_report.split("\n")
        report_text = []

        for line in report_lines:
            # Make root page URL clickable if present
            if "Root page URL:" in line and report.root_page_url:
                # Use the report's root_page_url directly to avoid parsing issues
                url = report.root_page_url
                # Create a simple non-clickable display since Textual link markup can be problematic
                report_text.append(f"Root page URL:        {url}")
            # Highlight failed files in red
            elif line.strip().startswith("•"):
                report_text.append(f"[red]{line}[/red]")
            elif line.strip().startswith("Error:"):
                report_text.append(f"[red dim]{line}[/red dim]")
            else:
                report_text.append(line)

        # Add formatted report to container
        # Disable markup to avoid parsing issues with URLs
        report_static = Static("\n".join(report_text), id="report-text", markup=True)
        report_container.mount(report_static)

        # Show the report container
        report_container.remove_class("hidden")

        # Add final log message
        self.add_log_message("Migration completed. Report displayed below.", "INFO")
