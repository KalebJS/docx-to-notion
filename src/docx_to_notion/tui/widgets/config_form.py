"""Configuration form widget for the TUI."""

from pathlib import Path
from typing import Optional

from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.message import Message
from textual.timer import Timer
from textual.widgets import Button, Checkbox, Input, Static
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
        with VerticalScroll(id="config-form"):
            yield Static("Configuration", classes="form-title")
            yield Static("─" * 60, classes="separator")
            
            # Required Settings Section
            yield Static("Required Settings", classes="section-title")
            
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
            
            yield Static("─" * 60, classes="separator")
            
            # Optional Settings Section
            yield Static("Optional Settings", classes="section-title")
            
            # Preserve root title checkbox
            yield Checkbox("Preserve existing root page title", id="preserve-title-checkbox", value=True)
            
            # Batch size field
            yield Static("Batch Size:", classes="field-label")
            yield Static("Number of files to process in each batch (1-50)", classes="field-help")
            yield Input(placeholder="10", id="batch-size-input")
            yield Static("", classes="error-message", id="batch-size-error")
            
            # Retry limit field
            yield Static("Retry Limit:", classes="field-label")
            yield Static("Maximum retry attempts for failed operations", classes="field-help")
            yield Input(placeholder="3", id="retry-limit-input")
            yield Static("", classes="error-message", id="retry-limit-error")
            
            # Log level field
            yield Static("Log Level:", classes="field-label")
            yield Static("Logging verbosity (DEBUG, INFO, WARNING, ERROR, CRITICAL)", classes="field-help")
            yield Input(placeholder="INFO", id="log-level-input")
            yield Static("", classes="error-message", id="log-level-error")
            
            yield Static("─" * 60, classes="separator")
            
            # AI Optimization Section
            yield Static("AI-Powered Markdown Optimization (Optional)", classes="section-title")
            yield Static(
                "⚠️  WARNING: Document content will be sent to OpenRouter/Google Gemini API",
                classes="warning-message"
            )
            
            # Enable AI optimization checkbox
            yield Checkbox("Enable AI-powered markdown optimization", id="enable-ai-checkbox", value=False)
            
            # OpenRouter API key field
            yield Static("OpenRouter API Key:", classes="field-label")
            yield Static("Required if AI optimization is enabled (get from openrouter.ai)", classes="field-help")
            yield Input(
                placeholder="sk-or-v1-...",
                password=True,
                id="openrouter-key-input"
            )
            yield Static("", classes="error-message", id="openrouter-key-error")
            
            # AI model field
            yield Static("AI Model:", classes="field-label")
            yield Static("Model identifier for optimization", classes="field-help")
            yield Input(
                placeholder="google/gemini-2.5-flash-preview-09-2025",
                id="ai-model-input"
            )
            yield Static("", classes="error-message", id="ai-model-error")
            
            # AI timeout field
            yield Static("AI Timeout (seconds):", classes="field-label")
            yield Static("Timeout for AI optimization requests", classes="field-help")
            yield Input(placeholder="30", id="ai-timeout-input")
            yield Static("", classes="error-message", id="ai-timeout-error")
            
            yield Static("─" * 60, classes="separator")
            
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
                
                # Pre-populate required fields
                if config.notion_token:
                    api_key_input = self.query_one("#api-key-input", Input)
                    api_key_input.value = config.notion_token
                
                if config.source_folder:
                    folder_input = self.query_one("#folder-path-input", Input)
                    folder_input.value = config.source_folder
                
                if config.root_page_id:
                    page_id_input = self.query_one("#page-id-input", Input)
                    page_id_input.value = config.root_page_id
                
                # Pre-populate optional fields
                preserve_checkbox = self.query_one("#preserve-title-checkbox", Checkbox)
                preserve_checkbox.value = config.preserve_root_title
                
                batch_input = self.query_one("#batch-size-input", Input)
                batch_input.value = str(config.batch_size)
                
                retry_input = self.query_one("#retry-limit-input", Input)
                retry_input.value = str(config.retry_limit)
                
                log_input = self.query_one("#log-level-input", Input)
                log_input.value = config.log_level
                
                # Pre-populate AI optimization fields
                ai_checkbox = self.query_one("#enable-ai-checkbox", Checkbox)
                ai_checkbox.value = config.enable_ai_optimization
                
                if config.openrouter_api_key:
                    openrouter_input = self.query_one("#openrouter-key-input", Input)
                    openrouter_input.value = config.openrouter_api_key
                
                ai_model_input = self.query_one("#ai-model-input", Input)
                ai_model_input.value = config.ai_model
                
                ai_timeout_input = self.query_one("#ai-timeout-input", Input)
                ai_timeout_input.value = str(config.ai_optimization_timeout)
                    
            except Exception:
                # If loading fails, just leave fields empty or with defaults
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
        - Optional fields have valid values
        - AI optimization settings are valid when enabled
        
        Returns:
            Tuple of (is_valid, errors) where errors is a dict mapping
            field IDs to error messages
        """
        errors: dict[str, str] = {}
        
        # Get required input values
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
        
        # Validate optional fields
        batch_input = self.query_one("#batch-size-input", Input)
        batch_value = batch_input.value.strip()
        if batch_value:
            try:
                batch_size = int(batch_value)
                if batch_size < 1 or batch_size > 50:
                    errors["batch-size-error"] = "⚠ Batch size must be between 1 and 50"
            except ValueError:
                errors["batch-size-error"] = "⚠ Batch size must be a number"
        
        retry_input = self.query_one("#retry-limit-input", Input)
        retry_value = retry_input.value.strip()
        if retry_value:
            try:
                retry_limit = int(retry_value)
                if retry_limit < 0:
                    errors["retry-limit-error"] = "⚠ Retry limit must be non-negative"
            except ValueError:
                errors["retry-limit-error"] = "⚠ Retry limit must be a number"
        
        log_input = self.query_one("#log-level-input", Input)
        log_value = log_input.value.strip().upper()
        if log_value:
            valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
            if log_value not in valid_levels:
                errors["log-level-error"] = f"⚠ Log level must be one of: {', '.join(valid_levels)}"
        
        # Validate AI optimization fields
        enable_ai_checkbox = self.query_one("#enable-ai-checkbox", Checkbox)
        if enable_ai_checkbox.value:
            openrouter_input = self.query_one("#openrouter-key-input", Input)
            openrouter_key = openrouter_input.value.strip()
            if not openrouter_key:
                errors["openrouter-key-error"] = "⚠ OpenRouter API key is required when AI optimization is enabled"
            elif not openrouter_key.startswith("sk-or-v1-"):
                errors["openrouter-key-error"] = "⚠ OpenRouter API key should start with 'sk-or-v1-'"
            
            ai_timeout_input = self.query_one("#ai-timeout-input", Input)
            ai_timeout_value = ai_timeout_input.value.strip()
            if ai_timeout_value:
                try:
                    timeout = int(ai_timeout_value)
                    if timeout <= 0:
                        errors["ai-timeout-error"] = "⚠ AI timeout must be positive"
                except ValueError:
                    errors["ai-timeout-error"] = "⚠ AI timeout must be a number"
        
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
    
    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        """Handle checkbox changes and trigger validation.
        
        Args:
            event: Checkbox.Changed event from any checkbox
        """
        # Trigger immediate validation when checkboxes change
        self._perform_validation()
    
    def _perform_validation(self) -> None:
        """Perform validation and update error messages.
        
        This method is called after the debounce timer expires.
        Updates error message widgets and enables/disables the submit button.
        """
        is_valid, errors = self.validate_form()
        
        # Update error messages for each field
        error_fields = [
            "api-key-error", "folder-path-error", "page-id-error",
            "batch-size-error", "retry-limit-error", "log-level-error",
            "openrouter-key-error", "ai-model-error", "ai-timeout-error"
        ]
        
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
        
        # Get required input values
        api_key_input = self.query_one("#api-key-input", Input)
        folder_input = self.query_one("#folder-path-input", Input)
        page_id_input = self.query_one("#page-id-input", Input)
        
        api_key = api_key_input.value.strip()
        folder_path = folder_input.value.strip()
        page_id = page_id_input.value.strip()
        
        # Get optional input values with defaults
        preserve_checkbox = self.query_one("#preserve-title-checkbox", Checkbox)
        preserve_root_title = preserve_checkbox.value
        
        batch_input = self.query_one("#batch-size-input", Input)
        batch_size = int(batch_input.value.strip()) if batch_input.value.strip() else 10
        
        retry_input = self.query_one("#retry-limit-input", Input)
        retry_limit = int(retry_input.value.strip()) if retry_input.value.strip() else 3
        
        log_input = self.query_one("#log-level-input", Input)
        log_level = log_input.value.strip().upper() if log_input.value.strip() else "INFO"
        
        # Get AI optimization values
        enable_ai_checkbox = self.query_one("#enable-ai-checkbox", Checkbox)
        enable_ai_optimization = enable_ai_checkbox.value
        
        openrouter_input = self.query_one("#openrouter-key-input", Input)
        openrouter_api_key = openrouter_input.value.strip() if openrouter_input.value.strip() else None
        
        ai_model_input = self.query_one("#ai-model-input", Input)
        ai_model = ai_model_input.value.strip() if ai_model_input.value.strip() else "google/gemini-2.5-flash-preview-09-2025"
        
        ai_timeout_input = self.query_one("#ai-timeout-input", Input)
        ai_optimization_timeout = int(ai_timeout_input.value.strip()) if ai_timeout_input.value.strip() else 30
        
        # Create HierarchicalConfig from form values
        try:
            config = HierarchicalConfig(
                notion_token=api_key,
                root_page_id=page_id,
                source_folder=folder_path,
                preserve_root_title=preserve_root_title,
                batch_size=batch_size,
                retry_limit=retry_limit,
                image_upload_mode="notion",  # Not exposed in TUI yet
                external_storage_url=None,  # Not exposed in TUI yet
                log_level=log_level,
                openrouter_api_key=openrouter_api_key,
                enable_ai_optimization=enable_ai_optimization,
                ai_model=ai_model,
                ai_optimization_timeout=ai_optimization_timeout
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
