"""Configuration form widget for the TUI."""

from pathlib import Path
from typing import Optional

from textual.app import ComposeResult
from textual.containers import Container
from textual.message import Message
from textual.timer import Timer
from textual.widgets import Button, Input, Static
from textual.widget import Widget

from ...models.config import HierarchicalConfig
from ...utils.config_manager import ConfigManager


class ConfigForm(Widget):
    """Configuration form widget with validation.
    
    This widget provides an interactive form for collecting migration configuration
    parameters including API key, folder path, and Notion page ID. It supports
    loading existing configuration from environment variables and config files,
    real-time validation, and form submission.
    """
    
    class Submitted(Message):
        """Message emitted when form is submitted with valid data."""
        
        def __init__(self, config: HierarchicalConfig) -> None:
            """Initialize the Submitted message.
            
            Args:
                config: Validated HierarchicalConfig object
            """
            self.config = config
            super().__init__()
    
    def __init__(self, *args, **kwargs) -> None:
        """Initialize the ConfigForm widget."""
        super().__init__(*args, **kwargs)
        self._validation_timer: Optional[Timer] = None
    
    def compose(self) -> ComposeResult:
        """Compose form inputs and layout.
        
        Yields:
            Form widgets including inputs, labels, and buttons
        """
        with Container(id="config-form"):
            yield Static("Configuration", classes="form-title")
            yield Static("─" * 60, classes="separator")
            
            # API Key field
            yield Static("Notion API Key:", classes="field-label")
            yield Static(
                "Your Notion integration token (starts with 'ntn_')",
                classes="field-help"
            )
            yield Input(
                placeholder="Enter your Notion API key",
                password=True,
                id="api-key-input"
            )
            yield Static("", classes="error-message", id="api-key-error")
            
            # Folder path field
            yield Static("Source Folder:", classes="field-label")
            yield Static(
                "Absolute path to the folder containing DOCX files to migrate",
                classes="field-help"
            )
            yield Input(
                placeholder="/path/to/documents",
                id="folder-path-input"
            )
            yield Static("", classes="error-message", id="folder-path-error")
            
            # Page ID field
            yield Static("Root Page ID:", classes="field-label")
            yield Static(
                "32-character hexadecimal ID of the Notion page (from page URL)",
                classes="field-help"
            )
            yield Input(
                placeholder="32-character hexadecimal string",
                id="page-id-input"
            )
            yield Static("", classes="error-message", id="page-id-error")
            
            # Submit button
            yield Button("Start Migration", variant="primary", id="submit-button")
    
    def on_mount(self) -> None:
        """Initialize widget on mount.
        
        Loads existing configuration from environment variables and config files,
        then pre-populates the form fields.
        """
        self.load_existing_config()
    
    def load_existing_config(self) -> None:
        """Load configuration from environment variables and config files.
        
        Pre-populates input fields with loaded values. API key is masked if
        pre-populated for security.
        """
        try:
            # Create ConfigManager to load existing config
            config_manager = ConfigManager()
            
            # Try to load hierarchical config (may fail if required fields missing)
            try:
                config = config_manager.load_hierarchical_config()
                
                # Pre-populate API key (will be masked by password mode)
                if config.notion_token:
                    api_key_input = self.query_one("#api-key-input", Input)
                    api_key_input.value = config.notion_token
                
                # Pre-populate folder path
                if config.source_folder:
                    folder_input = self.query_one("#folder-path-input", Input)
                    folder_input.value = config.source_folder
                
                # Pre-populate page ID
                if config.root_page_id:
                    page_id_input = self.query_one("#page-id-input", Input)
                    page_id_input.value = config.root_page_id
                    
            except Exception:
                # If loading fails, just leave fields empty
                # This is expected when no config exists yet
                pass
                
        except Exception:
            # If ConfigManager initialization fails, continue with empty form
            pass
    
    def validate_form(self) -> tuple[bool, dict[str, str]]:
        """Validate all form fields.
        
        Validates that:
        - API key is not empty
        - Folder path exists and is a directory
        - Page ID format is valid (32-character hexadecimal)
        
        Returns:
            Tuple of (is_valid, errors) where errors is a dict mapping
            field IDs to error messages
        """
        errors: dict[str, str] = {}
        
        # Get input values
        api_key_input = self.query_one("#api-key-input", Input)
        folder_input = self.query_one("#folder-path-input", Input)
        page_id_input = self.query_one("#page-id-input", Input)
        
        api_key = api_key_input.value.strip()
        folder_path = folder_input.value.strip()
        page_id = page_id_input.value.strip()
        
        # Validate API key
        if not api_key:
            errors["api-key-error"] = "⚠ API key is required. Get it from notion.so/my-integrations"
        elif not api_key.startswith("ntn_"):
            errors["api-key-error"] = "⚠ API key should start with 'ntn_'"
        
        # Validate folder path
        if not folder_path:
            errors["folder-path-error"] = "⚠ Folder path is required"
        else:
            path = Path(folder_path)
            if not path.exists():
                errors["folder-path-error"] = "⚠ Folder does not exist. Check the path and try again"
            elif not path.is_dir():
                errors["folder-path-error"] = "⚠ Path must be a directory, not a file"
        
        # Validate page ID format
        if not page_id:
            errors["page-id-error"] = "⚠ Page ID is required"
        elif not HierarchicalConfig._is_valid_notion_page_id(page_id):
            errors["page-id-error"] = "⚠ Invalid format. Must be 32 hexadecimal characters (0-9, a-f)"
        
        is_valid = len(errors) == 0
        return is_valid, errors
    
    def on_input_changed(self, event: Input.Changed) -> None:
        """Handle input changes and trigger debounced validation.
        
        Args:
            event: Input.Changed event from any input field
        """
        # Cancel existing validation timer if any
        if self._validation_timer is not None:
            self._validation_timer.stop()
        
        # Set a new timer to validate after a short delay (debouncing)
        self._validation_timer = self.set_timer(0.5, self._perform_validation)
    
    def _perform_validation(self) -> None:
        """Perform validation and update error messages.
        
        This method is called after the debounce timer expires.
        Updates error message widgets and enables/disables the submit button.
        """
        is_valid, errors = self.validate_form()
        
        # Update error messages for each field
        error_fields = ["api-key-error", "folder-path-error", "page-id-error"]
        
        for field_id in error_fields:
            error_widget = self.query_one(f"#{field_id}", Static)
            if field_id in errors:
                error_widget.update(errors[field_id])
                error_widget.display = True
            else:
                error_widget.update("")
                error_widget.display = False
        
        # Enable/disable submit button based on validation
        submit_button = self.query_one("#submit-button", Button)
        submit_button.disabled = not is_valid
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle form submission when submit button is pressed.
        
        Args:
            event: Button.Pressed event from submit button
        """
        # Only handle our submit button
        if event.button.id != "submit-button":
            return
        
        # Run full validation
        is_valid, errors = self.validate_form()
        
        if not is_valid:
            # Display validation errors
            self._perform_validation()
            return
        
        # Get input values
        api_key_input = self.query_one("#api-key-input", Input)
        folder_input = self.query_one("#folder-path-input", Input)
        page_id_input = self.query_one("#page-id-input", Input)
        
        api_key = api_key_input.value.strip()
        folder_path = folder_input.value.strip()
        page_id = page_id_input.value.strip()
        
        # Create HierarchicalConfig from form values
        try:
            config = HierarchicalConfig(
                notion_token=api_key,
                root_page_id=page_id,
                source_folder=folder_path,
                preserve_root_title=True,  # Default value
                batch_size=10,  # Default value
                retry_limit=3,  # Default value
                image_upload_mode="notion",  # Default value
                external_storage_url=None,  # Default value
                log_level="INFO"  # Default value
            )
            
            # Validate the config
            config.validate()
            
            # Post Submitted message with config to parent app
            self.post_message(self.Submitted(config))
            
        except ValueError as e:
            # If validation fails, display error
            # This shouldn't happen if our form validation is correct,
            # but handle it just in case
            error_widget = self.query_one("#page-id-error", Static)
            error_widget.update(str(e))
            error_widget.display = True
