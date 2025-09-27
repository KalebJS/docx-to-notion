# Setup Guide for DOCX to Notion Indexer

This guide will help you set up and configure the DOCX to Notion Indexer application.

## Quick Start

1. **Run the automated setup:**

    ```bash
    python scripts/setup.py
    ```

2. **Follow the interactive prompts** to configure your environment and MCP servers.

3. **Start using the indexer:**
    ```bash
    python main.py /path/to/docx/files your-notion-page-id
    ```

## Detailed Setup Instructions

### Prerequisites

- Python 3.13 or higher
- UV package manager (recommended) or pip
- Internet connection for Notion MCP server
- Notion integration token

### Step 1: Install Dependencies

Using UV (recommended):

```bash
uv sync
```

Using pip:

```bash
pip install -r requirements.txt
```

### Step 2: Environment Configuration

#### Option A: Interactive Setup

```bash
python scripts/setup.py
```

#### Option B: Manual Setup

1. **Create environment file:**

    ```bash
    python scripts/setup.py --env-template
    cp .env.template .env
    ```

2. **Edit `.env` file with your values:**

    ```bash
    # Required
    NOTION_API_KEY=ntn_your_notion_integration_token_here

    # Optional (with defaults)
    WORD_MCP_SERVER_URL=http://localhost:3000/mcp/
    NOTION_MCP_SERVER_URL=https://mcp.notion.com/mcp
    DATABASE_PATH=indexer.db
    LOG_LEVEL=INFO
    DEBUG=false
    ```

### Step 3: Configuration File

#### Option A: Use Template

```bash
python scripts/setup.py --config-template
```

#### Option B: Manual Creation

Create `config.yaml`:

```yaml
log_level: INFO
debug: false

mcp_servers:
    word:
        name: word
        transport: streamable_http
        url: http://localhost:3000/mcp/
        headers:
            Content-Type: application/json
        enabled: true

    notion:
        name: notion
        transport: streamable_http
        url: https://mcp.notion.com/mcp
        headers:
            Content-Type: application/json
            Authorization: Bearer ${NOTION_API_KEY}
        enabled: true

database:
    path: indexer.db
    backup_enabled: true

processing:
    batch_size: 1
    max_retries: 3
    preserve_hierarchy: true
```

### Step 4: MCP Server Setup

#### Automated Installation

```bash
./scripts/install_mcp_servers.sh
```

#### Manual Setup

**Word MCP Server:**

1. Install the Word MCP server (repository location may vary)
2. Start it on port 3000:
    ```bash
    python word_mcp_server.py --port 3000
    ```

**Notion MCP Server:**

- Uses the official Notion MCP endpoint
- No local installation required
- Requires NOTION_API_KEY environment variable

### Step 5: Get Notion API Key

