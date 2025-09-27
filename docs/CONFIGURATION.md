# Configuration Management

The DOCX to Notion Indexer uses a comprehensive configuration management system that supports multiple configuration sources and validation.

## Configuration Sources

Configuration is loaded in the following order (later sources override earlier ones):

1. **Default values** - Built-in defaults for all settings
2. **Configuration file** - YAML or JSON file with structured settings
3. **Environment variables** - System environment variables
4. **Command-line arguments** - Runtime parameters

## Configuration File

### Supported Formats

- **YAML** (recommended): `config.yaml`, `config.yml`
- **JSON**: `config.json`

### Example Configuration File

```yaml
# Core application settings
log_level: INFO
debug: false

# MCP server configurations
mcp_servers:
    word:
        name: word
        transport: streamable_http
        url: http://localhost:3000/mcp/
        headers:
            Content-Type: application/json
        enabled: true
        timeout: 30
        retry_attempts: 3
        retry_delay: 1.0

    notion:
        name: notion
        transport: streamable_http
        url: https://mcp.notion.com/mcp
        headers:
            Content-Type: application/json
            Authorization: Bearer ${NOTION_API_KEY}
        enabled: true
        timeout: 30
        retry_attempts: 3
        retry_delay: 1.0

# Database settings
database:
    path: indexer.db
    backup_enabled: true
    backup_interval: 3600 # seconds
    max_connections: 10
    connection_timeout: 30

# Processing behavior
processing:
    batch_size: 1
    max_retries: 3
    retry_delay: 2.0
    timeout: 300
    skip_existing: true
    preserve_hierarchy: true
```

### Creating Configuration Files

#### From Template

```bash
# Create YAML template
python scripts/setup.py --config-template

# Create environment template
python scripts/setup.py --env-template
```

#### Programmatically

```python
from src.config.config_manager import ConfigurationManager

config_manager = ConfigurationManager()
config_manager.create_template_config("my_config.yaml")
```

## Environment Variables

### Required Variables

| Variable         | Description              | Example       |
| ---------------- | ------------------------ | ------------- |
| `NOTION_API_KEY` | Notion integration token | `ntn_abcd...` |

### Optional Variables

| Variable                  | Default                      | Description                |
| ------------------------- | ---------------------------- | -------------------------- |
| `WORD_MCP_SERVER_URL`     | `http://localhost:3000/mcp/` | Word MCP server endpoint   |
| `NOTION_MCP_SERVER_URL`   | `https://mcp.notion.com/mcp` | Notion MCP server endpoint |
| `DATABASE_PATH`           | `indexer.db`                 | SQLite database file path  |
| `LOG_LEVEL`               | `INFO`                       | Logging level              |
| `DEBUG`                   | `false`                      | Enable debug mode          |
| `DATABASE_BACKUP_ENABLED` | `true`                       | Enable database backups    |
| `PROCESSING_BATCH_SIZE`   | `1`                          | Files to process in batch  |
| `PROCESSING_MAX_RETRIES`  | `3`                          | Max retry attempts         |

### Environment File

Create a `.env` file in your project root:

```bash
# Required
NOTION_API_KEY=ntn_your_notion_integration_token_here

# Optional (with defaults shown)
WORD_MCP_SERVER_URL=http://localhost:3000/mcp/
NOTION_MCP_SERVER_URL=https://mcp.notion.com/mcp
DATABASE_PATH=indexer.db
LOG_LEVEL=INFO
DEBUG=false
```

## MCP Server Configuration

### Transport Types

#### Streamable HTTP (Default)

```yaml
mcp_servers:
    server_name:
        transport: streamable_http
        url: https://server.example.com/mcp
        headers:
            Authorization: Bearer token
```

#### Server-Sent Events (SSE)

```yaml
mcp_servers:
    server_name:
        transport: sse
        url: https://server.example.com/sse
```

#### Standard I/O (STDIO)

```yaml
mcp_servers:
    server_name:
        transport: stdio
        command: npx
        args: ["-y", "mcp-remote", "https://server.example.com/mcp"]
```

