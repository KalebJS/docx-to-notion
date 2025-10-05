# Requirements Document

## Introduction

This feature enhances the DOCX to Notion migration pipeline by introducing an AI-powered markdown optimization step. Currently, the conversion from DOCX → Markdown → Notion blocks loses styling, formatting, and visual structure, making the resulting Notion documents harder to read than the originals. This feature will use multimodal AI (with both text and visual input) to intelligently reformat markdown for optimal Notion rendering while preserving the original document's intent and structure.

The AI will receive both the markdown-converted text and a PDF rendering of the original DOCX file, allowing it to understand the visual presentation and apply appropriate Notion-compatible formatting. This will use LangChain as the framework, OpenRouter as the model host, and Google's Gemini 2.5 Flash Preview model for processing.

## Requirements

### Requirement 1: AI Service Integration

**User Story:** As a developer, I want to integrate LangChain with OpenRouter and Gemini 2.5 Flash Preview, so that the system can process documents with multimodal AI capabilities.

#### Acceptance Criteria

1. WHEN the system initializes THEN it SHALL create a LangChain client configured with OpenRouter as the provider
2. WHEN configuring the client THEN it SHALL use the model identifier "google/gemini-2.5-flash-preview-09-2025"
3. WHEN the client is created THEN it SHALL accept an OpenRouter API key from configuration
4. IF the API key is missing or invalid THEN the system SHALL raise a configuration error with a clear message
5. WHEN making API calls THEN the system SHALL support multimodal input (text and images)

### Requirement 2: PDF Conversion Service

**User Story:** As a user, I want the system to automatically convert DOCX files to PDF format, so that the AI can visually interpret the original document layout.

#### Acceptance Criteria

1. WHEN a DOCX file is processed THEN the system SHALL convert it to PDF format before AI optimization
2. WHEN converting to PDF THEN the system SHALL preserve the original document's visual formatting, styling, and layout
3. IF the conversion fails THEN the system SHALL log the error and continue with text-only optimization
4. WHEN the PDF is created THEN it SHALL be stored temporarily and cleaned up after processing
5. WHEN multiple documents are processed THEN PDF conversions SHALL be handled efficiently without blocking

### Requirement 3: Markdown Optimization Pipeline

**User Story:** As a user, I want the AI to optimize markdown output using both text and visual context, so that the resulting Notion pages are more readable and better formatted.

#### Acceptance Criteria

1. WHEN a document is converted to markdown THEN the system SHALL pass both the markdown text and PDF visual to the AI
2. WHEN the AI processes the inputs THEN it SHALL return optimized markdown formatted for Notion
3. WHEN optimizing THEN the AI SHALL preserve the document's semantic structure and content
4. WHEN optimizing THEN the AI SHALL apply Notion-compatible formatting (headings, lists, callouts, tables, etc.)
5. WHEN optimizing THEN the AI SHALL improve readability while maintaining the original intent
6. IF the AI optimization fails THEN the system SHALL fall back to the original markdown conversion
7. WHEN optimization completes THEN the system SHALL return markdown ready for Notion block conversion

### Requirement 4: Configuration Management

**User Story:** As a user, I want to configure AI optimization settings, so that I can control API usage, enable/disable the feature, and customize behavior.

#### Acceptance Criteria

1. WHEN loading configuration THEN the system SHALL support an `openrouter_api_key` parameter
2. WHEN loading configuration THEN the system SHALL support an `enable_ai_optimization` boolean flag (default: false)
3. WHEN loading configuration THEN the system SHALL support an `ai_model` parameter with a default value
4. WHEN loading configuration THEN the system SHALL support an `ai_optimization_timeout` parameter (default: 30 seconds)
5. IF AI optimization is disabled THEN the system SHALL skip the optimization step entirely
6. WHEN configuration is invalid THEN the system SHALL provide clear error messages

### Requirement 5: Pipeline Integration

**User Story:** As a developer, I want the AI optimization step to integrate seamlessly into the existing migration pipeline, so that it works with both CLI and TUI modes without breaking existing functionality.

#### Acceptance Criteria

1. WHEN a document is processed THEN the AI optimization SHALL occur after DOCX→Markdown conversion and before Notion block creation
2. WHEN AI optimization is enabled THEN the pipeline SHALL use optimized markdown for Notion block conversion
3. WHEN AI optimization is disabled THEN the pipeline SHALL use the original markdown conversion
4. WHEN processing in TUI mode THEN progress callbacks SHALL report AI optimization status
5. WHEN processing in CLI mode THEN logs SHALL indicate when AI optimization is being performed
6. WHEN errors occur during optimization THEN the pipeline SHALL gracefully fall back to original markdown

### Requirement 6: Error Handling and Resilience

**User Story:** As a user, I want the system to handle AI service failures gracefully, so that document migration continues even when AI optimization encounters issues.

#### Acceptance Criteria

1. WHEN the AI service is unavailable THEN the system SHALL fall back to original markdown and log a warning
2. WHEN the AI service times out THEN the system SHALL fall back to original markdown after the configured timeout
3. WHEN the AI returns invalid output THEN the system SHALL validate and fall back to original markdown if needed
4. WHEN rate limits are hit THEN the system SHALL respect rate limiting and retry with exponential backoff
5. WHEN multiple documents fail optimization THEN the system SHALL continue processing remaining documents
6. WHEN errors occur THEN the system SHALL log detailed error information for debugging

### Requirement 7: Performance and Resource Management

**User Story:** As a user, I want AI optimization to be performant and resource-efficient, so that large migrations complete in reasonable time without excessive API costs.

#### Acceptance Criteria

1. WHEN processing documents THEN PDF conversions SHALL be cleaned up after use to avoid disk space issues
2. WHEN making API calls THEN the system SHALL respect rate limits to avoid service disruptions
3. WHEN processing large documents THEN the system SHALL handle them efficiently without memory issues
4. WHEN batch processing THEN the system SHALL process documents sequentially to manage API usage
5. WHEN optimization is complete THEN temporary files SHALL be removed automatically
