"""Configuration management for the DOCX to Notion migration tool."""

import json
import logging
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from ..models import Config, HierarchicalConfig


logger = logging.getLogger(__name__)


class ConfigurationError(Exception):
    """Raised when configuration is invalid or missing required fields."""
    pass


class ConfigManager:
    """Manages loading and validation of configuration from environment variables and config files.
    
    Configuration is loaded in the following order (later sources override earlier ones):
    1. Environment variables
    2. Config file (if provided)
    
    Required fields for legacy Config:
    - notion_token (or NOTION_SECRET env var)
    - database_id (or NOTION_DATABASE_ID env var)
    - source_folder (or SOURCE_FOLDER env var)
    
    Required fields for HierarchicalConfig:
    - notion_token (or NOTION_SECRET env var)
    - root_page_id (or ROOT_PAGE_ID env var)
    - source_folder (or SOURCE_FOLDER env var)
    """
    
    def __init__(self, config_path: str | None = None):
        """Initialize ConfigManager.
        
        Args:
            config_path: Optional path to JSON configuration file
        """
        self.config_path: str | None = config_path
        self._config: Config | None = None
        self._hierarchical_config: HierarchicalConfig | None = None
        
        # Load environment variables from .env file if present
        _ = load_dotenv()
    
    def load_config(self) -> Config:
        """Load configuration from environment variables and optional config file.
        
        Returns:
            Config object with all configuration values
            
        Raises:
            ConfigurationError: If required fields are missing or invalid
        """
        logger.info("Loading configuration")
        
        # Start with environment variables
        config_data: dict[str, Any] = {
            "notion_token": os.getenv("NOTION_SECRET", ""),
            "database_id": os.getenv("NOTION_DATABASE_ID", ""),
            "source_folder": os.getenv("SOURCE_FOLDER", ""),
            "batch_size": int(os.getenv("BATCH_SIZE", "10")),
            "retry_limit": int(os.getenv("RETRY_LIMIT", "3")),
            "image_upload_mode": os.getenv("IMAGE_UPLOAD_MODE", "notion"),
            "external_storage_url": os.getenv("EXTERNAL_STORAGE_URL"),
            "log_level": os.getenv("LOG_LEVEL", "INFO"),
        }
        
        logger.debug("Configuration loaded from environment variables")
        
        # Override with config file if provided
        if self.config_path:
            try:
                logger.info(f"Loading configuration from file: {self.config_path}")
                with open(self.config_path, "r") as f:
                    file_config: dict[str, Any] = json.load(f)
                    config_data.update(file_config)
                logger.debug(f"Configuration file loaded successfully")
            except FileNotFoundError:
                logger.error(f"Configuration file not found: {self.config_path}")
                raise ConfigurationError(
                    f"Configuration file not found: {self.config_path}"
                )
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON in configuration file: {e}")
                raise ConfigurationError(
                    f"Invalid JSON in configuration file: {e}"
                )
        
        # Create Config object
        try:
            self._config = Config(**config_data)
        except TypeError as e:
            logger.error(f"Invalid configuration data: {e}")
            raise ConfigurationError(f"Invalid configuration data: {e}")
        
        # Validate the configuration
        _ = self.validate_config(self._config)
        
        logger.info("Configuration loaded and validated successfully")
        return self._config
    
    def load_hierarchical_config(self) -> HierarchicalConfig:
        """Load hierarchical configuration from environment variables and optional config file.
        
        Returns:
            HierarchicalConfig object with all configuration values
            
        Raises:
            ConfigurationError: If required fields are missing or invalid
        """
        logger.info("Loading hierarchical configuration")
        
        # Start with environment variables
        config_data: dict[str, Any] = {
            "notion_token": os.getenv("NOTION_SECRET", ""),
            "root_page_id": os.getenv("ROOT_PAGE_ID", ""),
            "source_folder": os.getenv("SOURCE_FOLDER", ""),
            "preserve_root_title": os.getenv("PRESERVE_ROOT_TITLE", "true").lower() == "true",
            "batch_size": int(os.getenv("BATCH_SIZE", "10")),
            "retry_limit": int(os.getenv("RETRY_LIMIT", "3")),
            "image_upload_mode": os.getenv("IMAGE_UPLOAD_MODE", "notion"),
            "external_storage_url": os.getenv("EXTERNAL_STORAGE_URL"),
            "log_level": os.getenv("LOG_LEVEL", "INFO"),
            "openrouter_api_key": os.getenv("OPENROUTER_API_KEY"),
            "enable_ai_optimization": os.getenv("ENABLE_AI_OPTIMIZATION", "false").lower() == "true",
            "ai_model": os.getenv("AI_MODEL", "google/gemini-2.5-flash-preview-09-2025"),
            "ai_optimization_timeout": int(os.getenv("AI_OPTIMIZATION_TIMEOUT", "30")),
        }
        
        logger.debug("Hierarchical configuration loaded from environment variables")
        
        # Override with config file if provided
        if self.config_path:
            try:
                logger.info(f"Loading hierarchical configuration from file: {self.config_path}")
                with open(self.config_path, "r") as f:
                    file_config: dict[str, Any] = json.load(f)
                    config_data.update(file_config)
                logger.debug(f"Hierarchical configuration file loaded successfully")
            except FileNotFoundError:
                logger.error(f"Configuration file not found: {self.config_path}")
                raise ConfigurationError(
                    f"Configuration file not found: {self.config_path}"
                )
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON in configuration file: {e}")
                raise ConfigurationError(
                    f"Invalid JSON in configuration file: {e}"
                )
        
        # Create HierarchicalConfig object
        try:
            self._hierarchical_config = HierarchicalConfig(**config_data)
        except TypeError as e:
            logger.error(f"Invalid hierarchical configuration data: {e}")
            raise ConfigurationError(f"Invalid hierarchical configuration data: {e}")
        
        # Validate the configuration
        try:
            _ = self._hierarchical_config.validate()
        except ValueError as e:
            logger.error(f"Hierarchical configuration validation failed: {e}")
            raise ConfigurationError(str(e))  # Pass through the detailed error message
        
        # Additional validation for source folder existence
        if self._hierarchical_config.source_folder:
            source_path = Path(self._hierarchical_config.source_folder)
            if not source_path.exists():
                error_msg = f"Source folder does not exist: {self._hierarchical_config.source_folder}"
                logger.error(error_msg)
                raise ConfigurationError(error_msg)
            elif not source_path.is_dir():
                error_msg = f"Source folder path is not a directory: {self._hierarchical_config.source_folder}"
                logger.error(error_msg)
                raise ConfigurationError(error_msg)
        
        logger.info("Hierarchical configuration loaded and validated successfully")
        return self._hierarchical_config
    
    def validate_config(self, config: Config) -> bool:
        """Validate that required configuration fields are present and valid.
        
        Args:
            config: Config object to validate
            
        Returns:
            True if configuration is valid
            
        Raises:
            ConfigurationError: If validation fails with specific error message
        """
        logger.debug("Validating configuration")
        errors = []
        
        # Check required fields
        if not config.notion_token:
            errors.append(
                "Notion API token is required. "
                "Set NOTION_SECRET environment variable or provide in config file."
            )
        
        if not config.database_id:
            errors.append(
                "Notion database ID is required. "
                "Set NOTION_DATABASE_ID environment variable or provide in config file."
            )
        
        if not config.source_folder:
            errors.append(
                "Source folder path is required. "
                "Set SOURCE_FOLDER environment variable or provide in config file."
            )
        
        # Validate source folder exists
        if config.source_folder:
            source_path = Path(config.source_folder)
            if not source_path.exists():
                errors.append(
                    f"Source folder does not exist: {config.source_folder}"
                )
            elif not source_path.is_dir():
                errors.append(
                    f"Source folder path is not a directory: {config.source_folder}"
                )
        
        # Validate batch_size
        if config.batch_size < 1:
            errors.append(
                f"Batch size must be at least 1, got: {config.batch_size}"
            )
        
        # Validate retry_limit
        if config.retry_limit < 0:
            errors.append(
                f"Retry limit must be non-negative, got: {config.retry_limit}"
            )
        
        # Validate image_upload_mode
        valid_modes = ["notion", "external"]
        if config.image_upload_mode not in valid_modes:
            errors.append(
                f"Invalid image_upload_mode: {config.image_upload_mode}. "
                f"Must be one of: {', '.join(valid_modes)}"
            )
        
        # Validate external_storage_url if mode is external
        if (config.image_upload_mode == "external" 
            and not config.external_storage_url):
            errors.append(
                "external_storage_url is required when "
                "image_upload_mode is 'external'"
            )
        
        # Validate log_level
        valid_log_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if config.log_level.upper() not in valid_log_levels:
            errors.append(
                f"Invalid log_level: {config.log_level}. "
                f"Must be one of: {', '.join(valid_log_levels)}"
            )
        
        if errors:
            error_message = "Configuration validation failed:\n" + "\n".join(
                f"  - {error}" for error in errors
            )
            logger.error(error_message)
            raise ConfigurationError(error_message)
        
        logger.debug("Configuration validation passed")
        return True
    
    def get_notion_token(self) -> str:
        """Get Notion API token.
        
        Returns:
            Notion API token
            
        Raises:
            ConfigurationError: If config not loaded
        """
        self._ensure_loaded()
        assert self._config is not None
        return self._config.notion_token
    
    def get_database_id(self) -> str:
        """Get target Notion database ID.
        
        Returns:
            Notion database ID
            
        Raises:
            ConfigurationError: If config not loaded
        """
        self._ensure_loaded()
        assert self._config is not None
        return self._config.database_id
    
    def get_source_folder(self) -> str:
        """Get source folder path.
        
        Returns:
            Source folder path
            
        Raises:
            ConfigurationError: If config not loaded
        """
        self._ensure_loaded()
        assert self._config is not None
        return self._config.source_folder
    
    def get_batch_size(self) -> int:
        """Get batch processing size.
        
        Returns:
            Batch size (default: 10)
            
        Raises:
            ConfigurationError: If config not loaded
        """
        self._ensure_loaded()
        assert self._config is not None
        return self._config.batch_size
    
    def get_retry_limit(self) -> int:
        """Get maximum retry attempts.
        
        Returns:
            Retry limit (default: 3)
            
        Raises:
            ConfigurationError: If config not loaded
        """
        self._ensure_loaded()
        assert self._config is not None
        return self._config.retry_limit
    
    def get_image_upload_mode(self) -> str:
        """Get image upload mode.
        
        Returns:
            Image upload mode ("notion" or "external")
            
        Raises:
            ConfigurationError: If config not loaded
        """
        self._ensure_loaded()
        assert self._config is not None
        return self._config.image_upload_mode
    
    def get_external_storage_url(self) -> str | None:
        """Get external storage URL for images.
        
        Returns:
            External storage URL or None
            
        Raises:
            ConfigurationError: If config not loaded
        """
        self._ensure_loaded()
        assert self._config is not None
        return self._config.external_storage_url
    
    def get_log_level(self) -> str:
        """Get logging level.
        
        Returns:
            Log level (default: "INFO")
            
        Raises:
            ConfigurationError: If config not loaded
        """
        self._ensure_loaded()
        assert self._config is not None
        return self._config.log_level
    
    def get_root_page_id(self) -> str:
        """Get root page ID for hierarchical migration.
        
        Returns:
            Root page ID
            
        Raises:
            ConfigurationError: If hierarchical config not loaded
        """
        self._ensure_hierarchical_loaded()
        assert self._hierarchical_config is not None
        return self._hierarchical_config.root_page_id
    
    def get_preserve_root_title(self) -> bool:
        """Get preserve root title setting.
        
        Returns:
            Whether to preserve root page title (default: True)
            
        Raises:
            ConfigurationError: If hierarchical config not loaded
        """
        self._ensure_hierarchical_loaded()
        assert self._hierarchical_config is not None
        return self._hierarchical_config.preserve_root_title
    
    def get_hierarchical_config(self) -> HierarchicalConfig:
        """Get the loaded hierarchical configuration.
        
        Returns:
            HierarchicalConfig object
            
        Raises:
            ConfigurationError: If hierarchical config not loaded
        """
        self._ensure_hierarchical_loaded()
        assert self._hierarchical_config is not None
        return self._hierarchical_config
    
    def validate_root_page_accessibility(self, notion_client) -> bool:
        """Validate that the root page is accessible via the Notion API.
        
        This method should be called after the Notion client is available to verify
        that the root page exists and the integration has the necessary permissions.
        
        Args:
            notion_client: Authenticated Notion client instance
            
        Returns:
            True if root page is accessible
            
        Raises:
            ConfigurationError: If root page is not accessible with detailed error message
        """
        self._ensure_hierarchical_loaded()
        assert self._hierarchical_config is not None
        
        try:
            from ..services.root_page_manager import RootPageManager
            
            logger.info(f"Validating root page accessibility: {self._hierarchical_config.root_page_id}")
            
            # Create a temporary root page manager to validate accessibility
            root_manager = RootPageManager(notion_client, self._hierarchical_config.root_page_id)
            
            # This will raise ValueError with detailed message if validation fails
            root_manager.validate_root_page()
            
            logger.info("Root page accessibility validation successful")
            return True
            
        except ValueError as e:
            # ValueError from RootPageManager contains user-friendly error messages
            logger.error(f"Root page accessibility validation failed: {e}")
            raise ConfigurationError(f"Root page validation failed: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during root page validation: {e}")
            raise ConfigurationError(f"Failed to validate root page accessibility: {e}")
    
    def _ensure_loaded(self) -> None:
        """Ensure configuration has been loaded.
        
        Raises:
            ConfigurationError: If config not loaded
        """
        if self._config is None:
            raise ConfigurationError(
                "Configuration not loaded. Call load_config() first."
            )
    
    def _ensure_hierarchical_loaded(self) -> None:
        """Ensure hierarchical configuration has been loaded.
        
        Raises:
            ConfigurationError: If hierarchical config not loaded
        """
        if self._hierarchical_config is None:
            raise ConfigurationError(
                "Hierarchical configuration not loaded. Call load_hierarchical_config() first."
            )
