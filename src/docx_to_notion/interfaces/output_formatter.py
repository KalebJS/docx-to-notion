"""Shared output formatting for migration reports."""

from docx_to_notion.models.tracking import HierarchicalMigrationReport


class OutputFormatter:
    """Shared output formatting for migration reports."""

    @staticmethod
    def format_report(report: HierarchicalMigrationReport) -> str:
        """
        Format migration report as string.

        Args:
            report: Migration report to format

        Returns:
            Formatted report string
        """
        lines = []
        lines.append("=" * 60)
        lines.append("HIERARCHICAL MIGRATION REPORT")
        lines.append("=" * 60)
        lines.append("")

        # Summary statistics
        lines.append(f"Total folders:        {report.total_folders}")
        lines.append(f"Total documents:      {report.total_documents}")
        lines.append(f"Folders created:      {report.folders_created}")
        lines.append(f"Successful documents: {report.successful_documents}")
        lines.append(
            f"Documents processed:  {report.documents_processed} "
            f"({OutputFormatter.calculate_percentage(report.successful_documents, report.total_documents)}% successful)"
        )
        lines.append(f"Failed documents:     {report.failed_documents}")
        lines.append("")
        
        # AI optimization statistics (if any optimizations were attempted)
        if report.ai_optimizations_attempted > 0:
            lines.append("AI Optimization:")
            lines.append(f"  Attempted:          {report.ai_optimizations_attempted}")
            lines.append(f"  Successful:         {report.ai_optimizations_successful}")
            lines.append(f"  Failed (fallback):  {report.ai_optimizations_failed}")
            success_rate = OutputFormatter.calculate_percentage(
                report.ai_optimizations_successful, 
                report.ai_optimizations_attempted
            )
            lines.append(f"  Success rate:       {success_rate}%")
            lines.append("")

        # Root page information
        if report.root_page_url:
            lines.append(f"Root page URL:        {report.root_page_url}")
            lines.append("")

        # Duration
        lines.append(f"Duration:             {OutputFormatter.format_duration(report.duration_seconds)}")
        lines.append("")

        # Failed files details
        if report.failed_files:
            lines.append("Failed Files:")
            lines.append("-" * 60)
            for file_path, error_message in report.failed_files:
                lines.append(f"  • {file_path}")
                lines.append(f"    Error: {error_message}")
                lines.append("")

        return "\n".join(lines)

    @staticmethod
    def format_summary(report: HierarchicalMigrationReport) -> dict[str, str]:
        """
        Format report summary as key-value pairs.

        Args:
            report: Migration report

        Returns:
            Dictionary of formatted statistics
        """
        summary = {
            "total_folders": str(report.total_folders),
            "total_documents": str(report.total_documents),
            "folders_created": str(report.folders_created),
            "documents_processed": str(report.documents_processed),
            "successful_documents": str(report.successful_documents),
            "success_rate": f"{OutputFormatter.calculate_percentage(report.successful_documents, report.total_documents)}%",
            "failed_documents": str(report.failed_documents),
            "duration": OutputFormatter.format_duration(report.duration_seconds),
        }

        if report.root_page_url:
            summary["root_page_url"] = report.root_page_url

        return summary

    @staticmethod
    def format_duration(seconds: float) -> str:
        """
        Format duration in human-readable format.

        Args:
            seconds: Duration in seconds

        Returns:
            Formatted duration string (e.g., "2.5 minutes")
        """
        minutes = seconds / 60

        if minutes < 1:
            return f"{seconds:.1f} seconds"
        else:
            return f"{minutes:.1f} minutes ({seconds:.1f} seconds)"

    @staticmethod
    def calculate_percentage(count: int, total: int) -> str:
        """
        Calculate and format percentage.

        Args:
            count: Count value
            total: Total value

        Returns:
            Formatted percentage string (e.g., "75.0")
        """
        if total == 0:
            return "0.0"
        return f"{(count / total * 100):.1f}"
