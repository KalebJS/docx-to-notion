"""Configuration data models for the DOCX to Notion migration tool."""

import re
from dataclasses import dataclass


@dataclass
class Config:
    """Configuration for DOCX to Notion migration.
    
    Attributes:
        notion_token: Notion API integration token (required)
        database_id: Target Notion database ID (required)
        source_folder: Path to folder containing DOCX files (required)
        batch_size: Number of files to process in a batch (default: 10)
        retry_limit: Maximum number of retry attempts for failed operations (default: 3)
        image_upload_mode: Mode for image handling - "notion" or "external" (default: "notion")
        external_storage_url: URL for external image storage (optional, required if image_upload_mode is "external")
        log_level: Logging level (default: "INFO")
    """
    
    notion_token: str
    database_id: str
    source_folder: str
    batch_size: int = 10
    retry_limit: int = 3
    image_upload_mode: str = "notion"
    external_storage_url: str | None = None
    log_level: str = "INFO"


@dataclass
class HierarchicalConfig:
    """Configuration for hierarchical DOCX to Notion migration.
    
    This configuration model supports the new hierarchical migration approach where
    each folder becomes a Notion page with an embedded database containing its contents.
    
    Attributes:
        notion_token: Notion API integration token (required)
        root_page_id: Existing Notion page ID to use as root of hierarchy (required)
        source_folder: Path to folder containing DOCX files (required)
        preserve_root_title: Whether to preserve the existing root page title (default: True)
        batch_size: Number of files to process in a batch (default: 10)
        retry_limit: Maximum number of retry attempts for failed operations (default: 3)
        image_upload_mode: Mode for image handling - "notion" or "external" (default: "notion")
        external_storage_url: URL for external image storage (optional, required if image_upload_mode is "external")
        log_level: Logging level (default: "INFO")
        openrouter_api_key: OpenRouter API key for AI optimization (optional)
        enable_ai_optimization: Whether to enable AI-powered markdown optimization (default: False)
        ai_model: AI model identifier for optimization (default: "google/gemini-2.5-flash-preview-09-2025")
        ai_optimization_timeout: Timeout in seconds for AI optimization requests (default: 30)
    """
    
    notion_token: str
    root_page_id: str
    source_folder: str
    preserve_root_title: bool = True
    batch_size: int = 10
    retry_limit: int = 3
    image_upload_mode: str = "notion"
    external_storage_url: str | None = None
    log_level: str = "INFO"
    openrouter_api_key: str | None = None
    enable_ai_optimization: bool = False
    ai_model: str = "google/gemini-2.5-flash-preview-09-2025"
    ai_optimization_timeout: int = 30
    
    def validate(self) -> bool:
        """Validate that required configuration fields are present and valid.
        
        Returns:
            True if configuration is valid
            
        Raises:
            ValueError: If validation fails with specific error message
        """
        errors = []
        
        # Check required fields
        if not self.notion_token:
            errors.append(
                "Notion API token is required. "
                "Set NOTION_SECRET environment variable or provide 'notion_token' in config file."
            )
        
        if not self.root_page_id:
            errors.append(
                "Root page ID is required for hierarchical migration. "
                "Set ROOT_PAGE_ID environment variable, provide --root-page-id argument, "
                "or include 'root_page_id' in config file."
            )
        elif not self._is_valid_notion_page_id(self.root_page_id):
            errors.append(
                f"Invalid root page ID format: '{self.root_page_id}'. "
                "Root page ID must be a 32-character hexadecimal string. "
                "Valid formats: 'a1b2c3d4e5f6789012345678901234ab' or 'a1b2c3d4-e5f6-7890-1234-5678901234ab'. "
                "You can find the page ID in the Notion page URL."
            )
        
        if not self.source_folder:
            errors.append(
                "Source folder path is required. "
                "Set SOURCE_FOLDER environment variable, provide --source argument, "
                "or include 'source_folder' in config file."
            )
        
        # Validate batch_size
        if self.batch_size < 1:
            errors.append(f"Batch size must be at least 1, got: {self.batch_size}")
        
        # Validate retry_limit
        if self.retry_limit < 0:
            errors.append(f"Retry limit must be non-negative, got: {self.retry_limit}")
        
        # Validate image_upload_mode
        valid_modes = ["notion", "external"]
        if self.image_upload_mode not in valid_modes:
            errors.append(
                f"Invalid image_upload_mode: {self.image_upload_mode}. "
                + f"Must be one of: {', '.join(valid_modes)}"
            )
        
        # Validate external_storage_url if mode is external
        if self.image_upload_mode == "external" and not self.external_storage_url:
            errors.append(
                "external_storage_url is required when image_upload_mode is 'external'"
            )
        
        # Validate log_level
        valid_log_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if self.log_level.upper() not in valid_log_levels:
            errors.append(
                f"Invalid log_level: {self.log_level}. "
                + f"Must be one of: {', '.join(valid_log_levels)}"
            )
        
        # Validate AI optimization settings
        if self.enable_ai_optimization and not self.openrouter_api_key:
            errors.append(
                "OpenRouter API key is required when AI optimization is enabled. "
                "Set OPENROUTER_API_KEY environment variable, provide --openrouter-api-key argument, "
                "or include 'openrouter_api_key' in config file."
            )
        
        if self.ai_optimization_timeout <= 0:
            errors.append(
                f"AI optimization timeout must be positive, got: {self.ai_optimization_timeout}"
            )
        
        if not self.ai_model or not self.ai_model.strip():
            errors.append("AI model identifier must be a non-empty string")
        
        if errors:
            error_message = "Configuration validation failed:\n" + "\n".join(
                f"  - {error}" for error in errors
            )
            raise ValueError(error_message)
        
        return True
    
    @staticmethod
    def _is_valid_notion_page_id(page_id: str) -> bool:
        """Validate Notion page ID format.
        
        Notion page IDs are 32-character hexadecimal strings, sometimes with hyphens.
        Valid formats:
        - 32 hex characters: "a1b2c3d4e5f6789012345678901234ab"
        - With hyphens: "a1b2c3d4-e5f6-7890-1234-5678901234ab"
        
        Args:
            page_id: Page ID to validate
            
        Returns:
            True if page ID format is valid
        """
        if not page_id:
            return False
        
        # Remove hyphens for validation
        clean_id = page_id.replace("-", "")
        
        # Check if it's exactly 32 hexadecimal characters
        if len(clean_id) != 32:
            return False
        
        # Check if all characters are hexadecimal
        return re.match(r"^[0-9a-fA-F]{32}$", clean_id) is not None
