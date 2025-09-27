"""
Environment Variable Validation for DOCX to Notion Indexer

This module provides utilities for validating environment variables
and providing helpful error messages for configuration issues.
"""

import logging
import os
import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class ValidationLevel(Enum):
    """Validation severity levels."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationResult:
    """Result of environment variable validation."""

    variable: str
    level: ValidationLevel
    message: str
    current_value: Optional[str] = None
    suggested_value: Optional[str] = None


class EnvironmentValidator:
    """
    Validates environment variables for the DOCX to Notion Indexer.

    Provides comprehensive validation of all environment variables used by the application,
    including format validation, accessibility checks, and helpful error messages.
    """

    # Required environment variables
    REQUIRED_VARS = {
        "NOTION_API_KEY": {
            "description": "Notion integration API key",
            "pattern": r"^ntn_[a-zA-Z0-9_-]{35,50}$",
            "example": "ntn_abcdefghijklmnopqrstuvwxyz1234567890123",
            "help_url": "https://developers.notion.com/docs/create-a-notion-integration",
        }
    }

    # Optional environment variables with validation
    OPTIONAL_VARS = {
        "OPENROUTER_API_KEY": {
            "description": "OpenRouter API key for LLM access",
            "pattern": r"^sk-or-v1-[a-zA-Z0-9_-]{40,60}$",
            "example": "sk-or-v1-abcdefghijklmnopqrstuvwxyz1234567890123456789",
            "help_url": "https://openrouter.ai/keys",
        },
        "OPENROUTER_BASE_URL": {
            "description": "OpenRouter base URL",
            "pattern": r"^https?://[^\s/$.?#].[^\s]*$",
            "example": "https://openrouter.ai/api/v1",
            "help_url": "https://openrouter.ai/docs",
        },
        "WORD_MCP_SERVER_URL": {
            "description": "Word MCP server endpoint URL",
            "pattern": r"^https?://[^\s/$.?#].[^\s]*$",
            "default": "http://localhost:3000/mcp/",
            "example": "http://localhost:3000/mcp/",
        },
        "NOTION_MCP_SERVER_URL": {
            "description": "Notion MCP server endpoint URL",
            "pattern": r"^https?://[^\s/$.?#].[^\s]*$",
            "default": "https://mcp.notion.com/mcp",
            "example": "https://mcp.notion.com/mcp",
        },
        "DATABASE_PATH": {
            "description": "SQLite database file path",
            "pattern": r'^[^<>:"|?*]+\.db$',
            "default": "indexer.db",
            "example": "/path/to/indexer.db",
        },
        "LOG_LEVEL": {
            "description": "Logging level",
            "pattern": r"^(DEBUG|INFO|WARNING|ERROR)$",
            "default": "INFO",
            "example": "INFO",
        },
        "DEBUG": {
            "description": "Enable debug mode",
            "pattern": r"^(true|false|1|0|yes|no|on|off)$",
            "default": "false",
            "example": "false",
        },
        "DATABASE_BACKUP_ENABLED": {
            "description": "Enable database backups",
            "pattern": r"^(true|false|1|0|yes|no|on|off)$",
            "default": "true",
            "example": "true",
        },
        "PROCESSING_BATCH_SIZE": {
            "description": "Number of files to process in batch",
            "pattern": r"^[1-9]\d*$",
            "default": "1",
            "example": "1",
        },
        "PROCESSING_MAX_RETRIES": {
            "description": "Maximum retry attempts for failed processing",
            "pattern": r"^[0-9]\d*$",
            "default": "3",
            "example": "3",
        },
    }

    def __init__(self):
        """Initialize the environment validator."""
        self.validation_results: List[ValidationResult] = []

    def validate_all(self) -> List[ValidationResult]:
        """
        Validate all environment variables.

        Returns:
            List of validation results
        """
        self.validation_results = []

        # Validate required variables
        for var_name, var_config in self.REQUIRED_VARS.items():
            result = self._validate_variable(var_name, var_config, required=True)
            self.validation_results.append(result)

        # Validate optional variables
        for var_name, var_config in self.OPTIONAL_VARS.items():
            result = self._validate_variable(var_name, var_config, required=False)
            if result is not None:  # Only add if there's an issue
                self.validation_results.append(result)

        return self.validation_results

    def _validate_variable(
        self, var_name: str, var_config: Dict[str, Any], required: bool = True
    ) -> Optional[ValidationResult]:
        """
        Validate a single environment variable.

        Args:
            var_name: Name of the environment variable
            var_config: Configuration dictionary for the variable
            required: Whether the variable is required

        Returns:
            ValidationResult if there's an issue, None if valid
        """
        current_value = os.getenv(var_name)

        # Check if required variable is missing
        if required and not current_value:
            return ValidationResult(
                variable=var_name,
                level=ValidationLevel.ERROR,
                message=f"Required environment variable {var_name} is not set. "
                f"{var_config['description']}. "
                f"Example: {var_config.get('example', 'N/A')}",
                current_value=None,
                suggested_value=var_config.get("example"),
            )

        # If variable is not set and not required, no validation needed
        if not current_value:
            return None

        # Additional specific validations first (they may provide more specific error messages)
        if var_name == "NOTION_API_KEY":
            specific_result = self._validate_notion_api_key(current_value)
            if specific_result:
                return specific_result
        elif var_name == "OPENROUTER_API_KEY":
            specific_result = self._validate_openrouter_api_key(current_value)
            if specific_result:
                return specific_result
        elif var_name in ["WORD_MCP_SERVER_URL", "NOTION_MCP_SERVER_URL", "OPENROUTER_BASE_URL"]:
            specific_result = self._validate_url(var_name, current_value)
            if specific_result:
                return specific_result
        elif var_name == "DATABASE_PATH":
            specific_result = self._validate_database_path(current_value)
            if specific_result:
                return specific_result

        # Validate format if pattern is provided (fallback)
        if "pattern" in var_config:
            pattern = var_config["pattern"]
            if not re.match(pattern, current_value, re.IGNORECASE):
                return ValidationResult(
                    variable=var_name,
                    level=ValidationLevel.ERROR,
                    message=f"Environment variable {var_name} has invalid format. "
                    f"Expected pattern: {pattern}. "
                    f"Example: {var_config.get('example', 'N/A')}",
                    current_value=current_value,
                    suggested_value=var_config.get("example"),
                )

        return None

    def _validate_notion_api_key(self, api_key: str) -> Optional[ValidationResult]:
        """
        Validate Notion API key format and accessibility.

        Args:
            api_key: The API key to validate

        Returns:
            ValidationResult if there's an issue, None if valid
        """
        # Check format
        if not api_key.startswith("ntn_"):
            return ValidationResult(
                variable="NOTION_API_KEY",
                level=ValidationLevel.ERROR,
                message="Notion API key must start with 'ntn_'. "
                "Please check your Notion integration settings.",
                current_value=f"{api_key[:10]}..." if len(api_key) > 10 else api_key,
                suggested_value="ntn_abcdefghijklmnopqrstuvwxyz1234567890123",
            )

        # Check length (Notion API keys can vary in length)
        if len(api_key) < 42 or len(api_key) > 57:  # Allow reasonable range
            return ValidationResult(
                variable="NOTION_API_KEY",
                level=ValidationLevel.WARNING,
                message=f"Notion API key has unexpected length ({len(api_key)} characters). "
                "Expected approximately 50 characters (ntn_ + ~43 characters).",
                current_value=f"{api_key[:10]}..." if len(api_key) > 10 else api_key,
            )

        return None

    def _validate_openrouter_api_key(self, api_key: str) -> Optional[ValidationResult]:
        """
        Validate OpenRouter API key format.

        Args:
            api_key: The API key to validate

        Returns:
            ValidationResult if there's an issue, None if valid
        """
        # Check format
        if not api_key.startswith("sk-or-v1-"):
            return ValidationResult(
                variable="OPENROUTER_API_KEY",
                level=ValidationLevel.ERROR,
                message="OpenRouter API key must start with 'sk-or-v1-'. "
                "Please check your OpenRouter API key.",
                current_value=f"{api_key[:15]}..." if len(api_key) > 15 else api_key,
                suggested_value="sk-or-v1-abcdefghijklmnopqrstuvwxyz1234567890123456789",
            )

        # Check length (OpenRouter API keys have specific length)
        if len(api_key) < 50 or len(api_key) > 70:  # Allow reasonable range
            return ValidationResult(
                variable="OPENROUTER_API_KEY",
                level=ValidationLevel.WARNING,
                message=f"OpenRouter API key has unexpected length ({len(api_key)} characters). "
                "Expected approximately 60 characters (sk-or-v1- + ~50 characters).",
                current_value=f"{api_key[:15]}..." if len(api_key) > 15 else api_key,
            )

        return None

    def _validate_url(self, var_name: str, url: str) -> Optional[ValidationResult]:
        """
        Validate URL format and accessibility.

        Args:
            var_name: Name of the environment variable
            url: URL to validate

        Returns:
            ValidationResult if there's an issue, None if valid
        """
        # Basic URL format validation
        if not url.startswith(("http://", "https://")):
            return ValidationResult(
                variable=var_name,
                level=ValidationLevel.ERROR,
                message=f"{var_name} must be a valid HTTP/HTTPS URL starting with http:// or https://",
                current_value=url,
                suggested_value="https://example.com/mcp",
            )

        # Check for localhost URLs in production-like environments
        if "localhost" in url or "127.0.0.1" in url:
            return ValidationResult(
                variable=var_name,
                level=ValidationLevel.WARNING,
                message=f"{var_name} points to localhost. Ensure the MCP server is running locally.",
                current_value=url,
            )

        return None

    def _validate_database_path(self, db_path: str) -> Optional[ValidationResult]:
        """
        Validate database path accessibility.

        Args:
            db_path: Database file path to validate

        Returns:
            ValidationResult if there's an issue, None if valid
        """
        from pathlib import Path

        path = Path(db_path)

        # Check if directory exists or can be created
        try:
            # For system directories that might require special permissions, just warn
            if path.is_absolute() and str(path.parent).startswith(('/var/', '/usr/', '/opt/', '/etc/')):
                if not path.parent.exists():
                    return ValidationResult(
                        variable="DATABASE_PATH",
                        level=ValidationLevel.WARNING,
                        message=f"Database path uses system directory {path.parent}. "
                        "Ensure you have appropriate permissions.",
                        current_value=db_path,
                    )
            else:
                # Try to create the directory for non-system paths
                path.parent.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            return ValidationResult(
                variable="DATABASE_PATH",
                level=ValidationLevel.ERROR,
                message=f"Cannot create database directory {path.parent}: {str(e)}",
                current_value=db_path,
                suggested_value="./indexer.db",
            )

        # Check write permissions
        if path.exists() and not os.access(path, os.W_OK):
            return ValidationResult(
                variable="DATABASE_PATH",
                level=ValidationLevel.ERROR,
                message=f"No write permission for database file {db_path}",
                current_value=db_path,
            )

        # Check directory write permissions
        if path.parent.exists() and not os.access(path.parent, os.W_OK):
            return ValidationResult(
                variable="DATABASE_PATH",
                level=ValidationLevel.ERROR,
                message=f"No write permission for database directory {path.parent}",
                current_value=db_path,
            )

        return None

    def has_errors(self) -> bool:
        """
        Check if there are any validation errors.

        Returns:
            True if there are error-level validation issues
        """
        return any(
            result and result.level == ValidationLevel.ERROR
            for result in self.validation_results
        )

    def has_warnings(self) -> bool:
        """
        Check if there are any validation warnings.

        Returns:
            True if there are warning-level validation issues
        """
        return any(
            result and result.level == ValidationLevel.WARNING
            for result in self.validation_results
        )

    def get_errors(self) -> List[ValidationResult]:
        """
        Get all error-level validation results.

        Returns:
            List of error validation results
        """
        return [
            result
            for result in self.validation_results
            if result and result.level == ValidationLevel.ERROR
        ]

    def get_warnings(self) -> List[ValidationResult]:
        """
        Get all warning-level validation results.

        Returns:
            List of warning validation results
        """
        return [
            result
            for result in self.validation_results
            if result and result.level == ValidationLevel.WARNING
        ]

    def print_validation_report(self) -> None:
        """Print a formatted validation report to the console."""
        if not self.validation_results or (not self.has_errors() and not self.has_warnings()):
            print("\n============================================================")
            print("ENVIRONMENT VARIABLE VALIDATION REPORT")
            print("============================================================")
            print("✅ All environment variables are valid!")
            print("============================================================")
            return

        print("\n" + "=" * 60)
        print("ENVIRONMENT VARIABLE VALIDATION REPORT")
        print("=" * 60)

        errors = self.get_errors()
        warnings = self.get_warnings()

        if errors:
            print(f"\n❌ ERRORS ({len(errors)}):")
            print("-" * 40)
            for result in errors:
                print(f"Variable: {result.variable}")
                print(f"Issue: {result.message}")
                if result.current_value:
                    print(f"Current: {result.current_value}")
                if result.suggested_value:
                    print(f"Suggested: {result.suggested_value}")
                print()

        if warnings:
            print(f"\n⚠️  WARNINGS ({len(warnings)}):")
            print("-" * 40)
            for result in warnings:
                print(f"Variable: {result.variable}")
                print(f"Issue: {result.message}")
                if result.current_value:
                    print(f"Current: {result.current_value}")
                print()

        print("=" * 60)

    def generate_env_template(self) -> str:
        """
        Generate a template .env file with all variables and documentation.

        Returns:
            Template .env file content
        """
        lines = [
            "# DOCX to Notion Indexer - Environment Variables",
            "# Copy this file to .env and fill in your values",
            "",
            "# ============================================",
            "# REQUIRED VARIABLES",
            "# ============================================",
            "",
        ]

        for var_name, var_config in self.REQUIRED_VARS.items():
            lines.extend(
                [
                    f"# {var_config['description']}",
                    f"# Example: {var_config.get('example', 'N/A')}",
                    f"{var_name}=",
                    "",
                ]
            )

        lines.extend(
            [
                "# ============================================",
                "# OPTIONAL VARIABLES",
                "# ============================================",
                "",
            ]
        )

        for var_name, var_config in self.OPTIONAL_VARS.items():
            lines.extend(
                [
                    f"# {var_config['description']}",
                    f"# Default: {var_config.get('default', 'N/A')}",
                    f"# Example: {var_config.get('example', 'N/A')}",
                    f"# {var_name}={var_config.get('default', '')}",
                    "",
                ]
            )

        return "\n".join(lines)

    def create_env_template_file(self, file_path: str = ".env.template") -> None:
        """
        Create a template .env file.

        Args:
            file_path: Path where to create the template file
        """
        template_content = self.generate_env_template()

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(template_content)

        logger.info(f"Environment template created at {file_path}")
        print(f"✅ Environment template created at {file_path}")
        print("Copy this file to .env and fill in your values.")


def validate_environment() -> Tuple[bool, List[ValidationResult]]:
    """
    Convenience function to validate environment variables.

    Returns:
        Tuple of (is_valid, validation_results)
    """
    validator = EnvironmentValidator()
    results = validator.validate_all()
    is_valid = not validator.has_errors()

    return is_valid, results


def print_environment_help() -> None:
    """Print help information about environment variables."""
    validator = EnvironmentValidator()

    print("\n" + "=" * 60)
    print("ENVIRONMENT VARIABLES HELP")
    print("=" * 60)

    print("\nREQUIRED VARIABLES:")
    print("-" * 20)
    for var_name, var_config in validator.REQUIRED_VARS.items():
        print(f"{var_name}:")
        print(f"  Description: {var_config['description']}")
        print(f"  Example: {var_config.get('example', 'N/A')}")
        if "help_url" in var_config:
            print(f"  Help: {var_config['help_url']}")
        print()

    print("OPTIONAL VARIABLES:")
    print("-" * 20)
    for var_name, var_config in validator.OPTIONAL_VARS.items():
        print(f"{var_name}:")
        print(f"  Description: {var_config['description']}")
        print(f"  Default: {var_config.get('default', 'N/A')}")
        print(f"  Example: {var_config.get('example', 'N/A')}")
        print()

    print("=" * 60)


if __name__ == "__main__":
    # Command-line usage
    import sys

    if len(sys.argv) > 1:
        if sys.argv[1] == "validate":
            validator = EnvironmentValidator()
            validator.validate_all()
            validator.print_validation_report()
            sys.exit(0 if not validator.has_errors() else 1)
        elif sys.argv[1] == "template":
            validator = EnvironmentValidator()
            validator.create_env_template_file()
        elif sys.argv[1] == "help":
            print_environment_help()
        else:
            print("Usage: python env_validator.py [validate|template|help]")
            sys.exit(1)
    else:
        print("Usage: python env_validator.py [validate|template|help]")
        sys.exit(1)