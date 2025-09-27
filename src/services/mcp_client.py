"""
MCP Client Manager for handling connections to multiple MCP servers.

This module provides the MCPClientManager class that manages connections
to both Word and Notion MCP servers using LangChain's MCP adapters.
"""

import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncContextManager, final

from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.sessions import Connection

from src.config.config_manager import ApplicationConfig, ConfigurationManager

from ..config.config_manager import ApplicationConfig, ConfigurationManager

logger = logging.getLogger(__name__)


class MCPConnectionError(Exception):
    """Raised when MCP server connection fails."""

    pass


@final
class MCPClientManager:
    """
    Manages connections to multiple MCP servers and provides tools for assistant integration.

    This class handles initialization of MultiServerMCPClient with Word and Notion MCP
    server configurations, manages authentication, and provides MCP tools to assistants.
    """

    def __init__(self, config: ApplicationConfig | None = None) -> None:
        """
        Initialize the MCP Client Manager.

        Args:
            config: Application configuration object. If None, will load from environment.
        """
        self.client: MultiServerMCPClient | None = None
        self._server_config: dict[str, dict[str, Any]] | None = None
        self.config: ApplicationConfig | None = config

    def create_server_config(self) -> dict[str, dict[str, Any]]:
        """
        Create server configuration for MCP endpoints from application configuration.

        Returns:
            Dict containing server configurations for MCP servers.

        Raises:
            MCPConnectionError: If configuration is invalid or missing required fields.
        """
        if not self.config:
            # Fallback to loading configuration from environment
            self.config = ConfigurationManager().load_configuration()

        try:
            config_manager: ConfigurationManager = ConfigurationManager()
            config_manager.config = self.config
            server_config = config_manager.get_mcp_server_config_dict()

            self._server_config = server_config
            logger.info(
                f"Created MCP server configuration for {len(server_config)} servers"
            )
            return server_config

        except Exception as e:
            raise MCPConnectionError(
                f"Failed to create MCP server configuration: {str(e)}"
            ) from e

    async def initialize_client(self) -> MultiServerMCPClient:
        """
        Initialize MultiServerMCPClient with Word and Notion MCP server configurations.

        Returns:
            Initialized MultiServerMCPClient instance.

        Raises:
            MCPConnectionError: If client initialization fails.
        """
        try:
            if not self._server_config:
                _ = self.create_server_config()

            self.client = MultiServerMCPClient(self._server_config)

            logger.info(
                "Successfully initialized MCP client with Word and Notion servers"
            )
            return self.client

        except Exception as e:
            error_msg = f"Failed to initialize MCP client: {str(e)}"
            logger.error(error_msg)
            raise MCPConnectionError(error_msg) from e

    async def test_connections(self) -> bool:
        """
        Test connections to all configured MCP servers.

        Returns:
            True if all connections are successful, False otherwise.
        """
        if not self.client:
            logger.error("MCP client not initialized. Call initialize_client() first.")
            return False

        try:
            # Test connection by attempting to list tools from each server
            for server_name in ["word", "notion"]:
                try:
                    # Attempt to list tools to verify connection
                    tools = await self.client.get_tools(server_name=server_name)
                    logger.info(
                        f"Successfully connected to {server_name} MCP server. "
                        + f"Available tools: {len(tools) if tools else 0}"
                    )
                except Exception as e:
                    logger.error(
                        f"Failed to connect to {server_name} MCP server: {str(e)}"
                    )
                    return False

            return True

        except Exception as e:
            logger.error(f"Connection test failed: {str(e)}")
            return False

    async def get_tools_for_assistant(self) -> list[BaseTool]:
        """
        Get MCP tools for AI assistant integration.

        Returns:
            List of MCP tools available for the assistant.

        Raises:
            MCPConnectionError: If client is not initialized or tools cannot be retrieved.
        """
        if not self.client:
            raise MCPConnectionError(
                "MCP client not initialized. Call initialize_client() first."
            )

        try:
            # Get tools from all servers using the client's get_tools method
            tools = await self.client.get_tools()

            logger.info(f"Retrieved {len(tools)} tools for assistant integration")
            return tools

        except Exception as e:
            error_msg = f"Failed to get tools for assistant: {str(e)}"
            logger.error(error_msg)
            raise MCPConnectionError(error_msg) from e

    async def get_session(self, server_name: str) -> Any:
        """
        Get a session for a specific MCP server.

        Args:
            server_name: Name of the server ("word" or "notion").

        Returns:
            MCP session for the specified server.

        Raises:
            MCPConnectionError: If client is not initialized or session cannot be created.
        """
        if not self.client:
            raise MCPConnectionError(
                "MCP client not initialized. Call initialize_client() first."
            )

        if server_name not in ["word", "notion"]:
            raise MCPConnectionError(
                f"Invalid server name: {server_name}. Must be 'word' or 'notion'."
            )

        try:
            # For now, return a mock session since the actual implementation depends on the MCP client
            return {"server_name": server_name, "client": self.client}
        except Exception as e:
            error_msg = f"Failed to get session for {server_name} server: {str(e)}"
            logger.error(error_msg)
            raise MCPConnectionError(error_msg) from e

    async def cleanup_connections(self) -> None:
        """
        Clean up MCP client connections and resources.
        """
        if self.client:
            try:
                # For now, just log cleanup since the actual close method depends on the MCP client implementation
                logger.info("Cleaning up MCP client connections")
            except Exception as e:
                logger.error(f"Error during MCP client cleanup: {str(e)}")
            finally:
                self.client = None
                self._server_config = None
