"""
Tests for Configuration Manager

This module tests the configuration management system including:
- Configuration loading from files and environment
- Validation of configuration parameters
- MCP server configuration generation
- Template creation and file operations
"""

import os
import json
import yaml
import tempfile
import pytest
from pathlib import Path
from unittest.mock import patch, mock_open

from src.config.config_manager import (
    ConfigurationManager,
    ApplicationConfig,
    MCPServerConfig,
    DatabaseConfig,
    ProcessingConfig,
    LogLevel,
    MCPTransport,
    ConfigurationError
)


class TestConfigurationManager:
    """Test cases for ConfigurationManager class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.config_file = self.temp_dir / "test_config.yaml"
        self.manager = ConfigurationManager(self.config_file)
    
    def teardown_method(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_load_default_configuration(self):
        """Test loading default configuration when no file exists."""
        # Provide minimal environment to pass validation
        with patch.dict(os.environ, {'NOTION_API_KEY': 'secret_test_key_for_validation_only'}):
            manager = ConfigurationManager()
            config = manager.load_configuration()
        
        assert isinstance(config, ApplicationConfig)
        assert config.log_level == LogLevel.INFO
        assert config.debug is False
        assert isinstance(config.database, DatabaseConfig)
        assert isinstance(config.processing, ProcessingConfig)
    
    def test_load_yaml_configuration(self):
        """Test loading configuration from YAML file."""
        config_data = {
            'log_level': 'DEBUG',
            'debug': True,
            'database': {
                'path': 'test.db',
                'backup_enabled': False
            },
            'processing': {
                'batch_size': 5,
                'max_retries': 2
            }
        }
        
        with open(self.config_file, 'w') as f:
            yaml.dump(config_data, f)
        
        config = self.manager.load_configuration()
        
        assert config.log_level == LogLevel.DEBUG
        assert config.debug is True
        assert config.database.path == 'test.db'
        assert config.database.backup_enabled is False
        assert config.processing.batch_size == 5
        assert config.processing.max_retries == 2
    
    def test_load_json_configuration(self):
        """Test loading configuration from JSON file."""
        json_file = self.temp_dir / "test_config.json"
        config_data = {
            'log_level': 'WARNING',
            'mcp_servers': {
                'test_server': {
                    'transport': 'streamable_http',
                    'url': 'http://test.com/mcp',
                    'enabled': True
                }
            }
        }
        
        with open(json_file, 'w') as f:
            json.dump(config_data, f)
        
        manager = ConfigurationManager(json_file)
        config = manager.load_configuration()
        
        assert config.log_level == LogLevel.WARNING
        assert 'test_server' in config.mcp_servers
        assert config.mcp_servers['test_server'].url == 'http://test.com/mcp'
    
    @patch.dict(os.environ, {
        'LOG_LEVEL': 'ERROR',
        'DEBUG': 'true',
        'NOTION_API_KEY': 'secret_test_key',
        'DATABASE_PATH': '/tmp/test.db',
        'WORD_MCP_SERVER_URL': 'http://localhost:4000/mcp/',
        'PROCESSING_BATCH_SIZE': '10'
    })
    def test_load_environment_configuration(self):
        """Test loading configuration from environment variables."""
        config = self.manager.load_configuration()
        
        assert config.log_level == LogLevel.ERROR
        assert config.debug is True
        assert config.notion_api_key == 'secret_test_key'
        assert config.database.path == '/tmp/test.db'
        assert config.processing.batch_size == 10
        
        # Check MCP server configuration
        assert 'word' in config.mcp_servers
        assert config.mcp_servers['word'].url == 'http://localhost:4000/mcp/'
    
    def test_configuration_merge_priority(self):
        """Test that environment variables override file configuration."""
        # Create config file
        config_data = {
            'log_level': 'INFO',
            'debug': False,
            'database': {'path': 'file.db'}
        }
        
        with open(self.config_file, 'w') as f:
            yaml.dump(config_data, f)
        
        # Override with environment
        with patch.dict(os.environ, {
            'LOG_LEVEL': 'DEBUG',
            'DATABASE_PATH': 'env.db'
        }):
            config = self.manager.load_configuration()
        
        # Environment should override file
        assert config.log_level == LogLevel.DEBUG
        assert config.database.path == 'env.db'
        # File values should remain for non-overridden settings
        assert config.debug is False
    
    def test_create_default_mcp_servers(self):
        """Test creation of default MCP server configurations."""
        with patch.dict(os.environ, {'NOTION_API_KEY': 'secret_test_key'}):
            config = self.manager.load_configuration()
        
        assert 'word' in config.mcp_servers
        assert 'notion' in config.mcp_servers
        
        word_server = config.mcp_servers['word']
        assert word_server.transport == MCPTransport.STREAMABLE_HTTP
        assert word_server.url == 'http://localhost:3000/mcp/'
        
        notion_server = config.mcp_servers['notion']
        assert notion_server.transport == MCPTransport.STREAMABLE_HTTP
        assert 'Authorization' in notion_server.headers
    
    def test_validate_configuration_success(self):
        """Test successful configuration validation."""
        with patch.dict(os.environ, {'NOTION_API_KEY': 'secret_test_key'}):
            config = self.manager.load_configuration()
        
        # Should not raise any exception
        assert config is not None
    
    def test_validate_configuration_missing_notion_key(self):
        """Test validation failure when Notion API key is missing."""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ConfigurationError) as exc_info:
                self.manager.load_configuration()
            
            assert "NOTION_API_KEY is required" in str(exc_info.value)
    
    def test_validate_configuration_invalid_mcp_server(self):
        """Test validation failure for invalid MCP server configuration."""
        config_data = {
            'mcp_servers': {
                'invalid_server': {
                    'transport': 'streamable_http',
                    'enabled': True
                    # Missing required 'url' field
                }
            }
        }
        
        with open(self.config_file, 'w') as f:
            yaml.dump(config_data, f)
        
        with pytest.raises(ConfigurationError) as exc_info:
            self.manager.load_configuration()
        
        assert "URL is required" in str(exc_info.value)
    
    def test_save_configuration_yaml(self):
        """Test saving configuration to YAML file."""
        config = ApplicationConfig(
            log_level=LogLevel.DEBUG,
            debug=True,
            notion_api_key='secret_test_key'
        )
        
        yaml_file = self.temp_dir / "saved_config.yaml"
        self.manager.save_configuration(config, yaml_file)
        
        assert yaml_file.exists()
        
        # Load and verify
        with open(yaml_file, 'r') as f:
            saved_data = yaml.safe_load(f)
        
        assert saved_data['log_level'] == 'DEBUG'
        assert saved_data['debug'] is True
        assert saved_data['notion_api_key'] == '[REDACTED]'  # Should be redacted
    
    def test_save_configuration_json(self):
        """Test saving configuration to JSON file."""
        config = ApplicationConfig(log_level=LogLevel.INFO)
        
        json_file = self.temp_dir / "saved_config.json"
        self.manager.save_configuration(config, json_file)
        
        assert json_file.exists()
        
        # Load and verify
        with open(json_file, 'r') as f:
            saved_data = json.load(f)
        
        assert saved_data['log_level'] == 'INFO'
    
    def test_get_mcp_server_config_dict(self):
        """Test getting MCP server configuration dictionary."""
        with patch.dict(os.environ, {'NOTION_API_KEY': 'secret_test_key'}):
            config = self.manager.load_configuration()
        
        mcp_config = self.manager.get_mcp_server_config_dict()
        
        assert isinstance(mcp_config, dict)
        assert 'word' in mcp_config
        assert 'notion' in mcp_config
        
        word_config = mcp_config['word']
        assert word_config['transport'] == 'streamable_http'
        assert word_config['url'] == 'http://localhost:3000/mcp/'
        assert 'headers' in word_config
    
    def test_create_template_config(self):
        """Test creating template configuration file."""
        template_file = self.temp_dir / "template.yaml"
        self.manager.create_template_config(template_file)
        
        assert template_file.exists()
        
        # Load and verify template
        with open(template_file, 'r') as f:
            template_data = yaml.safe_load(f)
        
        assert 'mcp_servers' in template_data
        assert 'database' in template_data
        assert 'processing' in template_data
        assert template_data['log_level'] == 'INFO'
    
    def test_unsupported_file_format(self):
        """Test error handling for unsupported configuration file format."""
        txt_file = self.temp_dir / "config.txt"
        txt_file.write_text("invalid config")
        
        manager = ConfigurationManager(txt_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load_configuration()
        
        assert "Unsupported configuration file format" in str(exc_info.value)
    
    def test_invalid_yaml_file(self):
        """Test error handling for invalid YAML file."""
        self.config_file.write_text("invalid: yaml: content: [")
        
        with pytest.raises(ConfigurationError) as exc_info:
            self.manager.load_configuration()
        
        assert "Failed to load configuration file" in str(exc_info.value)
    
    def test_invalid_json_file(self):
        """Test error handling for invalid JSON file."""
        json_file = self.temp_dir / "invalid.json"
        json_file.write_text('{"invalid": json content}')
        
        manager = ConfigurationManager(json_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load_configuration()
        
        assert "Failed to load configuration file" in str(exc_info.value)
    
    def test_configuration_not_loaded_error(self):
        """Test error when trying to get MCP config before loading."""
        manager = ConfigurationManager()
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.get_mcp_server_config_dict()
        
        assert "Configuration not loaded" in str(exc_info.value)


class TestMCPServerConfig:
    """Test cases for MCPServerConfig dataclass."""
    
    def test_mcp_server_config_creation(self):
        """Test creating MCP server configuration."""
        config = MCPServerConfig(
            name='test_server',
            transport=MCPTransport.STREAMABLE_HTTP,
            url='http://test.com/mcp',
            headers={'Authorization': 'Bearer token'},
            enabled=True,
            timeout=60
        )
        
        assert config.name == 'test_server'
        assert config.transport == MCPTransport.STREAMABLE_HTTP
        assert config.url == 'http://test.com/mcp'
        assert config.headers['Authorization'] == 'Bearer token'
        assert config.enabled is True
        assert config.timeout == 60
    
    def test_mcp_server_config_defaults(self):
        """Test MCP server configuration default values."""
        config = MCPServerConfig(
            name='test_server',
            transport=MCPTransport.STDIO
        )
        
        assert config.enabled is True
        assert config.timeout == 30
        assert config.retry_attempts == 3
        assert config.retry_delay == 1.0
        assert config.headers == {}
        assert config.env == {}


class TestDatabaseConfig:
    """Test cases for DatabaseConfig dataclass."""
    
    def test_database_config_defaults(self):
        """Test database configuration default values."""
        config = DatabaseConfig()
        
        assert config.path == "indexer.db"
        assert config.backup_enabled is True
        assert config.backup_interval == 3600
        assert config.max_connections == 10
        assert config.connection_timeout == 30
    
    def test_database_config_custom_values(self):
        """Test database configuration with custom values."""
        config = DatabaseConfig(
            path="/custom/path/db.sqlite",
            backup_enabled=False,
            max_connections=5
        )
        
        assert config.path == "/custom/path/db.sqlite"
        assert config.backup_enabled is False
        assert config.max_connections == 5


class TestProcessingConfig:
    """Test cases for ProcessingConfig dataclass."""
    
    def test_processing_config_defaults(self):
        """Test processing configuration default values."""
        config = ProcessingConfig()
        
        assert config.batch_size == 1
        assert config.max_retries == 3
        assert config.retry_delay == 2.0
        assert config.timeout == 300
        assert config.skip_existing is True
        assert config.preserve_hierarchy is True
    
    def test_processing_config_custom_values(self):
        """Test processing configuration with custom values."""
        config = ProcessingConfig(
            batch_size=10,
            max_retries=5,
            timeout=600,
            skip_existing=False
        )
        
        assert config.batch_size == 10
        assert config.max_retries == 5
        assert config.timeout == 600
        assert config.skip_existing is False


class TestApplicationConfig:
    """Test cases for ApplicationConfig dataclass."""
    
    def test_application_config_defaults(self):
        """Test application configuration default values."""
        config = ApplicationConfig()
        
        assert config.log_level == LogLevel.INFO
        assert config.debug is False
        assert isinstance(config.database, DatabaseConfig)
        assert isinstance(config.processing, ProcessingConfig)
        assert config.mcp_servers == {}
        assert config.notion_api_key is None
        assert config.input_path is None
        assert config.notion_page_id is None
        assert config.dry_run is False
    
    def test_application_config_with_mcp_servers(self):
        """Test application configuration with MCP servers."""
        word_server = MCPServerConfig(
            name='word',
            transport=MCPTransport.STREAMABLE_HTTP,
            url='http://localhost:3000/mcp/'
        )
        
        config = ApplicationConfig(
            mcp_servers={'word': word_server},
            notion_api_key='secret_key'
        )
        
        assert 'word' in config.mcp_servers
        assert config.mcp_servers['word'].name == 'word'
        assert config.notion_api_key == 'secret_key'


class TestConfigurationIntegration:
    """Integration tests for configuration management."""
    
    def test_full_configuration_workflow(self):
        """Test complete configuration loading and saving workflow."""
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "full_config.yaml"
            
            # Create manager and load default config
            manager = ConfigurationManager(config_file)
            
            with patch.dict(os.environ, {
                'NOTION_API_KEY': 'secret_integration_key',
                'LOG_LEVEL': 'DEBUG',
                'DATABASE_PATH': '/tmp/integration.db'
            }):
                config = manager.load_configuration()
            
            # Verify loaded configuration
            assert config.log_level == LogLevel.DEBUG
            assert config.notion_api_key == 'secret_integration_key'
            assert config.database.path == '/tmp/integration.db'
            
            # Save configuration
            manager.save_configuration(config, config_file)
            
            # Load saved configuration
            manager2 = ConfigurationManager(config_file)
            config2 = manager2.load_configuration()
            
            # Verify saved and loaded configuration matches
            assert config2.log_level == LogLevel.DEBUG
            assert config2.database.path == '/tmp/integration.db'
            
            # Get MCP configuration
            mcp_config = manager2.get_mcp_server_config_dict()
            assert isinstance(mcp_config, dict)
            assert len(mcp_config) > 0
    
    def test_configuration_validation_workflow(self):
        """Test configuration validation in realistic scenarios."""
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "validation_config.yaml"
            
            # Test valid configuration
            valid_config = {
                'log_level': 'INFO',
                'mcp_servers': {
                    'word': {
                        'transport': 'streamable_http',
                        'url': 'http://localhost:3000/mcp/',
                        'enabled': True
                    },
                    'notion': {
                        'transport': 'streamable_http',
                        'url': 'https://mcp.notion.com/mcp',
                        'enabled': True
                    }
                }
            }
            
            with open(config_file, 'w') as f:
                yaml.dump(valid_config, f)
            
            manager = ConfigurationManager(config_file)
            
            # Should succeed with valid API key
            with patch.dict(os.environ, {'NOTION_API_KEY': 'secret_valid_key'}):
                config = manager.load_configuration()
                assert config is not None
            
            # Should fail without API key
            with patch.dict(os.environ, {}, clear=True):
                with pytest.raises(ConfigurationError):
                    manager.load_configuration()


if __name__ == "__main__":
    pytest.main([__file__])