### Server Configuration Options

| Option           | Type    | Default  | Description                |
| ---------------- | ------- | -------- | -------------------------- |
| `name`           | string  | required | Server identifier          |
| `transport`      | enum    | required | Transport type             |
| `url`            | string  | optional | Server URL (for HTTP/SSE)  |
| `command`        | string  | optional | Command to run (for STDIO) |
| `args`           | list    | optional | Command arguments          |
| `headers`        | dict    | `{}`     | HTTP headers               |
| `env`            | dict    | `{}`     | Environment variables      |
| `enabled`        | boolean | `true`   | Enable/disable server      |
| `timeout`        | integer | `30`     | Connection timeout         |
| `retry_attempts` | integer | `3`      | Retry attempts             |
| `retry_delay`    | float   | `1.0`    | Delay between retries      |

## Configuration Validation

### Automatic Validation

Configuration is automatically validated when loaded:

```python
from src.config.config_manager import ConfigurationManager

config_manager = ConfigurationManager("config.yaml")
config = config_manager.load_configuration()  # Validates automatically
```

### Manual Validation

#### Environment Variables

```bash
# Validate environment
python src/config/env_validator.py validate

# Show validation report
python scripts/setup.py --validate
```

#### Configuration File

```python
from src.config.config_manager import ConfigurationManager

try:
    config_manager = ConfigurationManager("config.yaml")
    config = config_manager.load_configuration()
    print("Configuration is valid")
except ConfigurationError as e:
    print(f"Configuration error: {e}")
```

### Validation Rules

#### Required Fields

- `NOTION_API_KEY` must be set and start with `ntn_`
- MCP servers with `streamable_http` transport must have `url`
- MCP servers with `stdio` transport must have `command`

#### Format Validation

- URLs must be valid HTTP/HTTPS format
- Log levels must be DEBUG, INFO, WARNING, or ERROR
- Boolean values must be true/false, 1/0, yes/no, on/off
- Numeric values must be valid integers/floats

#### Path Validation

- Database path directory must be writable
- Configuration file must be readable

## Usage Examples

### Basic Usage

```python
from src.config.config_manager import ConfigurationManager

# Load with defaults
config_manager = ConfigurationManager()
config = config_manager.load_configuration()

# Load with config file
config_manager = ConfigurationManager("config.yaml")
config = config_manager.load_configuration()
```

### CLI Integration

```bash
# Use default configuration
python main.py /path/to/docs notion-page-id

# Use custom config file
python main.py --config my_config.yaml /path/to/docs notion-page-id

# Override specific settings
python main.py --log-level DEBUG --database-path /tmp/test.db /path/to/docs notion-page-id
```

### MCP Client Integration

```python
from src.services.mcp_client import MCPClientManager
from src.config.config_manager import ConfigurationManager

# Load configuration
config_manager = ConfigurationManager("config.yaml")
config = config_manager.load_configuration()

# Initialize MCP client with configuration
mcp_client = MCPClientManager(config)
await mcp_client.initialize_client()
```

### Saving Configuration

```python
from src.config.config_manager import ConfigurationManager, ApplicationConfig

# Create configuration
config = ApplicationConfig(log_level=LogLevel.DEBUG, debug=True)

# Save to file
config_manager = ConfigurationManager()
config_manager.save_configuration(config, "saved_config.yaml")
```

## Advanced Configuration

### Multiple Environments

Create different configuration files for different environments:

```bash
# Development
config.dev.yaml

# Production
config.prod.yaml

# Testing
config.test.yaml
```

Use with:

```bash
python main.py --config config.prod.yaml /path/to/docs notion-page-id
```

### Configuration Inheritance

Configuration sources are merged hierarchically:

```yaml
# base_config.yaml
log_level: INFO
database:
  path: base.db
  backup_enabled: true

# Environment variables
LOG_LEVEL=DEBUG
DATABASE_PATH=/prod/db.sqlite

# Final merged configuration:
# log_level: DEBUG (from env)
# database:
#   path: /prod/db.sqlite (from env)
#   backup_enabled: true (from file)
```

