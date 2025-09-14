#!/bin/bash

# Installation script for MCP servers required by DOCX to Notion Indexer
# This script helps install and configure the Word and Notion MCP servers

set -e  # Exit on any error

echo "🚀 Installing MCP Servers for DOCX to Notion Indexer"
echo "=================================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Function to check if port is in use
port_in_use() {
    lsof -i :$1 >/dev/null 2>&1
}

# Check prerequisites
check_prerequisites() {
    print_status "Checking prerequisites..."
    
    # Check for Python
    if ! command_exists python3; then
        print_error "Python 3 is required but not installed"
        exit 1
    fi
    print_success "Python 3 found: $(python3 --version)"
    
    # Check for pip
    if ! command_exists pip3; then
        print_error "pip3 is required but not installed"
        exit 1
    fi
    print_success "pip3 found"
    
    # Check for Node.js (for some MCP servers)
    if command_exists node; then
        print_success "Node.js found: $(node --version)"
    else
        print_warning "Node.js not found - some MCP servers may not be available"
    fi
    
    # Check for UV (preferred package manager)
    if command_exists uv; then
        print_success "UV found: $(uv --version)"
        UV_AVAILABLE=true
    else
        print_warning "UV not found - falling back to pip installation"
        UV_AVAILABLE=false
    fi
}

# Install Word MCP Server
install_word_mcp() {
    print_status "Installing Word MCP Server..."
    
    # Check if already running
    if port_in_use 3000; then
        print_warning "Port 3000 is already in use - Word MCP server may already be running"
        return 0
    fi
    
    # Try different installation methods
    if [ "$UV_AVAILABLE" = true ]; then
        print_status "Attempting installation with UV..."
        
        # Try installing with UV (package name may vary)
        if uv tool install office-word-mcp-server 2>/dev/null; then
            print_success "Word MCP server installed with UV"
            print_status "Start it with: uvx office-word-mcp-server --port 3000"
            return 0
        fi
    fi
    
    # Manual installation method
    print_status "Setting up Word MCP server manually..."
    
    # Create MCP servers directory
    mkdir -p ~/.mcp-servers
    cd ~/.mcp-servers
    
    # Clone the repository (placeholder - actual repo may differ)
    if [ ! -d "Office-Word-MCP-Server" ]; then
        print_status "Cloning Word MCP Server repository..."
        if command_exists git; then
            # This is a placeholder URL - replace with actual repository
            git clone https://github.com/microsoft/Office-Word-MCP-Server.git || {
                print_error "Failed to clone Word MCP Server repository"
                print_status "Please install manually:"
                print_status "1. Find the official Word MCP server repository"
                print_status "2. Clone and install according to its documentation"
                print_status "3. Ensure it runs on http://localhost:3000/mcp/"
                return 1
            }
        else
            print_error "Git not found - cannot clone repository"
            return 1
        fi
    fi
    
    cd Office-Word-MCP-Server
    
    # Install dependencies
    print_status "Installing Word MCP server dependencies..."
    if [ -f "requirements.txt" ]; then
        pip3 install -r requirements.txt
    elif [ -f "package.json" ]; then
        npm install
    else
        print_warning "No requirements file found - manual setup may be needed"
    fi
    
    print_success "Word MCP server setup completed"
    print_status "To start the server, run:"
    print_status "cd ~/.mcp-servers/Office-Word-MCP-Server"
    print_status "python3 word_mcp_server.py --port 3000"
}

# Setup Notion MCP Server
setup_notion_mcp() {
    print_status "Setting up Notion MCP Server..."
    
    # Check if NOTION_API_KEY is set
    if [ -z "$NOTION_API_KEY" ]; then
        print_warning "NOTION_API_KEY environment variable not set"
        print_status "The Notion MCP server requires a Notion API key"
        print_status "Get one from: https://developers.notion.com/docs/create-a-notion-integration"
        print_status "Then set: export NOTION_API_KEY=secret_your_key_here"
    else
        print_success "NOTION_API_KEY is set"
    fi
    
    # Test connection to official Notion MCP server
    print_status "Testing connection to Notion MCP server..."
    if command_exists curl; then
        if curl -s --connect-timeout 5 https://mcp.notion.com/mcp >/dev/null; then
            print_success "Notion MCP server is accessible"
        else
            print_warning "Cannot reach Notion MCP server - check internet connection"
        fi
    else
        print_warning "curl not found - cannot test Notion MCP server connection"
    fi
    
    print_status "Notion MCP server uses the official endpoint: https://mcp.notion.com/mcp"
    print_status "No local installation required"
}

