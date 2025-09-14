#!/usr/bin/env python3
"""
Setup script for DOCX to Notion Indexer

This script helps users set up the application by:
- Validating environment variables
- Creating configuration files
- Setting up MCP servers
- Verifying dependencies
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path
from typing import List, Optional

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config.env_validator import EnvironmentValidator, ValidationLevel
from config.config_manager import ConfigurationManager


class SetupError(Exception):
    """Raised when setup fails."""
    pass


class ApplicationSetup:
    """Handles application setup and configuration."""
    
    def __init__(self):
        """Initialize setup manager."""
        self.project_root = Path(__file__).parent.parent
        self.config_dir = self.project_root / "config"
        self.scripts_dir = self.project_root / "scripts"
        
    def run_setup(self, interactive: bool = True) -> None:
        """
        Run the complete setup process.
        
        Args:
            interactive: Whether to prompt user for input
        """
        print("🚀 DOCX to Notion Indexer Setup")
        print("=" * 50)
        
        try:
            # Step 1: Check dependencies
            self._check_dependencies()
            
            # Step 2: Validate environment
            self._validate_environment(interactive)
            
            # Step 3: Create configuration files
            self._setup_configuration(interactive)
            
            # Step 4: Setup MCP servers
            self._setup_mcp_servers(interactive)
            
            # Step 5: Test configuration
            self._test_configuration()
            
            print("\n✅ Setup completed successfully!")
            print("\nNext steps:")
            print("1. Review your configuration files")
            print("2. Start the MCP servers if needed")
            print("3. Run the indexer with: python main.py <input_path> <notion_page_id>")
            
        except SetupError as e:
            print(f"\n❌ Setup failed: {e}")
            sys.exit(1)
        except KeyboardInterrupt:
            print("\n\n⚠️ Setup cancelled by user")
            sys.exit(1)
    
    def _check_dependencies(self) -> None:
        """Check that required dependencies are installed."""
        print("\n📦 Checking dependencies...")
        
        required_packages = [
            "langchain_mcp_adapters",
            "click",
            "sqlalchemy",
            "aiosqlite",
            "langchain",
            "httpx",
            "requests",
            "yaml"
        ]
        
        missing_packages = []
        
        for package in required_packages:
            try:
                __import__(package.replace("-", "_"))
                print(f"  ✅ {package}")
            except ImportError:
                print(f"  ❌ {package}")
                missing_packages.append(package)
        
        if missing_packages:
            print(f"\n❌ Missing packages: {', '.join(missing_packages)}")
            print("Install them with: uv add " + " ".join(missing_packages))
            raise SetupError("Missing required dependencies")
        
        print("✅ All dependencies are installed")
    
    def _validate_environment(self, interactive: bool) -> None:
        """Validate environment variables."""
        print("\n🔍 Validating environment variables...")
        
        validator = EnvironmentValidator()
        results = validator.validate_all()
        
        if not results:
            print("✅ All environment variables are valid")
            return
        
        # Show validation results
        validator.print_validation_report()
        
        errors = validator.get_errors()
        if errors:
            if interactive:
                print("\n❌ Environment validation failed")
                create_env = input("Would you like to create a .env template? (y/n): ").lower().startswith('y')
                
                if create_env:
                    env_file = self.project_root / ".env"
                    validator.create_env_template_file(str(env_file))
                    print(f"\n📝 Template created at {env_file}")
                    print("Please edit this file with your actual values and run setup again.")
                
                raise SetupError("Environment validation failed")
            else:
                raise SetupError("Environment validation failed - check required variables")
    
    def _setup_configuration(self, interactive: bool) -> None:
        """Set up configuration files."""
        print("\n⚙️ Setting up configuration...")
        
        config_file = self.project_root / "config.yaml"
        
        if config_file.exists():
            print(f"✅ Configuration file already exists: {config_file}")
            if interactive:
                overwrite = input("Would you like to overwrite it? (y/n): ").lower().startswith('y')
                if not overwrite:
                    return
        
        # Copy template
        template_file = self.config_dir / "config.template.yaml"
        if template_file.exists():
            shutil.copy2(template_file, config_file)
            print(f"✅ Configuration file created: {config_file}")
        else:
            # Create from code
            config_manager = ConfigurationManager()
            config_manager.create_template_config(config_file)
            print(f"✅ Configuration file created: {config_file}")
        
        # Test loading the configuration
        try:
            config_manager = ConfigurationManager(config_file)
            config_manager.load_configuration()
            print("✅ Configuration file is valid")
        except Exception as e:
            print(f"⚠️ Configuration file has issues: {e}")
    
    def _setup_mcp_servers(self, interactive: bool) -> None:
        """Set up MCP servers."""
        print("\n🔌 Setting up MCP servers...")
        
        # Check if UV is installed (for MCP server management)
        if not self._check_command("uv"):
            print("⚠️ UV not found - MCP server auto-setup not available")
            print("Please install UV: https://docs.astral.sh/uv/getting-started/installation/")
            if not interactive:
                return
            
            manual_setup = input("Would you like to continue with manual MCP server setup? (y/n): ").lower().startswith('y')
            if not manual_setup:
                return
        
        # Word MCP Server setup
        self._setup_word_mcp_server(interactive)
        
        # Notion MCP Server info
        self._setup_notion_mcp_server(interactive)
    
    def _setup_word_mcp_server(self, interactive: bool) -> None:
        """Set up Word MCP server."""
        print("\n📄 Word MCP Server Setup:")
        
        # Check if server is already running
        if self._test_url("http://localhost:3000/mcp/"):
            print("✅ Word MCP server is already running on localhost:3000")
            return
        
        print("The Word MCP server needs to be running locally.")
        print("Options:")
        print("1. Use existing Office-Word-MCP-Server installation")
        print("2. Install and run with UV (if available)")
        print("3. Manual setup")
        
        if not interactive:
            print("ℹ️ Non-interactive mode - skipping Word MCP server setup")
            print("Please ensure Word MCP server is running on http://localhost:3000/mcp/")
            return
        
        choice = input("Choose option (1-3): ").strip()
        
        if choice == "1":
            print("Please start your existing Word MCP server on port 3000")
        elif choice == "2" and self._check_command("uv"):
            self._install_word_mcp_with_uv()
        else:
            print("Manual setup instructions:")
            print("1. Clone: git clone https://github.com/microsoft/Office-Word-MCP-Server")
            print("2. Install dependencies: pip install -r requirements.txt")
            print("3. Run: python word_mcp_server.py --port 3000")
    
    def _setup_notion_mcp_server(self, interactive: bool) -> None:
        """Set up Notion MCP server."""
        print("\n📝 Notion MCP Server Setup:")
        
        notion_api_key = os.getenv('NOTION_API_KEY')
        if not notion_api_key:
            print("❌ NOTION_API_KEY not set - Notion MCP server cannot be tested")
            return
        
        # Test official Notion MCP server
        if self._test_url("https://mcp.notion.com/mcp"):
            print("✅ Notion MCP server is accessible")
        else:
            print("⚠️ Cannot reach Notion MCP server - check your internet connection")
        
        print("ℹ️ Using official Notion MCP server at https://mcp.notion.com/mcp")
        print("No additional setup required for Notion MCP server")
    
    def _install_word_mcp_with_uv(self) -> None:
        """Install Word MCP server using UV."""
        print("Installing Word MCP server with UV...")
        
        try:
            # This is a placeholder - actual package name may differ
            result = subprocess.run([
                "uv", "tool", "install", "office-word-mcp-server"
            ], capture_output=True, text=True, timeout=60)
            
            if result.returncode == 0:
                print("✅ Word MCP server installed with UV")
                print("Start it with: uvx office-word-mcp-server --port 3000")
            else:
                print(f"❌ Failed to install Word MCP server: {result.stderr}")
                print("Please install manually")
        
        except subprocess.TimeoutExpired:
            print("❌ Installation timed out")
        except Exception as e:
            print(f"❌ Installation failed: {e}")
    
    def _test_configuration(self) -> None:
        """Test the complete configuration."""
        print("\n🧪 Testing configuration...")
        
        try:
            # Test configuration loading
            config_file = self.project_root / "config.yaml"
            if config_file.exists():
                config_manager = ConfigurationManager(config_file)
                config = config_manager.load_configuration()
                print("✅ Configuration loads successfully")
                
                # Test MCP server configs
                mcp_config = config_manager.get_mcp_server_config_dict()
                print(f"✅ MCP server configuration ready ({len(mcp_config)} servers)")
            else:
                print("⚠️ No configuration file found")
        
        except Exception as e:
            print(f"❌ Configuration test failed: {e}")
    
    def _check_command(self, command: str) -> bool:
        """Check if a command is available."""
        return shutil.which(command) is not None
    
    def _test_url(self, url: str) -> bool:
        """Test if a URL is accessible."""
        try:
            import requests
            response = requests.get(url, timeout=5)
            return response.status_code < 400
        except Exception:
            return False


def main():
    """Main setup function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Setup DOCX to Notion Indexer")
    parser.add_argument(
        "--non-interactive", 
        action="store_true",
        help="Run setup without user prompts"
    )
    parser.add_argument(
        "--env-template",
        action="store_true", 
        help="Create environment template file only"
    )
    parser.add_argument(
        "--config-template",
        action="store_true",
        help="Create configuration template file only"
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate environment and configuration only"
    )
    
    args = parser.parse_args()
    
    setup = ApplicationSetup()
    
    if args.env_template:
        validator = EnvironmentValidator()
        validator.create_env_template_file()
        return
    
    if args.config_template:
        config_manager = ConfigurationManager()
        config_manager.create_template_config("config.yaml")
        print("✅ Configuration template created: config.yaml")
        return
    
    if args.validate:
        # Validate environment
        validator = EnvironmentValidator()
        results = validator.validate_all()
        validator.print_validation_report()
        
        # Validate configuration if it exists
        config_file = Path("config.yaml")
        if config_file.exists():
            try:
                config_manager = ConfigurationManager(config_file)
                config_manager.load_configuration()
                print("✅ Configuration is valid")
            except Exception as e:
                print(f"❌ Configuration error: {e}")
                sys.exit(1)
        
        sys.exit(0 if not validator.has_errors() else 1)
    
    # Run full setup
    setup.run_setup(interactive=not args.non_interactive)


if __name__ == "__main__":
    main()