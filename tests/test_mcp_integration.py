"""
Integration tests for MCP Client Manager.

Tests the MCPClientManager integration with actual MCP functionality,
focusing on tool availability and session management.
"""

import pytest
import os
from unittest.mock import Mock, AsyncMock, patch
from contextlib import asynccontextmanager

from src.services.mcp_client import MCPClientManager, MCPConnectionError


class TestMCPIntegration:
    """Integration test cases for MCPClientManager."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.manager = MCPClientManager()
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_integration_key'})
    async def test_full_initialization_and_tool_retrieval_workflow(self, mock_client_class):
        """Test complete workflow from initialization to tool retrieval."""
        # Setup mock client
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        
        # Mock tools
        mock_word_tool = Mock()
        mock_word_tool.name = "read_docx"
        mock_word_tool.description = "Read DOCX file content"
        
        mock_notion_tool = Mock()
        mock_notion_tool.name = "create_page"
        mock_notion_tool.description = "Create Notion page"
        
        mock_tools = [mock_word_tool, mock_notion_tool]
        mock_client.get_tools.return_value = mock_tools
        
        # Mock session for connection testing
        mock_session = AsyncMock()
        mock_tools_response = Mock()
        mock_tools_response.tools = [mock_word_tool, mock_notion_tool]
        mock_session.list_tools.return_value = mock_tools_response
        
        @asynccontextmanager
        async def mock_get_session(server_name):
            yield mock_session
        
        mock_client.get_session = mock_get_session
        
        # Test full workflow
        # 1. Initialize client
        client = await self.manager.initialize_client()
        assert client == mock_client
        mock_client.connect.assert_called_once()
        
        # 2. Test connections
        connection_result = await self.manager.test_connections()
        assert connection_result is True
        
        # 3. Get tools for assistant
        tools = await self.manager.get_tools_for_assistant()
        assert len(tools) == 2
        assert mock_word_tool in tools
        assert mock_notion_tool in tools
        
        # 4. Test session management
        async with self.manager.get_session("word") as session:
            assert session == mock_session
        
        async with self.manager.get_session("notion") as session:
            assert session == mock_session
        
        # 5. Cleanup
        await self.manager.cleanup_connections()
        mock_client.close.assert_called_once()
        assert self.manager.client is None
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    async def test_tool_availability_with_server_failures(self, mock_client_class):
        """Test tool availability when some servers fail."""
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        
        # Mock partial tool availability (only some tools work)
        mock_working_tool = Mock()
        mock_working_tool.name = "working_tool"
        
        mock_client.get_tools.return_value = [mock_working_tool]
        
        # Mock session that fails for one server but works for another
        call_count = 0
        
        @asynccontextmanager
        async def mock_get_session(server_name):
            nonlocal call_count
            call_count += 1
            if server_name == "word":
                # Word server works
                mock_session = AsyncMock()
                mock_tools_response = Mock()
                mock_tools_response.tools = [mock_working_tool]
                mock_session.list_tools.return_value = mock_tools_response
                yield mock_session
            else:
                # Notion server fails
                raise Exception("Notion server unavailable")
        
        mock_client.get_session = mock_get_session
        
        await self.manager.initialize_client()
        
        # Connection test should fail due to notion server failure
        connection_result = await self.manager.test_connections()
        assert connection_result is False
        
        # But tools should still be available from working servers
        tools = await self.manager.get_tools_for_assistant()
        assert len(tools) == 1
        assert mock_working_tool in tools
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    async def test_session_lifecycle_management(self, mock_client_class):
        """Test session creation and cleanup lifecycle."""
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        
        # Track session lifecycle
        session_created = False
        session_closed = False
        
        class MockSession:
            def __init__(self):
                nonlocal session_created
                session_created = True
            
            async def __aenter__(self):
                return self
            
            async def __aexit__(self, exc_type, exc_val, exc_tb):
                nonlocal session_closed
                session_closed = True
        
        @asynccontextmanager
        async def mock_get_session(server_name):
            session = MockSession()
            async with session:
                yield session
        
        mock_client.get_session = mock_get_session
        
        await self.manager.initialize_client()
        
        # Test session lifecycle
        async with self.manager.get_session("word") as session:
            assert session_created is True
            assert isinstance(session, MockSession)
        
        # Session should be properly closed after context exit
        assert session_closed is True
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    async def test_concurrent_session_access(self, mock_client_class):
        """Test concurrent access to different server sessions."""
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        
        # Mock different sessions for different servers
        word_session = AsyncMock()
        notion_session = AsyncMock()
        
        @asynccontextmanager
        async def mock_get_session(server_name):
            if server_name == "word":
                yield word_session
            elif server_name == "notion":
                yield notion_session
            else:
                raise ValueError(f"Unknown server: {server_name}")
        
        mock_client.get_session = mock_get_session
        
        await self.manager.initialize_client()
        
        # Test concurrent session access
        async with self.manager.get_session("word") as w_session:
            async with self.manager.get_session("notion") as n_session:
                assert w_session == word_session
                assert n_session == notion_session
                assert w_session != n_session
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    async def test_error_recovery_and_reconnection(self, mock_client_class):
        """Test error recovery and reconnection capabilities."""
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        
        # Simulate connection failure followed by recovery
        connection_attempts = 0
        
        async def mock_connect():
            nonlocal connection_attempts
            connection_attempts += 1
            if connection_attempts == 1:
                raise Exception("Initial connection failed")
            # Second attempt succeeds
        
        mock_client.connect = mock_connect
        
        # First initialization should fail
        with pytest.raises(MCPConnectionError):
            await self.manager.initialize_client()
        
        # Second initialization should succeed
        client = await self.manager.initialize_client()
        assert client == mock_client
        assert connection_attempts == 2
    
    @pytest.mark.asyncio
    @patch('src.services.mcp_client.MultiServerMCPClient')
    @patch.dict(os.environ, {'NOTION_API_KEY': 'test_key'})
    async def test_tool_functionality_validation(self, mock_client_class):
        """Test validation of tool functionality and metadata."""
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        
        # Create mock tools with realistic metadata
        mock_word_tool = Mock()
        mock_word_tool.name = "read_docx_content"
        mock_word_tool.description = "Extract content from DOCX files"
        mock_word_tool.parameters = {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to DOCX file"}
            },
            "required": ["file_path"]
        }
        
        mock_notion_tool = Mock()
        mock_notion_tool.name = "create_notion_page"
        mock_notion_tool.description = "Create a new page in Notion"
        mock_notion_tool.parameters = {
            "type": "object",
            "properties": {
                "parent_id": {"type": "string", "description": "Parent page ID"},
                "title": {"type": "string", "description": "Page title"},
                "content": {"type": "array", "description": "Page content blocks"}
            },
            "required": ["parent_id", "title"]
        }
        
        mock_tools = [mock_word_tool, mock_notion_tool]
        mock_client.get_tools.return_value = mock_tools
        
        await self.manager.initialize_client()
        tools = await self.manager.get_tools_for_assistant()
        
        # Validate tool availability and metadata
        assert len(tools) == 2
        
        # Check that tools have expected attributes
        tool_names = [tool.name for tool in tools]
        assert "read_docx_content" in tool_names
        assert "create_notion_page" in tool_names
        
        # Validate tool descriptions are present
        for tool in tools:
            assert hasattr(tool, 'description')
            assert tool.description is not None
            assert len(tool.description) > 0