1. Go to [Notion Developers](https://developers.notion.com/)
2. Create a new integration
3. Copy the "Internal Integration Token"
4. Add it to your `.env` file as `NOTION_API_KEY`
5. Share your target Notion page with the integration

### Step 6: Validation

Validate your setup:

```bash
python scripts/setup.py --validate
```

## Configuration Options

### Environment Variables

| Variable                  | Required | Default                      | Description                                 |
| ------------------------- | -------- | ---------------------------- | ------------------------------------------- |
| `NOTION_API_KEY`          | Yes      | -                            | Notion integration token                    |
| `WORD_MCP_SERVER_URL`     | No       | `http://localhost:3000/mcp/` | Word MCP server endpoint                    |
| `NOTION_MCP_SERVER_URL`   | No       | `https://mcp.notion.com/mcp` | Notion MCP server endpoint                  |
| `DATABASE_PATH`           | No       | `indexer.db`                 | SQLite database file path                   |
| `LOG_LEVEL`               | No       | `INFO`                       | Logging level (DEBUG, INFO, WARNING, ERROR) |
| `DEBUG`                   | No       | `false`                      | Enable debug mode                           |
| `DATABASE_BACKUP_ENABLED` | No       | `true`                       | Enable database backups                     |
| `PROCESSING_BATCH_SIZE`   | No       | `1`                          | Files to process in batch                   |
| `PROCESSING_MAX_RETRIES`  | No       | `3`                          | Max retry attempts                          |

### MCP Server Configuration

The application supports multiple MCP transport types:

#### Streamable HTTP (Default)

```yaml
mcp_servers:
    word:
        transport: streamable_http
        url: http://localhost:3000/mcp/
```

#### Server-Sent Events (SSE)

```yaml
mcp_servers:
    notion:
        transport: sse
        url: https://mcp.notion.com/sse
```

#### Standard I/O (STDIO)

```yaml
mcp_servers:
    local_server:
        transport: stdio
        command: npx
        args: ["-y", "mcp-remote", "https://mcp.notion.com/mcp"]
```

### Database Configuration

```yaml
database:
    path: indexer.db # Database file path
    backup_enabled: true # Enable automatic backups
    backup_interval: 3600 # Backup interval in seconds
    max_connections: 10 # Maximum database connections
    connection_timeout: 30 # Connection timeout in seconds
```

### Processing Configuration

```yaml
processing:
    batch_size: 1 # Process one file at a time
    max_retries: 3 # Maximum retry attempts
    retry_delay: 2.0 # Delay between retries (seconds)
    timeout: 300 # Processing timeout (seconds)
    skip_existing: true # Skip already processed files
    preserve_hierarchy: true # Maintain directory structure
```

## Troubleshooting

### Common Issues

#### 1. "NOTION_API_KEY is not set"

- Ensure you've created a Notion integration
- Copy the token to your `.env` file
- Make sure the integration has access to your target page

#### 2. "Word MCP server not accessible"

- Check if the server is running: `curl http://localhost:3000/mcp/`
- Verify the port is not blocked by firewall
- Check server logs for errors

#### 3. "Configuration validation failed"

- Run: `python scripts/setup.py --validate`
- Check the validation report for specific issues
- Ensure all required environment variables are set

#### 4. "Database permission denied"

- Check write permissions for the database directory
- Ensure the database path is accessible
- Try using an absolute path

### Validation Commands

```bash
# Validate environment variables
python src/config/env_validator.py validate

# Create environment template
python src/config/env_validator.py template

# Show environment help
python src/config/env_validator.py help

# Validate complete setup
python scripts/setup.py --validate
```

### Logging and Debugging

Enable debug logging:

```bash
export LOG_LEVEL=DEBUG
export DEBUG=true
```

Or in your configuration file:

```yaml
log_level: DEBUG
debug: true
```

### MCP Server Testing

Test MCP server connections:

```bash
# Test Word MCP server
curl -X POST http://localhost:3000/mcp/ \
  -H "Content-Type: application/json" \
  -d '{"method": "tools/list"}'

# Test Notion MCP server (requires API key)
curl -X POST https://mcp.notion.com/mcp \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $NOTION_API_KEY" \
  -d '{"method": "tools/list"}'
```

## Advanced Configuration

### Custom MCP Servers

Add custom MCP servers to your configuration:

```yaml
mcp_servers:
    custom_server:
        name: custom_server
        transport: streamable_http
        url: https://your-custom-server.com/mcp
        headers:
            Authorization: Bearer your-token
            Custom-Header: value
        enabled: true
        timeout: 60
        retry_attempts: 5
```

### Multiple Configuration Files

You can use different configuration files for different environments:

```bash
# Development
python main.py --config config.dev.yaml input_path notion_page_id

# Production
python main.py --config config.prod.yaml input_path notion_page_id
```

### Configuration Inheritance

Configuration sources are merged in this order (later overrides earlier):

1. Default values
2. Configuration file
3. Environment variables
4. Command-line arguments

## Security Considerations

1. **Never commit API keys** to version control
2. **Use environment variables** for sensitive data
3. **Restrict file permissions** on configuration files containing secrets
4. **Use HTTPS** for MCP server connections when possible
5. **Regularly rotate** API keys and tokens

## Getting Help

If you encounter issues:

1. Check the [troubleshooting section](#troubleshooting)
2. Run the validation commands
3. Check the application logs
4. Review the MCP server documentation
5. Open an issue with detailed error messages and configuration (redact sensitive data)

## Next Steps

After successful setup:

1. **Test with a small directory** first
2. **Review the processing summary** after each run
3. **Monitor the database** for processing status
4. **Set up regular backups** if processing large volumes
5. **Consider automation** for regular processing tasks