### Custom MCP Servers

Add custom MCP servers to your configuration:

```yaml
mcp_servers:
    custom_ai:
        name: custom_ai
        transport: streamable_http
        url: https://my-ai-server.com/mcp
        headers:
            Authorization: Bearer my-token
            Custom-Header: value
        enabled: true
        timeout: 60

    local_tool:
        name: local_tool
        transport: stdio
        command: python
        args: ["local_mcp_server.py"]
        env:
            CUSTOM_VAR: value
```

### Dynamic Configuration

Load configuration at runtime:

```python
import os
from src.config.config_manager import ConfigurationManager

# Choose config file based on environment
env = os.getenv('APP_ENV', 'development')
config_file = f"config.{env}.yaml"

config_manager = ConfigurationManager(config_file)
config = config_manager.load_configuration()
```

## Troubleshooting

### Common Issues

#### Configuration Not Found

```
ConfigurationError: Failed to load configuration file config.yaml
```

**Solution**: Check file path and permissions

#### Invalid Format

```
ConfigurationError: Unsupported configuration file format: .txt
```

**Solution**: Use .yaml, .yml, or .json files

#### Missing Required Variables

```
ConfigurationError: NOTION_API_KEY is required when Notion MCP server is enabled
```

**Solution**: Set required environment variables

#### Invalid MCP Configuration

```
ConfigurationError: URL is required for word MCP server with streamable_http transport
```

**Solution**: Add required fields to MCP server configuration

### Debugging Configuration

#### Enable Debug Logging

```bash
export LOG_LEVEL=DEBUG
export DEBUG=true
```

#### Validate Configuration

```bash
python scripts/setup.py --validate
```

#### Check Environment

```bash
python src/config/env_validator.py validate
```

#### Print Current Configuration

```python
from src.config.config_manager import ConfigurationManager

config_manager = ConfigurationManager()
config = config_manager.load_configuration()

print(f"Log Level: {config.log_level}")
print(f"Database: {config.database.path}")
print(f"MCP Servers: {list(config.mcp_servers.keys())}")
```

## Security Considerations

### Sensitive Data

- Never commit API keys to version control
- Use environment variables for secrets
- Redact sensitive data in saved configurations
- Restrict file permissions on config files

### Best Practices

1. **Use environment variables** for sensitive data
2. **Validate all inputs** before use
3. **Use HTTPS** for MCP server connections
4. **Regularly rotate** API keys and tokens
5. **Monitor configuration** for unauthorized changes

### Example Secure Setup

```yaml
# config.yaml (safe to commit)
mcp_servers:
  notion:
    transport: streamable_http
    url: https://mcp.notion.com/mcp
    headers:
      Authorization: Bearer ${NOTION_API_KEY}  # From environment

# .env (never commit)
NOTION_API_KEY=ntn_actual_key_here
```

## Migration Guide

### From Environment-Only Configuration

If you're currently using only environment variables:

1. **Create configuration file**:

    ```bash
    python scripts/setup.py --config-template
    ```

2. **Move settings to config file**:

    ```yaml
    # Instead of WORD_MCP_SERVER_URL=http://localhost:4000/mcp/
    mcp_servers:
        word:
            url: http://localhost:4000/mcp/
    ```

3. **Keep sensitive data in environment**:
    ```bash
    # Keep in .env
    NOTION_API_KEY=secret_key
    ```

### From Legacy Configuration

If you have existing configuration code:

1. **Replace manual config loading**:

    ```python
    # Old way
    config = {
        'notion_api_key': os.getenv('NOTION_API_KEY'),
        'database_path': os.getenv('DATABASE_PATH', 'indexer.db')
    }

    # New way
    from src.config.config_manager import ConfigurationManager
    config_manager = ConfigurationManager()
    config = config_manager.load_configuration()
    ```

2. **Update MCP client initialization**:

    ```python
    # Old way
    mcp_client = MCPClientManager()

    # New way
    mcp_client = MCPClientManager(config)
    ```

This configuration system provides flexibility, validation, and security while maintaining backward compatibility with environment-based configuration.
