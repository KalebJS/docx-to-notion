"""Shared migration execution logic for CLI and TUI."""

import logging
from typing import Callable

from docx_to_notion.models.config import HierarchicalConfig
from docx_to_notion.models.tracking import HierarchicalMigrationReport
from docx_to_notion.services.hierarchical_migration_orchestrator import HierarchicalMigrationOrchestrator


logger = logging.getLogger(__name__)


class MigrationRunner:
    """Shared migration execution logic for CLI and TUI."""

    def __init__(
        self,
        config: HierarchicalConfig,
        progress_callback: Callable[[int, int, str], None] | None = None,
        log_callback: Callable[[str, str], None] | None = None,
        statistics_callback: Callable[[int, int, int, int, int], None] | None = None,
    ):
        """Initialize migration runner.

        Args:
            config: Validated hierarchical configuration
            progress_callback: Optional callback for progress updates (current, total, status)
            log_callback: Optional callback for log messages (message, level)
            statistics_callback: Optional callback for statistics updates (folders_current, folders_total, documents_current, documents_total, errors)
        """
        self.config: HierarchicalConfig = config
        self.progress_callback: Callable[[int, int, str], None] | None = progress_callback
        self.log_callback: Callable[[str, str], None] | None = log_callback
        self.statistics_callback: Callable[[int, int, int, int, int], None] | None = statistics_callback
        self.orchestrator: HierarchicalMigrationOrchestrator | None = None

    def validate_root_page(self) -> None:
        """Validate root page accessibility.

        This method creates the orchestrator (which initializes the Notion client)
        and validates that the root page is accessible.

        Raises:
            ValueError: If root page is not accessible
        """
        logger.info("Initializing hierarchical migration orchestrator")
        self._log("Initializing hierarchical migration orchestrator", "INFO")

        # Create orchestrator (this initializes the Notion client)
        # Pass callbacks to orchestrator
        self.orchestrator = HierarchicalMigrationOrchestrator(
            self.config,
            progress_callback=self.progress_callback,
            log_callback=self.log_callback,
            statistics_callback=self.statistics_callback
        )

        logger.info("Validating root page accessibility")
        self._log("Validating root page accessibility", "INFO")

        try:
            # Validate root page using the orchestrator's root page manager
            _ = self.orchestrator.root_page_manager.validate_root_page()
            logger.info("Root page is accessible")
            self._log("Root page is accessible", "INFO")
        except ValueError as e:
            logger.error(f"Root page accessibility validation failed: {e}")
            self._log(f"Root page validation failed: {e}", "ERROR")
            raise

    def run(self) -> HierarchicalMigrationReport:
        """Execute migration and return report.

        Returns:
            Migration report with results

        Raises:
            Exception: If migration fails critically
            ValueError: If validate_root_page() was not called first
        """
        if self.orchestrator is None:
            raise ValueError("Must call validate_root_page() before run()")

        logger.info("Starting migration process")
        self._log("Starting migration", "INFO")

        try:
            # Execute migration
            report = self.orchestrator.run()

            # Log completion
            if report.failed_documents > 0:
                logger.warning(f"Migration completed with {report.failed_documents} errors")
                self._log(f"Migration completed with {report.failed_documents} errors", "WARNING")
            else:
                logger.info("Migration completed successfully")
                self._log("Migration completed successfully", "INFO")

            return report

        except Exception as e:
            logger.error(f"Migration failed with exception: {e}", exc_info=True)
            self._log(f"Migration failed: {e}", "ERROR")
            raise

    def _log(self, message: str, level: str) -> None:
        """Send log message to callback if provided.

        Args:
            message: Log message
            level: Log level (INFO, WARNING, ERROR, etc.)
        """
        if self.log_callback:
            self.log_callback(message, level)
