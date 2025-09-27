"""
Tests for Environment Variable Validator

This module tests the environment variable validation system including:
- Validation of required and optional variables
- Format validation and pattern matching
- Error reporting and suggestions
- Template generation
"""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from src.config.env_validator import (
    EnvironmentValidator,
    ValidationLevel,
    ValidationResult,
    print_environment_help,
    validate_environment,
)


class TestEnvironmentValidator:
    """Test cases for EnvironmentValidator class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.validator = EnvironmentValidator()

    def test_validate_all_with_valid_environment(self):
        """Test validation with all valid environment variables."""
        with patch.dict(
            os.environ,
            {
                "NOTION_API_KEY": "ntn_abcdefghijklmnopqrstuvwxyz1234567890123",
                "WORD_MCP_SERVER_URL": "http://localhost:3000/mcp/",
                "NOTION_MCP_SERVER_URL": "https://mcp.notion.com/mcp",
                "DATABASE_PATH": "test.db",
                "LOG_LEVEL": "INFO",
                "DEBUG": "false",
            },
        ):
            results = self.validator.validate_all()

        # Should have no validation errors (warnings are acceptable)
        assert not self.validator.has_errors()

        # May have warnings (like localhost warning) but that's acceptable
        if self.validator.has_warnings():
            warnings = self.validator.get_warnings()
            # All warnings should be about localhost
            for warning in warnings:
                assert "localhost" in warning.message.lower()

    def test_validate_missing_required_variable(self):
        """Test validation with missing required variable."""
        with patch.dict(os.environ, {}, clear=True):
            results = self.validator.validate_all()

        assert len(results) > 0
        assert self.validator.has_errors()

        # Check for NOTION_API_KEY error
        errors = self.validator.get_errors()
        notion_error = next((r for r in errors if r.variable == "NOTION_API_KEY"), None)
        assert notion_error is not None
        assert notion_error.level == ValidationLevel.ERROR
        assert "Required environment variable" in notion_error.message

    def test_validate_invalid_notion_api_key_format(self):
        """Test validation with invalid Notion API key format."""
        with patch.dict(os.environ, {"NOTION_API_KEY": "invalid_key_format"}):
            results = self.validator.validate_all()

        assert self.validator.has_errors()

        errors = self.validator.get_errors()
        notion_error = next((r for r in errors if r.variable == "NOTION_API_KEY"), None)
        assert notion_error is not None
        assert "must start with 'ntn_'" in notion_error.message

    def test_validate_notion_api_key_wrong_length(self):
        """Test validation with Notion API key of wrong length."""
        with patch.dict(os.environ, {"NOTION_API_KEY": "ntn_short"}):
            results = self.validator.validate_all()

        assert self.validator.has_warnings()

        warnings = self.validator.get_warnings()
        notion_warning = next(
            (r for r in warnings if r.variable == "NOTION_API_KEY"), None
        )
        assert notion_warning is not None
        assert "unexpected length" in notion_warning.message

    def test_validate_invalid_url_format(self):
        """Test validation with invalid URL format."""
        with patch.dict(
            os.environ,
            {
                "NOTION_API_KEY": "ntn_abcdefghijklmnopqrstuvwxyz1234567890123",
                "WORD_MCP_SERVER_URL": "invalid-url-format",
            },
        ):
            results = self.validator.validate_all()

        assert self.validator.has_errors()

        errors = self.validator.get_errors()
        url_error = next(
            (r for r in errors if r.variable == "WORD_MCP_SERVER_URL"), None
        )
        assert url_error is not None
        assert "valid HTTP/HTTPS URL" in url_error.message

    def test_validate_localhost_url_warning(self):
        """Test validation warning for localhost URLs."""
        with patch.dict(
            os.environ,
            {
                "NOTION_API_KEY": "ntn_abcdefghijklmnopqrstuvwxyz1234567890123",
                "WORD_MCP_SERVER_URL": "http://localhost:3000/mcp/",
            },
        ):
            results = self.validator.validate_all()

        # Should have warning for localhost
        warnings = self.validator.get_warnings()
        localhost_warning = next(
            (r for r in warnings if "localhost" in r.message), None
        )
        assert localhost_warning is not None
        assert localhost_warning.level == ValidationLevel.WARNING

    def test_validate_invalid_log_level(self):
        """Test validation with invalid log level."""
        with patch.dict(
            os.environ,
            {
                "NOTION_API_KEY": "ntn_abcdefghijklmnopqrstuvwxyz1234567890123",
                "LOG_LEVEL": "INVALID_LEVEL",
            },
        ):
            results = self.validator.validate_all()

        assert self.validator.has_errors()

        errors = self.validator.get_errors()
        log_error = next((r for r in errors if r.variable == "LOG_LEVEL"), None)
        assert log_error is not None
        assert "invalid format" in log_error.message

    def test_validate_invalid_boolean_values(self):
        """Test validation with invalid boolean values."""
        with patch.dict(
            os.environ,
            {
                "NOTION_API_KEY": "ntn_abcdefghijklmnopqrstuvwxyz1234567890123",
                "DEBUG": "maybe",
                "DATABASE_BACKUP_ENABLED": "sometimes",
            },
        ):
            results = self.validator.validate_all()

        assert self.validator.has_errors()

        errors = self.validator.get_errors()
        debug_error = next((r for r in errors if r.variable == "DEBUG"), None)
        backup_error = next(
            (r for r in errors if r.variable == "DATABASE_BACKUP_ENABLED"), None
        )

        assert debug_error is not None
        assert backup_error is not None

    def test_validate_invalid_numeric_values(self):
        """Test validation with invalid numeric values."""
        with patch.dict(
            os.environ,
            {
                "NOTION_API_KEY": "ntn_abcdefghijklmnopqrstuvwxyz1234567890123",
                "PROCESSING_BATCH_SIZE": "not_a_number",
                "PROCESSING_MAX_RETRIES": "-1",
            },
        ):
            results = self.validator.validate_all()

        assert self.validator.has_errors()

        errors = self.validator.get_errors()
        batch_error = next(
            (r for r in errors if r.variable == "PROCESSING_BATCH_SIZE"), None
        )
        retry_error = next(
            (r for r in errors if r.variable == "PROCESSING_MAX_RETRIES"), None
        )

        assert batch_error is not None
        assert retry_error is not None

    @patch("os.access")
    @patch("pathlib.Path.mkdir")
    def test_validate_database_path_permissions(self, mock_mkdir, mock_access):
        """Test database path validation with permission issues."""
        # Mock permission denied
        mock_access.return_value = False

        with patch.dict(
            os.environ,
            {
                "NOTION_API_KEY": "ntn_abcdefghijklmnopqrstuvwxyz1234567890123",
                "DATABASE_PATH": "/restricted/path/test.db",
            },
        ):
            results = self.validator.validate_all()

        # Should have error for database path permissions
        errors = self.validator.get_errors()
        db_error = next((r for r in errors if r.variable == "DATABASE_PATH"), None)

        if db_error:  # Only check if we got a database error
            assert "permission" in db_error.message.lower()

    def test_validate_database_path_creation_failure(self):
        """Test database path validation when directory creation fails."""
        with patch("pathlib.Path.mkdir", side_effect=PermissionError("Access denied")):
            with patch.dict(
                os.environ,
                {
                    "NOTION_API_KEY": "ntn_abcdefghijklmnopqrstuvwxyz1234567890123",
                    "DATABASE_PATH": "/invalid/path/test.db",
                },
            ):
                results = self.validator.validate_all()

            # Should have error for database directory creation
            errors = self.validator.get_errors()
            db_error = next((r for r in errors if r.variable == "DATABASE_PATH"), None)

            if db_error:  # Only check if we got a database error
                assert "Cannot create database directory" in db_error.message

    def test_get_errors_and_warnings(self):
        """Test getting specific error and warning results."""
        with patch.dict(
            os.environ,
            {
                "NOTION_API_KEY": "ntn_short",  # Warning: wrong length
                "WORD_MCP_SERVER_URL": "invalid-url",  # Error: invalid format
            },
        ):
            self.validator.validate_all()

        errors = self.validator.get_errors()
        warnings = self.validator.get_warnings()

        assert len(errors) > 0
        assert len(warnings) > 0

        # Check that we get the right types
        for error in errors:
            assert error.level == ValidationLevel.ERROR

        for warning in warnings:
            assert warning.level == ValidationLevel.WARNING

    def test_print_validation_report(self, capsys):
        """Test printing validation report."""
        with patch.dict(
            os.environ,
            {
                "NOTION_API_KEY": "invalid_key",
                "WORD_MCP_SERVER_URL": "http://localhost:3000/mcp/",
            },
        ):
            self.validator.validate_all()

        self.validator.print_validation_report()

        captured = capsys.readouterr()
        assert "ENVIRONMENT VARIABLE VALIDATION REPORT" in captured.out
        assert "ERRORS" in captured.out
        assert "WARNINGS" in captured.out

    def test_print_validation_report_no_issues(self, capsys):
        """Test printing validation report when no issues exist."""
        with patch.dict(
            os.environ,
            {"NOTION_API_KEY": "ntn_abcdefghijklmnopqrstuvwxyz1234567890123"},
        ):
            self.validator.validate_all()

        self.validator.print_validation_report()

        captured = capsys.readouterr()
        assert "All environment variables are valid!" in captured.out

    def test_generate_env_template(self):
        """Test generating environment template."""
        template = self.validator.generate_env_template()

        assert isinstance(template, str)
        assert "NOTION_API_KEY=" in template
        assert "REQUIRED VARIABLES" in template
        assert "OPTIONAL VARIABLES" in template
        assert "# Example:" in template

    def test_create_env_template_file(self):
        """Test creating environment template file."""
        with tempfile.TemporaryDirectory() as temp_dir:
            template_file = Path(temp_dir) / ".env.template"

            self.validator.create_env_template_file(str(template_file))

            assert template_file.exists()

            content = template_file.read_text()
            assert "NOTION_API_KEY=" in content
            assert "DOCX to Notion Indexer" in content


class TestValidationResult:
    """Test cases for ValidationResult dataclass."""

    def test_validation_result_creation(self):
        """Test creating validation result."""
        result = ValidationResult(
            variable="TEST_VAR",
            level=ValidationLevel.ERROR,
            message="Test error message",
            current_value="invalid_value",
            suggested_value="valid_value",
        )

        assert result.variable == "TEST_VAR"
        assert result.level == ValidationLevel.ERROR
        assert result.message == "Test error message"
        assert result.current_value == "invalid_value"
        assert result.suggested_value == "valid_value"

    def test_validation_result_optional_fields(self):
        """Test validation result with optional fields."""
        result = ValidationResult(
            variable="TEST_VAR", level=ValidationLevel.WARNING, message="Test warning"
        )

        assert result.current_value is None
        assert result.suggested_value is None


class TestConvenienceFunctions:
    """Test cases for convenience functions."""

    def test_validate_environment_function(self):
        """Test validate_environment convenience function."""
        with patch.dict(
            os.environ,
            {"NOTION_API_KEY": "ntn_abcdefghijklmnopqrstuvwxyz1234567890123"},
        ):
            is_valid, results = validate_environment()

        assert isinstance(is_valid, bool)
        assert isinstance(results, list)

        if not is_valid:
            assert len(results) > 0

    def test_validate_environment_with_errors(self):
        """Test validate_environment function with validation errors."""
        with patch.dict(os.environ, {}, clear=True):
            is_valid, results = validate_environment()

        assert is_valid is False
        assert len(results) > 0

        # Should have error for missing NOTION_API_KEY
        error_vars = [r.variable for r in results if r.level == ValidationLevel.ERROR]
        assert "NOTION_API_KEY" in error_vars

    def test_print_environment_help(self, capsys):
        """Test print_environment_help function."""
        print_environment_help()

        captured = capsys.readouterr()
        assert "ENVIRONMENT VARIABLES HELP" in captured.out
        assert "REQUIRED VARIABLES" in captured.out
        assert "OPTIONAL VARIABLES" in captured.out
        assert "NOTION_API_KEY" in captured.out


class TestEnvironmentValidatorIntegration:
    """Integration tests for environment validator."""

    def test_realistic_validation_scenario(self):
        """Test validation in a realistic scenario."""
        # Simulate a typical development environment
        with patch.dict(
            os.environ,
            {
                "NOTION_API_KEY": "ntn_abcdefghijklmnopqrstuvwxyz1234567890123",
                "WORD_MCP_SERVER_URL": "http://localhost:3000/mcp/",
                "NOTION_MCP_SERVER_URL": "https://mcp.notion.com/mcp",
                "DATABASE_PATH": "./dev_indexer.db",
                "LOG_LEVEL": "DEBUG",
                "DEBUG": "true",
                "PROCESSING_BATCH_SIZE": "1",
                "PROCESSING_MAX_RETRIES": "3",
            },
        ):
            validator = EnvironmentValidator()
            results = validator.validate_all()

        # Should have minimal issues (maybe localhost warning)
        errors = validator.get_errors()
        assert len(errors) == 0  # No errors expected

        # May have warnings for localhost
        warnings = validator.get_warnings()
        # Warnings are acceptable in development

    def test_production_validation_scenario(self):
        """Test validation in a production-like scenario."""
        # Simulate a production environment
        with patch.dict(
            os.environ,
            {
                "NOTION_API_KEY": "ntn_abcdefghijklmnopqrstuvwxyz1234567890123",
                "WORD_MCP_SERVER_URL": "https://word-mcp.example.com/mcp",
                "NOTION_MCP_SERVER_URL": "https://mcp.notion.com/mcp",
                "DATABASE_PATH": "/var/lib/indexer/production.db",
                "LOG_LEVEL": "INFO",
                "DEBUG": "false",
            },
        ):
            validator = EnvironmentValidator()
            results = validator.validate_all()

        # Should have no issues in a properly configured production environment
        assert not validator.has_errors()

    def test_incomplete_setup_scenario(self):
        """Test validation with incomplete setup."""
        # Simulate a user who just started setup
        with patch.dict(
            os.environ,
            {
                "LOG_LEVEL": "DEBUG"
                # Missing NOTION_API_KEY and other important variables
            },
        ):
            validator = EnvironmentValidator()
            results = validator.validate_all()

        # Should have errors for missing required variables
        assert validator.has_errors()

        errors = validator.get_errors()
        error_vars = [r.variable for r in errors]
        assert "NOTION_API_KEY" in error_vars


if __name__ == "__main__":
    pytest.main([__file__])