# Create startup scripts
create_startup_scripts() {
    print_status "Creating startup scripts..."
    
    # Create Word MCP server startup script
    cat > ~/.mcp-servers/start-word-mcp.sh << 'EOF'
#!/bin/bash
# Startup script for Word MCP Server

echo "Starting Word MCP Server on port 3000..."

# Check if port is already in use
if lsof -i :3000 >/dev/null 2>&1; then
    echo "Port 3000 is already in use"
    exit 1
fi

# Navigate to server directory
cd ~/.mcp-servers/Office-Word-MCP-Server

# Start the server
if [ -f "word_mcp_server.py" ]; then
    python3 word_mcp_server.py --port 3000
elif [ -f "server.js" ]; then
    node server.js --port 3000
else
    echo "Server file not found - please check installation"
    exit 1
fi
EOF
    
    chmod +x ~/.mcp-servers/start-word-mcp.sh
    print_success "Word MCP startup script created: ~/.mcp-servers/start-word-mcp.sh"
    
    # Create environment setup script
    cat > ~/.mcp-servers/setup-env.sh << 'EOF'
#!/bin/bash
# Environment setup for DOCX to Notion Indexer

echo "Setting up environment for DOCX to Notion Indexer..."

# Check if .env file exists
if [ -f ".env" ]; then
    echo "Loading environment from .env file..."
    export $(cat .env | grep -v '^#' | xargs)
else
    echo "No .env file found - using system environment variables"
fi

# Validate required environment variables
if [ -z "$NOTION_API_KEY" ]; then
    echo "ERROR: NOTION_API_KEY is not set"
    echo "Get your API key from: https://developers.notion.com/docs/create-a-notion-integration"
    exit 1
fi

echo "Environment setup complete"
echo "NOTION_API_KEY: ${NOTION_API_KEY:0:10}..."
echo "WORD_MCP_SERVER_URL: ${WORD_MCP_SERVER_URL:-http://localhost:3000/mcp/}"
echo "NOTION_MCP_SERVER_URL: ${NOTION_MCP_SERVER_URL:-https://mcp.notion.com/mcp}"
EOF
    
    chmod +x ~/.mcp-servers/setup-env.sh
    print_success "Environment setup script created: ~/.mcp-servers/setup-env.sh"
}

# Create systemd service (Linux only)
create_systemd_service() {
    if [ "$(uname)" != "Linux" ]; then
        print_status "Skipping systemd service creation (not on Linux)"
        return 0
    fi
    
    print_status "Creating systemd service for Word MCP server..."
    
    # Create systemd service file
    cat > ~/.config/systemd/user/word-mcp-server.service << EOF
[Unit]
Description=Word MCP Server for DOCX to Notion Indexer
After=network.target

[Service]
Type=simple
ExecStart=$HOME/.mcp-servers/start-word-mcp.sh
Restart=always
RestartSec=10
User=$USER
WorkingDirectory=$HOME/.mcp-servers/Office-Word-MCP-Server

[Install]
WantedBy=default.target
EOF
    
    # Create systemd directory if it doesn't exist
    mkdir -p ~/.config/systemd/user
    
    print_success "Systemd service created: ~/.config/systemd/user/word-mcp-server.service"
    print_status "Enable with: systemctl --user enable word-mcp-server"
    print_status "Start with: systemctl --user start word-mcp-server"
}

# Test installation
test_installation() {
    print_status "Testing MCP server installation..."
    
    # Test Word MCP server
    if port_in_use 3000; then
        print_success "Word MCP server is running on port 3000"
    else
        print_warning "Word MCP server is not running"
        print_status "Start it with: ~/.mcp-servers/start-word-mcp.sh"
    fi
    
    # Test Notion MCP server
    if command_exists curl; then
        if curl -s --connect-timeout 5 https://mcp.notion.com/mcp >/dev/null; then
            print_success "Notion MCP server is accessible"
        else
            print_warning "Notion MCP server is not accessible"
        fi
    fi
}

# Main installation process
main() {
    echo
    print_status "Starting MCP server installation..."
    echo
    
    check_prerequisites
    echo
    
    install_word_mcp
    echo
    
    setup_notion_mcp
    echo
    
    create_startup_scripts
    echo
    
    create_systemd_service
    echo
    
    test_installation
    echo
    
    print_success "MCP server installation completed!"
    echo
    print_status "Next steps:"
    print_status "1. Set your NOTION_API_KEY environment variable"
    print_status "2. Start the Word MCP server: ~/.mcp-servers/start-word-mcp.sh"
    print_status "3. Run the setup script: python scripts/setup.py"
    print_status "4. Test your configuration: python scripts/setup.py --validate"
    echo
}

# Handle command line arguments
case "${1:-}" in
    --word-only)
        check_prerequisites
        install_word_mcp
        ;;
    --notion-only)
        setup_notion_mcp
        ;;
    --test)
        test_installation
        ;;
    --help|-h)
        echo "Usage: $0 [--word-only|--notion-only|--test|--help]"
        echo
        echo "Options:"
        echo "  --word-only    Install only Word MCP server"
        echo "  --notion-only  Setup only Notion MCP server"
        echo "  --test         Test existing installation"
        echo "  --help         Show this help message"
        exit 0
        ;;
    "")
        main
        ;;
    *)
        print_error "Unknown option: $1"
        echo "Use --help for usage information"
        exit 1
        ;;
esac