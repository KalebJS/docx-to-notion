# Requirements Document

## Introduction

This feature adds an interactive Terminal User Interface (TUI) to the DOCX to Notion migration tool using the Textual framework. The TUI will provide a user-friendly alternative to the command-line interface, allowing users to configure and execute migrations through an interactive form-based interface. This addresses the need for a more accessible and guided user experience, particularly for users who prefer visual interfaces over command-line arguments.

## Requirements

### Requirement 1: API Key Input

**User Story:** As a user, I want to input my Notion API key through the TUI, so that I can authenticate without manually editing configuration files.

#### Acceptance Criteria

1. WHEN the TUI launches AND no API key is found in environment variables THEN the system SHALL display an input field for the Notion API key
2. WHEN the user enters an API key THEN the system SHALL mask the input characters for security
3. IF an API key exists in the environment variables THEN the system SHALL pre-populate the input field with a masked version
4. WHEN the user modifies the API key field THEN the system SHALL validate that the input is not empty before allowing migration to proceed

### Requirement 2: Folder Selection

**User Story:** As a user, I want to select the source folder containing DOCX files through a visual interface, so that I can easily navigate my file system without typing paths.

#### Acceptance Criteria

1. WHEN the TUI displays the folder selection interface THEN the system SHALL provide a browsable directory tree or path input field
2. WHEN the user selects a folder THEN the system SHALL validate that the path exists and is accessible
3. WHEN the user selects a folder THEN the system SHALL display the absolute path in the interface
4. IF the selected folder does not contain any DOCX files THEN the system SHALL display a warning message
5. WHEN the user changes the folder selection THEN the system SHALL update the configuration accordingly

### Requirement 3: Notion Page ID Input

**User Story:** As a user, I want to input the target Notion page ID through the TUI, so that I can specify where the migrated content should be created.

#### Acceptance Criteria

1. WHEN the TUI displays the configuration form THEN the system SHALL provide an input field for the Notion page ID
2. WHEN the user enters a page ID THEN the system SHALL validate the format (32-character hexadecimal or UUID format)
3. WHEN the user submits an invalid page ID format THEN the system SHALL display an error message with format requirements
4. WHEN the user provides a valid page ID THEN the system SHALL accept the input and enable the migration action

### Requirement 4: Migration Execution

**User Story:** As a user, I want to start the migration process from the TUI, so that I can execute the migration after configuring all required parameters.

#### Acceptance Criteria

1. WHEN all required fields are valid THEN the system SHALL enable a "Start Migration" button or action
2. WHEN the user initiates migration THEN the system SHALL display a progress indicator showing the migration status
3. WHEN migration is in progress THEN the system SHALL display real-time progress updates including files processed and errors encountered
4. WHEN migration completes THEN the system SHALL display a summary report with success/failure counts
5. IF any required field is invalid or empty THEN the system SHALL disable the migration action and display validation messages

### Requirement 5: TUI Launch Mode

**User Story:** As a user, I want to launch the TUI as an alternative to the CLI, so that I can choose my preferred interaction method.

#### Acceptance Criteria

1. WHEN the user runs the application with a TUI flag or command THEN the system SHALL launch the Textual interface instead of the CLI
2. WHEN the TUI launches THEN the system SHALL display all configuration options in a single, organized view
3. WHEN the user exits the TUI THEN the system SHALL cleanly terminate without leaving the terminal in an invalid state
4. IF the TUI encounters an initialization error THEN the system SHALL display an error message and fall back to CLI mode

### Requirement 6: Configuration Persistence

**User Story:** As a user, I want the TUI to respect existing configuration files, so that I don't have to re-enter settings that are already configured.

#### Acceptance Criteria

1. WHEN the TUI launches THEN the system SHALL load existing configuration from environment variables and config.json
2. WHEN configuration values exist THEN the system SHALL pre-populate the corresponding input fields
3. WHEN the user modifies configuration in the TUI THEN the system SHALL use the updated values for the current migration session
4. WHEN the TUI session ends THEN the system SHALL NOT persist changes to configuration files unless explicitly requested

### Requirement 7: Error Display and Handling

**User Story:** As a user, I want to see clear error messages in the TUI, so that I can understand and resolve issues during configuration or migration.

#### Acceptance Criteria

1. WHEN a validation error occurs THEN the system SHALL display the error message near the relevant input field
2. WHEN a migration error occurs THEN the system SHALL display the error in a dedicated error log section
3. WHEN multiple errors occur THEN the system SHALL display all errors in a scrollable list
4. WHEN the user corrects an error THEN the system SHALL clear the corresponding error message
5. IF a critical error occurs THEN the system SHALL provide an option to view detailed logs or exit the TUI

### Requirement 8: Responsive Layout

**User Story:** As a user, I want the TUI to adapt to my terminal size, so that I can use it effectively regardless of my terminal dimensions.

#### Acceptance Criteria

1. WHEN the terminal is resized THEN the system SHALL adjust the layout to fit the available space
2. WHEN the terminal is too small to display all content THEN the system SHALL provide scrolling capabilities
3. WHEN the TUI renders THEN the system SHALL use a minimum terminal size of 80x24 characters
4. IF the terminal is smaller than the minimum size THEN the system SHALL display a message requesting a larger terminal
