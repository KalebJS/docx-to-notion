"""
Configuration Manager for DOCX to Notion Indexer

This module provides comprehensive configuration management including:
- Environment variable loading with validation
- Configuration file support (JSON/YAML)
- MCP server endpoint configuration
- Credential management
"""

import json
import logging
import os
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional, Union

import yaml

logger = logging.getLogger(__name__)


class ConfigurationError(Exception):
    """Raised when configuration is invalid or missing."""

    pass


class LogLevel(Enum):
    """Supported logging levels."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class MCPTransport(Enum):
    """Supported MCP transport types."""

    STREAMABLE_HTTP = "streamable_http"
    SSE = "sse"
    STDIO = "stdio"


@dataclass
class MCPServerConfig:
    """Configuration for a single MCP server."""

    name: str
    transport: MCPTransport
    url: Optional[str] = None
    command: Optional[str] = None
    args: Optional[list[str]] = None
    headers: Dict[str, str] = field(default_factory=dict)
    env: Dict[str, str] = field(default_factory=dict)
    enabled: bool = True
    timeout: int = 30
    retry_attempts: int = 3
    retry_delay: float = 1.0


@dataclass
class DatabaseConfig:
    """Database configuration settings."""

    path: str = "indexer.db"
    backup_enabled: bool = True
    backup_interval: int = 3600  # seconds
    max_connections: int = 10
    connection_timeout: int = 30


@dataclass
class ProcessingConfig:
    """Processing behavior configuration."""

    batch_size: int = 1
    max_retries: int = 3
    retry_delay: float = 2.0
    timeout: int = 300  # seconds
    skip_existing: bool = True
    preserve_hierarchy: bool = True


@dataclass
class ApplicationConfig:
    """Complete application configuration."""

    # Core settings
    log_level: LogLevel = LogLevel.INFO
    debug: bool = False

    # MCP servers
    mcp_servers: Dict[str, MCPServerConfig] = field(default_factory=dict)

    # Database
    database: DatabaseConfig = field(default_factory=DatabaseConfig)

    # Processing
    processing: ProcessingConfig = field(default_factory=ProcessingConfig)

    # Credentials (loaded from environment)
    notion_api_key: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    openrouter_base_url: Optional[str] = None

    # Runtime settings
    input_path: Optional[str] = None
    notion_page_id: Optional[str] = None
    dry_run: bool = False


class ConfigurationManager:
    """
    Manages application configuration from multiple sources.

    Configuration is loaded in the following order (later sources override earlier):
    1. Default values
    2. Configuration file
    3. Environment variables
    4. CLI arguments (handled separately)
    """

    def __init__(self, config_file: Optional[Union[str, Path]] = None):
        """
        Initialize configuration manager.

        Args:
            config_file: Optional path to configuration file
        """
        self.config_file = Path(config_file) if config_file else None
        self.config: Optional[ApplicationConfig] = None

    def load_configuration(self) -> ApplicationConfig:
        """
        Load configuration from all sources.

        Returns:
            Complete application configuration

        Raises:
            ConfigurationError: If configuration is invalid
        """
        # Start with default configuration
        config = ApplicationConfig()

        # Load from configuration file if provided
        if self.config_file and self.config_file.exists():
            file_config = self._load_config_file()
            config = self._merge_config(config, file_config)

        # Load from environment variables
        env_config = self._load_environment_config()
        config = self._merge_config(config, env_config)

        # Set up default MCP servers if none configured
        if not config.mcp_servers:
            config.mcp_servers = self._create_default_mcp_servers()

        # Validate configuration
        self._validate_configuration(config)

        self.config = config
        logger.info("Configuration loaded successfully")
        return config

    def _load_config_file(self) -> Dict[str, Any]:
        """
        Load configuration from file (JSON or YAML).

        Returns:
            Configuration dictionary from file

        Raises:
            ConfigurationError: If file cannot be loaded or parsed
        """
        if not self.config_file or not self.config_file.exists():
            return {}

        try:
            with open(self.config_file, "r", encoding="utf-8") as f:
                if self.config_file.suffix.lower() in [".yml", ".yaml"]:
                    return yaml.safe_load(f) or {}
                elif self.config_file.suffix.lower() == ".json":
                    return json.load(f) or {}
                else:
                    raise ConfigurationError(
                        f"Unsupported configuration file format: {self.config_file.suffix}"
                    )
        except Exception as e:
            raise ConfigurationError(
                f"Failed to load configuration file {self.config_file}: {str(e)}"
            ) from e

    def _load_environment_config(self) -> Dict[str, Any]:
        """
        Load configuration from environment variables.

        Returns:
            Configuration dictionary from environment
        """
        env_config = {}

        # Core settings
        if log_level := os.getenv("LOG_LEVEL"):
            try:
                env_config["log_level"] = LogLevel(log_level.upper())
            except ValueError:
                logger.warning(f"Invalid LOG_LEVEL: {log_level}")

        if debug := os.getenv("DEBUG"):
            env_config["debug"] = debug.lower() in ("true", "1", "yes", "on")

        # Credentials
        if notion_api_key := os.getenv("NOTION_API_KEY"):
            env_config["notion_api_key"] = notion_api_key
        if openrouter_api_key := os.getenv("OPENROUTER_API_KEY"):
            env_config["openrouter_api_key"] = openrouter_api_key
        if openrouter_base_url := os.getenv("OPENROUTER_BASE_URL"):
            env_config["openrouter_base_url"] = openrouter_base_url

        # Database settings
        database_config = {}
        if db_path := os.getenv("DATABASE_PATH"):
            database_config["path"] = db_path
        if db_backup := os.getenv("DATABASE_BACKUP_ENABLED"):
            database_config["backup_enabled"] = db_backup.lower() in (
                "true",
                "1",
                "yes",
                "on",
            )
        if database_config:
            env_config["database"] = database_config

        # Processing settings
        processing_config = {}
        if batch_size := os.getenv("PROCESSING_BATCH_SIZE"):
            try:
                processing_config["batch_size"] = int(batch_size)
            except ValueError:
                logger.warning(f"Invalid PROCESSING_BATCH_SIZE: {batch_size}")
        if max_retries := os.getenv("PROCESSING_MAX_RETRIES"):
            try:
                processing_config["max_retries"] = int(max_retries)
            except ValueError:
                logger.warning(f"Invalid PROCESSING_MAX_RETRIES: {max_retries}")
        if processing_config:
            env_config["processing"] = processing_config

        # MCP server URLs (for backward compatibility)
        mcp_servers = {}
        if word_url := os.getenv("WORD_MCP_SERVER_URL"):
            mcp_servers["word"] = {
                "transport": MCPTransport.STREAMABLE_HTTP,
                "url": word_url,
            }
        if notion_url := os.getenv("NOTION_MCP_SERVER_URL"):
            mcp_servers["notion"] = {
                "transport": MCPTransport.STREAMABLE_HTTP,
                "url": notion_url,
            }
        if mcp_servers:
            env_config["mcp_servers"] = mcp_servers

        return env_config

    def _create_default_mcp_servers(self) -> Dict[str, MCPServerConfig]:
        """
        Create default MCP server configurations.

        Returns:
            Dictionary of default MCP server configurations
        """
        servers = {}

        # Word MCP Server
        word_url = os.getenv("WORD_MCP_SERVER_URL", "http://localhost:3000/mcp/")
        servers["word"] = MCPServerConfig(
            name="word",
            transport=MCPTransport.STREAMABLE_HTTP,
            url=word_url,
            headers={"Content-Type": "application/json"},
        )

        # Notion MCP Server
        notion_url = os.getenv("NOTION_MCP_SERVER_URL", "https://mcp.notion.com/mcp")
        notion_headers = {"Content-Type": "application/json"}

        if notion_api_key := os.getenv("NOTION_API_KEY"):
            notion_headers["Authorization"] = f"Bearer {notion_api_key}"

        servers["notion"] = MCPServerConfig(
            name="notion",
            transport=MCPTransport.STREAMABLE_HTTP,
            url=notion_url,
            headers=notion_headers,
        )

        return servers

    def _merge_config(
        self, base_config: ApplicationConfig, override_config: Dict[str, Any]
    ) -> ApplicationConfig:
        """
        Merge configuration dictionaries into ApplicationConfig.

        Args:
            base_config: Base configuration object
            override_config: Configuration dictionary to merge

        Returns:
            Merged configuration object
        """
        # Convert base config to dict for easier manipulation
        config_dict = asdict(base_config)

        # Recursively merge configurations
        merged_dict = self._deep_merge_dict(config_dict, override_config)

        # Convert MCP servers from dict to MCPServerConfig objects
        if "mcp_servers" in merged_dict:
            mcp_servers = {}
            for name, server_config in merged_dict["mcp_servers"].items():
                if isinstance(server_config, dict):
                    # Convert transport string to enum
                    if "transport" in server_config:
                        if isinstance(server_config["transport"], str):
                            server_config["transport"] = MCPTransport(
                                server_config["transport"]
                            )

                    # Ensure name is set in the config
                    if "name" not in server_config:
                        server_config["name"] = name
                    
                    mcp_servers[name] = MCPServerConfig(**server_config)
                else:
                    mcp_servers[name] = server_config
            merged_dict["mcp_servers"] = mcp_servers

        # Convert database dict to DatabaseConfig object
        if "database" in merged_dict and isinstance(merged_dict["database"], dict):
            merged_dict["database"] = DatabaseConfig(**merged_dict["database"])

        # Convert processing dict to ProcessingConfig object
        if "processing" in merged_dict and isinstance(merged_dict["processing"], dict):
            merged_dict["processing"] = ProcessingConfig(**merged_dict["processing"])

        # Convert log_level string to enum if needed
        if "log_level" in merged_dict and isinstance(merged_dict["log_level"], str):
            merged_dict["log_level"] = LogLevel(merged_dict["log_level"].upper())

        # Create new ApplicationConfig with merged data
        return ApplicationConfig(**merged_dict)

    def _deep_merge_dict(
        self, base: Dict[str, Any], override: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Deep merge two dictionaries.

        Args:
            base: Base dictionary
            override: Override dictionary

        Returns:
            Merged dictionary
        """
        result = base.copy()

        for key, value in override.items():
            if (
                key in result
                and isinstance(result[key], dict)
                and isinstance(value, dict)
            ):
                result[key] = self._deep_merge_dict(result[key], value)
            else:
                result[key] = value

        return result

    def _validate_configuration(self, config: ApplicationConfig) -> None:
        """
        Validate configuration for required fields and consistency.

        Args:
            config: Configuration to validate

        Raises:
            ConfigurationError: If configuration is invalid
        """
        errors = []

        # Validate Notion API key for Notion MCP server
        if "notion" in config.mcp_servers:
            notion_server = config.mcp_servers["notion"]
            if notion_server.enabled and not config.notion_api_key:
                # Check if Authorization header is set
                auth_header = notion_server.headers.get("Authorization", "")
                if not auth_header.startswith("Bearer "):
                    errors.append(
                        "NOTION_API_KEY is required when Notion MCP server is enabled"
                    )

        # Validate OpenRouter credentials (only warn if one is set but not the other)
        if config.openrouter_api_key and not config.openrouter_base_url:
            errors.append("OPENROUTER_BASE_URL is required when OPENROUTER_API_KEY is set")
        elif config.openrouter_base_url and not config.openrouter_api_key:
            errors.append("OPENROUTER_API_KEY is required when OPENROUTER_BASE_URL is set")

        # Validate MCP server configurations
        for name, server in config.mcp_servers.items():
            if server.enabled:
                if server.transport == MCPTransport.STREAMABLE_HTTP and not server.url:
                    errors.append(
                        f"URL is required for {name} MCP server with streamable_http transport"
                    )
                elif server.transport == MCPTransport.STDIO and not server.command:
                    errors.append(
                        f"Command is required for {name} MCP server with stdio transport"
                    )

        # Validate database path
        if config.database.path:
            db_path = Path(config.database.path)
            db_dir = db_path.parent
            if not db_dir.exists():
                try:
                    db_dir.mkdir(parents=True, exist_ok=True)
                except Exception as e:
                    errors.append(
                        f"Cannot create database directory {db_dir}: {str(e)}"
                    )

        if errors:
            raise ConfigurationError(
                "Configuration validation failed:\n"
                + "\n".join(f"- {error}" for error in errors)
            )

    def save_configuration(
        self, config: ApplicationConfig, file_path: Optional[Union[str, Path]] = None
    ) -> None:
        """
        Save configuration to file.

        Args:
            config: Configuration to save
            file_path: Optional file path (uses self.config_file if not provided)

        Raises:
            ConfigurationError: If configuration cannot be saved
        """
        target_file = Path(file_path) if file_path else self.config_file

        if not target_file:
            raise ConfigurationError("No configuration file path specified")

        try:
            # Convert config to serializable dictionary
            config_dict = self._config_to_dict(config)

            # Ensure directory exists
            target_file.parent.mkdir(parents=True, exist_ok=True)

            # Save based on file extension
            with open(target_file, "w", encoding="utf-8") as f:
                if target_file.suffix.lower() in [".yml", ".yaml"]:
                    yaml.dump(config_dict, f, default_flow_style=False, indent=2)
                elif target_file.suffix.lower() == ".json":
                    json.dump(config_dict, f, indent=2)
                else:
                    raise ConfigurationError(
                        f"Unsupported file format: {target_file.suffix}"
                    )

            logger.info(f"Configuration saved to {target_file}")

        except Exception as e:
            raise ConfigurationError(f"Failed to save configuration: {str(e)}") from e

    def _config_to_dict(self, config: ApplicationConfig) -> Dict[str, Any]:
        """
        Convert ApplicationConfig to serializable dictionary.

        Args:
            config: Configuration object to convert

        Returns:
            Serializable dictionary representation
        """
        config_dict = asdict(config)

        # Convert enums to strings
        if "log_level" in config_dict:
            config_dict["log_level"] = config_dict["log_level"].value

        # Convert MCP server configs
        if "mcp_servers" in config_dict:
            for server_name, server_config in config_dict["mcp_servers"].items():
                if "transport" in server_config:
                    server_config["transport"] = server_config["transport"].value

        # Remove sensitive data
        if "notion_api_key" in config_dict:
            config_dict["notion_api_key"] = "[REDACTED]"
        if "openrouter_api_key" in config_dict:
            config_dict["openrouter_api_key"] = "[REDACTED]"

        # Remove None values and empty dicts
        config_dict = self._remove_empty_values(config_dict)

        return config_dict

    def _remove_empty_values(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Remove None values and empty dictionaries from configuration.

        Args:
            data: Dictionary to clean

        Returns:
            Cleaned dictionary
        """
        cleaned = {}

        for key, value in data.items():
            if value is None:
                continue
            elif isinstance(value, dict):
                cleaned_value = self._remove_empty_values(value)
                if cleaned_value:
                    cleaned[key] = cleaned_value
            else:
                cleaned[key] = value

        return cleaned

    def get_mcp_server_config_dict(self) -> Dict[str, Dict[str, Any]]:
        """
        Get MCP server configuration in the format expected by MultiServerMCPClient.

        Returns:
            Dictionary of server configurations for MCP client

        Raises:
            ConfigurationError: If configuration is not loaded
        """
        if not self.config:
            raise ConfigurationError(
                "Configuration not loaded. Call load_configuration() first."
            )

        server_configs = {}

        for name, server in self.config.mcp_servers.items():
            if not server.enabled:
                continue

            config = {"transport": server.transport.value}

            if server.url:
                config["url"] = server.url
            if server.command:
                config["command"] = server.command
            if server.args:
                config["args"] = server.args
            if server.headers:
                config["headers"] = server.headers.copy()
            if server.env:
                config["env"] = server.env.copy()

            server_configs[name] = config

        return server_configs

    def create_template_config(self, file_path: Union[str, Path]) -> None:
        """
        Create a template configuration file with all available options.

        Args:
            file_path: Path where to create the template file

        Raises:
            ConfigurationError: If template cannot be created
        """
        template_config = ApplicationConfig(
            log_level=LogLevel.INFO,
            debug=False,
            mcp_servers={
                "word": MCPServerConfig(
                    name="word",
                    transport=MCPTransport.STREAMABLE_HTTP,
                    url="http://localhost:3000/mcp/",
                    headers={"Content-Type": "application/json"},
                    enabled=True,
                    timeout=30,
                    retry_attempts=3,
                    retry_delay=1.0,
                ),
                "notion": MCPServerConfig(
                    name="notion",
                    transport=MCPTransport.STREAMABLE_HTTP,
                    url="https://mcp.notion.com/mcp",
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": "Bearer ${NOTION_API_KEY}",
                    },
                    enabled=True,
                    timeout=30,
                    retry_attempts=3,
                    retry_delay=1.0,
                ),
            },
            database=DatabaseConfig(
                path="indexer.db",
                backup_enabled=True,
                backup_interval=3600,
                max_connections=10,
                connection_timeout=30,
            ),
            processing=ProcessingConfig(
                batch_size=1,
                max_retries=3,
                retry_delay=2.0,
                timeout=300,
                skip_existing=True,
                preserve_hierarchy=True,
            ),
        )

        self.save_configuration(template_config, file_path)
        logger.info(f"Template configuration created at {file_path}")
