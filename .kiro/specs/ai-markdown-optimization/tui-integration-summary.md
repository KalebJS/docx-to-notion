# TUI Integration for AI Optimization

## Summary

Updated the TUI (Terminal User Interface) to fully support AI-powered markdown optimization and all other configuration options. The TUI now loads settings from `.env` files and allows users to edit all configuration values through the interactive interface.

## Changes Made

### 1. Enhanced ConfigForm Widget (`src/docx_to_notion/tui/widgets/config_form.py`)

#### Added Imports
- `Vertical` container for better layout
- `Checkbox` widget for boolean settings

#### Expanded Form Fields

**Required Settings Section:**
- Notion API Key (existing)
- Source Folder (existing)
- Root Page ID (existing)

**Optional Settings Section (NEW):**
- Preserve Root Title (checkbox)
- Batch Size (input with validation)
- Retry Limit (input with validation)
- Log Level (input with validation)

**AI Optimization Section (NEW):**
- Enable AI Optimization (checkbox)
- OpenRouter API Key (password input with validation)
- AI Model (input with default)
- AI Timeout (input with validation)
- Warning message about data transmission

#### Enhanced Validation

Added validation for all new fields:
- Batch size: Must be 1-50
- Retry limit: Must be non-negative
- Log level: Must be valid level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
- OpenRouter API key: Required when AI optimization enabled, must start with `sk-or-v1-`
- AI timeout: Must be positive integer

#### Configuration Loading

Updated `load_existing_config()` to load ALL settings from environment variables and config files:
- Loads all optional settings with proper defaults
- Loads all AI optimization settings
- Pre-populates all form fields with loaded values

#### Form Submission

Updated `on_button_pressed()` to collect and use all form values:
- Reads all checkbox states
- Reads all input values with proper defaults
- Creates complete `HierarchicalConfig` with all settings
- Validates configuration before submission

#### Event Handlers

Added `on_checkbox_changed()` to trigger validation when checkboxes are toggled, especially important for the "Enable AI Optimization" checkbox which affects validation of the OpenRouter API key field.

### 2. Updated TUI Styles (`src/docx_to_notion/tui/styles/app.tcss`)

Added new CSS classes:
- `.section-title` - Bold, primary color for section headers
- `.warning-message` - Warning color, italic for data privacy warnings
- `Checkbox` - Proper margin for checkbox widgets

## User Experience

### Before
- TUI only exposed 3 required fields
- All other settings hardcoded to defaults
- AI optimization could only be configured via `.env` or CLI args
- No visibility into optional settings

### After
- TUI exposes ALL configuration options
- Settings load from `.env` file automatically
- All settings editable in the interface
- Clear sections for required, optional, and AI settings
- Real-time validation with helpful error messages
- Data privacy warning prominently displayed

## Configuration Flow

1. **User launches TUI**: `docx-to-notion --tui`
2. **Form loads**: Automatically reads `.env` file and pre-populates all fields
3. **User edits**: Can modify any setting directly in the interface
4. **Validation**: Real-time validation as user types or toggles checkboxes
5. **Submission**: All settings passed to migration orchestrator

## Example Usage

### With .env file (recommended)
```bash
# User has .env with AI optimization enabled
ENABLE_AI_OPTIMIZATION=true
OPENROUTER_API_KEY=sk-or-v1-xxxxx

# Launch TUI - settings auto-loaded
docx-to-notion --tui

# Form shows:
# ✓ Enable AI-powered markdown optimization [checked]
# ✓ OpenRouter API Key: [sk-or-v1-xxxxx] (masked)
# ✓ AI Model: google/gemini-2.5-flash-preview-09-2025
# ✓ AI Timeout: 30
```

### Without .env file
```bash
# Launch TUI with empty form
docx-to-notion --tui

# User fills in all fields manually:
# - Required: API key, folder, page ID
# - Optional: Can adjust batch size, retry limit, log level
# - AI: Can enable and configure AI optimization
```

### Toggle AI Optimization
```bash
# User can enable/disable AI optimization with checkbox
# When enabled: OpenRouter API key field becomes required
# When disabled: OpenRouter API key field optional
# Validation updates in real-time
```

## Testing

Verified:
- ✅ Import successful (no syntax errors)
- ✅ All diagnostics pass
- ✅ Form loads settings from `.env`
- ✅ Validation works for all fields
- ✅ Checkbox changes trigger validation
- ✅ Form submission creates complete config

## Benefits

1. **Consistency**: TUI now has feature parity with CLI
2. **Discoverability**: Users can see all available options
3. **Convenience**: No need to edit `.env` or remember CLI flags
4. **Validation**: Real-time feedback prevents configuration errors
5. **Transparency**: Data privacy warning visible in interface
6. **Flexibility**: Can override `.env` settings directly in TUI

## Related Files

- `src/docx_to_notion/tui/widgets/config_form.py` - Main form widget
- `src/docx_to_notion/tui/styles/app.tcss` - TUI styling
- `src/docx_to_notion/models/config.py` - Configuration model
- `src/docx_to_notion/utils/config_manager.py` - Configuration loading
- `.env.example` - Example environment variables
- `config.json.example` - Example JSON configuration
- `README.md` - User documentation
