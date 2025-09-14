"""
Unit tests for MCP Client Manager.

Tests the MCPClientManager class functionality including configuration,
connection handling, and error scenarios.
"""

import pytest
import pytest_asyncio
import os
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from contextlib import asynccontextmanager

from src.services.mcp_client import MCPClientManager, MCPConnectionError


class TestMCPClientManager:
    """Test cases for MCPClientManager class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.manager = MCPClientManager()
    
    def test_init(self):
        """Test MCPClientManager initialization."""
        assert self.manager.client is None
        assert self.manager._server_config is None
    
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    def test_create_server_config_with_defaults(self):
        """Test server configuration creation with default URLs."""
        config = self.manager.create_server_config()
        
        assert 'word' in config
        assert 'notion' in config
        
        # Check Word server config
        word_config = config['word']
        assert word_config['transport'] == 'streamable_http'
        assert word_config['url'] == 'http://localhost:3000/mcp/'
        assert word_config['headers']['Content-Type'] == 'application/json'
        
        # Check Notion server config
        notion_config = config['notion']
        assert notion_config['transport'] == 'streamable_http'
        assert notion_config['url'] == 'https://mcp.notion.com/mcp'
        assert notion_config['headers']['Authorization'] == 'Bearer test_key'
        assert notion_config['headers']['Content-Type'] == 'application/json'
    
    @patch.dict(os.environ, {
        'NOTION_API_KEY': 'custom_key',
        'WORD_MCP_SERVER_URL': 'http://custom-word:4000/mcp/',
        'NOTION_MCP_SERVER_URL': 'https://custom-notion.com/mcp'
    })
    def test_create_server_config_with_custom_urls(self):
        """Test server configuration creation with custom URLs."""
        config = self.manager.create_server_config()
        
        assert config['word']['url'] == 'http://custom-word:4000/mcp/'
        assert config['notion']['url'] == 'https://custom-notion.com/mcp'
        assert config['notion']['headers']['Authorization'] == 'Bearer custom_key'
    
    @patch.dict(os.environ, {}, clear=True)
    def test_create_server_config_missing_notion_key(self):
        """Test server configuration creation fails without Notion API key."""
        with pytest.raises(MCPConnectionError) as exc_info:
            self.manager.create_server_config()
        
        assert "NOTION_API_KEY environment variable is required" in str(exc_info.value)
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    async def test_initialize_client_success(self, mock_client_class):
        """Test successful MCP client initialization."""
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        
        result = await self.manager.initialize_client()
        
        assert result == mock_client
        assert self.manager.client == mock_client
        mock_client.connect.assert_called_once()
        mock_client_class.assert_called_once()
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    async def test_initialize_client_connection_failure(self, mock_client_class):
        """Test MCP client initialization failure."""
        mock_client = AsyncMock()
        mock_client.connect.side_effect = Exception("Connection failed")
        mock_client_class.return_value = mock_client
        
        with pytest.raises(MCPConnectionError) as exc_info:
            await self.manager.initialize_client()
        
        assert "Failed to initialize MCP client" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_test_connections_no_client(self):
        """Test connection testing without initialized client."""
        result = await self.manager.test_connections()
        assert result is False
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    async def test_test_connections_success(self, mock_client_class):
        """Test successful connection testing."""
        # Setup mock client and sessions
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        
        # Mock session context manager
        mock_session = AsyncMock()
        mock_tools_response = Mock()
        mock_tools_response.tools = [Mock(name='test_tool')]
        mock_session.list_tools.return_value = mock_tools_response
        
        @asynccontextmanager
        async def mock_get_session(server_name):
            yield mock_session
        
        mock_client.get_session = mock_get_session
        
        # Initialize client
        await self.manager.initialize_client()
        
        # Test connections
        result = await self.manager.test_connections()
        
        assert result is True
        assert mock_session.list_tools.call_count == 2  # Called for both servers
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    async def test_test_connections_partial_failure(self, mock_client_class):
        """Test connection testing with one server failing."""
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        
        # Mock session that fails for one server
        call_count = 0
        
        @asynccontextmanager
        async def mock_get_session(server_name):
            nonlocal call_count
            call_count += 1
            if call_count == 1:  # First call (word server) succeeds
                mock_session = AsyncMock()
                mock_tools_response = Mock()
                mock_tools_response.tools = []
                mock_session.list_tools.return_value = mock_tools_response
                yield mock_session
            else:  # Second call (notion server) fails
                raise Exception("Connection failed")
        
        mock_client.get_session = mock_get_session
        
        await self.manager.initialize_client()
        result = await self.manager.test_connections()
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_get_tools_for_assistant_no_client(self):
        """Test getting tools without initialized client."""
        with pytest.raises(MCPConnectionError) as exc_info:
            await self.manager.get_tools_for_assistant()
        
        assert "MCP client not initialized" in str(exc_info.value)
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    async def test_get_tools_for_assistant_success(self, mock_client_class):
        """Test successful tool retrieval for assistant."""
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        
        # Mock tools
        mock_tool1 = Mock()
        mock_tool2 = Mock()
        mock_tools = [mock_tool1, mock_tool2]
        
        # Mock get_tools method
        mock_client.get_tools.return_value = mock_tools
        
        await self.manager.initialize_client()
        tools = await self.manager.get_tools_for_assistant()
        
        assert len(tools) == 2
        assert mock_tool1 in tools
        assert mock_tool2 in tools
        mock_client.get_tools.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_session_no_client(self):
        """Test getting session without initialized client."""
        with pytest.raises(MCPConnectionError) as exc_info:
            async with self.manager.get_session("word"):
                pass
        
        assert "MCP client not initialized" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_get_session_invalid_server(self):
        """Test getting session with invalid server name."""
        self.manager.client = AsyncMock()
        
        with pytest.raises(MCPConnectionError) as exc_info:
            async with self.manager.get_session("invalid"):
                pass
        
        assert "Invalid server name: invalid" in str(exc_info.value)
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    async def test_get_session_success(self, mock_client_class):
        """Test successful session retrieval."""
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        
        mock_session = AsyncMock()
        
        @asynccontextmanager
        async def mock_get_session(server_name):
            yield mock_session
        
        mock_client.get_session = mock_get_session
        
        await self.manager.initialize_client()
        
        async with self.manager.get_session("word") as session:
            assert session == mock_session
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    async def test_cleanup_connections_success(self, mock_client_class):
        """Test successful connection cleanup."""
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        
        await self.manager.initialize_client()
        await self.manager.cleanup_connections()
        
        mock_client.close.assert_called_once()
        assert self.manager.client is None
        assert self.manager._server_config is None
    
    @pytest.mark.asyncio
    async def test_cleanup_connections_no_client(self):
        """Test cleanup when no client is initialized."""
        # Should not raise an exception
        await self.manager.cleanup_connections()
        assert self.manager.client is None
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    async def test_cleanup_connections_with_error(self, mock_client_class):
        """Test cleanup with client close error."""
        mock_client = AsyncMock()
        mock_client.close.side_effect = Exception("Close failed")
        mock_client_class.return_value = mock_client
        
        await self.manager.initialize_client()
        
        # Should not raise exception, just log error
        await self.manager.cleanup_connections()
        
        assert self.manager.client is None
        assert self.manager._server_config is None