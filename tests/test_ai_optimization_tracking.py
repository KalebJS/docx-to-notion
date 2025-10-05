"""Tests for AI optimization tracking in progress tracker and reports."""

import pytest
from docx_to_notion.services.progress_tracker import HierarchicalProgressTracker
from docx_to_notion.models.tracking import HierarchicalMigrationReport


class TestAiOptimizationTracking:
    """Test AI optimization tracking in progress tracker."""
    
    def test_ai_optimization_tracking_initialization(self):
        """Test that AI optimization counters are initialized to zero."""
        tracker = HierarchicalProgressTracker(
            total_folders=5,
            total_documents=10,
            root_page_id="test-page-id"
        )
        
        assert tracker.ai_optimizations_attempted == 0
        assert tracker.ai_optimizations_successful == 0
        assert tracker.ai_optimizations_failed == 0
    
    def test_log_ai_optimization_start_increments_attempted(self):
        """Test that logging AI optimization start increments attempted counter."""
        tracker = HierarchicalProgressTracker(
            total_folders=5,
            total_documents=10,
            root_page_id="test-page-id"
        )
        
        tracker.log_ai_optimization_start("test_document.docx")
        
        assert tracker.ai_optimizations_attempted == 1
        assert tracker.ai_optimizations_successful == 0
        assert tracker.ai_optimizations_failed == 0
    
    def test_log_ai_optimization_success_increments_successful(self):
        """Test that logging AI optimization success increments successful counter."""
        tracker = HierarchicalProgressTracker(
            total_folders=5,
            total_documents=10,
            root_page_id="test-page-id"
        )
        
        tracker.log_ai_optimization_start("test_document.docx")
        tracker.log_ai_optimization_success("test_document.docx")
        
        assert tracker.ai_optimizations_attempted == 1
        assert tracker.ai_optimizations_successful == 1
        assert tracker.ai_optimizations_failed == 0
    
    def test_log_ai_optimization_fallback_increments_failed(self):
        """Test that logging AI optimization fallback increments failed counter."""
        tracker = HierarchicalProgressTracker(
            total_folders=5,
            total_documents=10,
            root_page_id="test-page-id"
        )
        
        tracker.log_ai_optimization_start("test_document.docx")
        tracker.log_ai_optimization_fallback("test_document.docx", "PDF conversion failed")
        
        assert tracker.ai_optimizations_attempted == 1
        assert tracker.ai_optimizations_successful == 0
        assert tracker.ai_optimizations_failed == 1
    
    def test_multiple_ai_optimizations_tracked_correctly(self):
        """Test that multiple AI optimizations are tracked correctly."""
        tracker = HierarchicalProgressTracker(
            total_folders=5,
            total_documents=10,
            root_page_id="test-page-id"
        )
        
        # Document 1: Success
        tracker.log_ai_optimization_start("doc1.docx")
        tracker.log_ai_optimization_success("doc1.docx")
        
        # Document 2: Fallback
        tracker.log_ai_optimization_start("doc2.docx")
        tracker.log_ai_optimization_fallback("doc2.docx", "Timeout")
        
        # Document 3: Success
        tracker.log_ai_optimization_start("doc3.docx")
        tracker.log_ai_optimization_success("doc3.docx")
        
        assert tracker.ai_optimizations_attempted == 3
        assert tracker.ai_optimizations_successful == 2
        assert tracker.ai_optimizations_failed == 1
    
    def test_ai_optimization_statistics_in_report(self):
        """Test that AI optimization statistics are included in the report."""
        tracker = HierarchicalProgressTracker(
            total_folders=5,
            total_documents=10,
            root_page_id="test-page-id"
        )
        
        # Simulate some AI optimizations
        tracker.log_ai_optimization_start("doc1.docx")
        tracker.log_ai_optimization_success("doc1.docx")
        
        tracker.log_ai_optimization_start("doc2.docx")
        tracker.log_ai_optimization_fallback("doc2.docx", "API error")
        
        # Generate report
        report = tracker.generate_hierarchical_report()
        
        assert isinstance(report, HierarchicalMigrationReport)
        assert report.ai_optimizations_attempted == 2
        assert report.ai_optimizations_successful == 1
        assert report.ai_optimizations_failed == 1
    
    def test_report_with_no_ai_optimizations(self):
        """Test that report works correctly when no AI optimizations are attempted."""
        tracker = HierarchicalProgressTracker(
            total_folders=5,
            total_documents=10,
            root_page_id="test-page-id"
        )
        
        # Generate report without any AI optimizations
        report = tracker.generate_hierarchical_report()
        
        assert report.ai_optimizations_attempted == 0
        assert report.ai_optimizations_successful == 0
        assert report.ai_optimizations_failed == 0
    
    def test_statistics_callback_includes_ai_optimization_data(self):
        """Test that statistics callback receives AI optimization data."""
        callback_data = {}
        
        def statistics_callback(
            folders_current, 
            folders_total, 
            documents_current, 
            documents_total, 
            errors,
            ai_optimizations,
            ai_successes
        ):
            callback_data['ai_optimizations'] = ai_optimizations
            callback_data['ai_successes'] = ai_successes
        
        tracker = HierarchicalProgressTracker(
            total_folders=5,
            total_documents=10,
            root_page_id="test-page-id",
            statistics_callback=statistics_callback
        )
        
        # Trigger AI optimization events
        tracker.log_ai_optimization_start("doc1.docx")
        tracker.log_ai_optimization_success("doc1.docx")
        
        # Verify callback received the data
        assert callback_data['ai_optimizations'] == 1
        assert callback_data['ai_successes'] == 1


class TestAiOptimizationReportFormatting:
    """Test AI optimization statistics in report formatting."""
    
    def test_report_includes_ai_optimization_section_when_attempted(self):
        """Test that formatted report includes AI optimization section when optimizations were attempted."""
        from docx_to_notion.interfaces.output_formatter import OutputFormatter
        
        report = HierarchicalMigrationReport(
            total_folders=5,
            total_documents=10,
            folders_created=5,
            documents_processed=10,
            successful_documents=8,
            failed_documents=2,
            failed_files=[],
            duration_seconds=120.5,
            root_page_url="https://notion.so/test-page",
            ai_optimizations_attempted=8,
            ai_optimizations_successful=6,
            ai_optimizations_failed=2
        )
        
        formatted = OutputFormatter.format_report(report)
        
        # Check that AI optimization section is present
        assert "AI Optimization:" in formatted
        assert "Attempted:          8" in formatted
        assert "Successful:         6" in formatted
        assert "Failed (fallback):  2" in formatted
        assert "Success rate:       75.0%" in formatted
    
    def test_report_excludes_ai_optimization_section_when_not_attempted(self):
        """Test that formatted report excludes AI optimization section when no optimizations were attempted."""
        from docx_to_notion.interfaces.output_formatter import OutputFormatter
        
        report = HierarchicalMigrationReport(
            total_folders=5,
            total_documents=10,
            folders_created=5,
            documents_processed=10,
            successful_documents=8,
            failed_documents=2,
            failed_files=[],
            duration_seconds=120.5,
            root_page_url="https://notion.so/test-page",
            ai_optimizations_attempted=0,
            ai_optimizations_successful=0,
            ai_optimizations_failed=0
        )
        
        formatted = OutputFormatter.format_report(report)
        
        # Check that AI optimization section is NOT present
        assert "AI Optimization:" not in formatted
        assert "Attempted:" not in formatted or "AI Optimization:" not in formatted
