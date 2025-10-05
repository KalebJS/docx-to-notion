# Design Document: AI-Powered Markdown Optimization

## Overview

This feature introduces an AI-powered optimization layer between DOCX-to-Markdown conversion and Notion block transformation. The system will use multimodal AI (Google Gemini 2.5 Flash Preview via OpenRouter) to analyze both the converted markdown text and a PDF rendering of the original DOCX file, producing optimized markdown that better preserves the original document's visual structure and formatting when rendered in Notion.

The design follows the existing service-oriented architecture with clear separation of concerns, dependency injection, and optional callback support for progress tracking in both CLI and TUI modes.

## Architecture

### High-Level Flow

```
DOCX File
    ↓
[DocxToMarkdownConverter] → Raw Markdown
    ↓
[DocxToPdfConverter] → PDF (visual reference)
    ↓
[AiMarkdownOptimizer] → Optimized Markdown (using both inputs)
    ↓
[MarkdownToNotionTransformer] → Notion Blocks
    ↓
Notion API
```

### Integration Point

The AI optimization step will be inserted into the existing pipeline within `HierarchicalMigrationOrchestrator` after DOCX conversion but before Notion block transformation. This maintains backward compatibility - when AI optimization is disabled, the pipeline behaves exactly as before.

### Service Architecture

The feature introduces three new services following the existing patterns:

1. **DocxToPdfConverter**: Converts DOCX files to PDF format for visual analysis
2. **AiMarkdownOptimizer**: Orchestrates AI optimization using LangChain and OpenRouter
3. **LangChainClient**: Manages LangChain/OpenRouter API interactions

Configuration is extended via `HierarchicalConfig` with new optional fields.

## Components and Interfaces

### 1. DocxToPdfConverter Service

**Purpose**: Convert DOCX files to PDF format for visual analysis by AI

**Location**: `src/docx_to_notion/services/docx_to_pdf_converter.py`

**Dependencies**:
- `docx2pdf` library (cross-platform DOCX to PDF conversion)
- Python `tempfile` module for temporary file management
- Logging

**Interface**:
```python
class DocxToPdfConverter:
    def __init__(self):
        """Initialize the DOCX to PDF converter."""
        
    def convert(self, docx_path: str) -> str | None:
        """Convert DOCX file to PDF.
        
        Args:
            docx_path: Path to the DOCX file
            
        Returns:
            Path to temporary PDF file, or None if conversion fails
        """
        
    def cleanup(self, pdf_path: str) -> None:
        """Remove temporary PDF file.
        
        Args:
            pdf_path: Path to PDF file to remove
        """
```

**Implementation Notes**:
- Uses `docx2pdf` library which works cross-platform (Windows, macOS, Linux)
- Creates temporary PDF files in system temp directory
- Returns None on failure (allows graceful fallback)
- Cleanup is explicit to avoid resource leaks
- Logs all operations for debugging

### 2. LangChainClient Service

**Purpose**: Manage LangChain and OpenRouter API interactions

**Location**: `src/docx_to_notion/services/langchain_client.py`

**Dependencies**:
- `langchain-openai` package for OpenRouter integration
- `langchain-core` for message types
- Base64 encoding for image data
- Logging

**Interface**:
```python
class LangChainClient:
    def __init__(
        self,
        api_key: str,
        model: str = "google/gemini-2.5-flash-preview-09-2025",
        timeout: int = 30
    ):
        """Initialize LangChain client with OpenRouter.
        
        Args:
            api_key: OpenRouter API key
            model: Model identifier (default: Gemini 2.5 Flash Preview)
            timeout: Request timeout in seconds
            
        Raises:
            ValueError: If API key is missing or invalid
        """
        
    def optimize_markdown(
        self,
        markdown_content: str,
        pdf_path: str
    ) -> str:
        """Optimize markdown using multimodal AI analysis.
        
        Args:
            markdown_content: Raw markdown from DOCX conversion
            pdf_path: Path to PDF rendering of original DOCX
            
        Returns:
            Optimized markdown formatted for Notion
            
        Raises:
            TimeoutError: If request exceeds timeout
            Exception: For other API errors
        """
```

**Implementation Notes**:
- Uses `ChatOpenAI` from `langchain-openai` with `base_url="https://openrouter.ai/api/v1"`
- Constructs multimodal messages with text and image content
- PDF is read as bytes and base64-encoded for API transmission
- System prompt instructs AI to optimize for Notion rendering
- Handles rate limiting with exponential backoff
- Validates API responses before returning

**System Prompt Design**:
```
You are a document formatting expert specializing in Notion. You will receive:
1. Markdown text converted from a DOCX file
2. A PDF image showing the original document's visual appearance

Your task is to optimize the markdown for Notion rendering while preserving the document's intent and structure. Focus on:
- Using appropriate Notion heading levels (# ## ###)
- Converting visual emphasis to markdown formatting (bold, italic, code)
- Structuring lists and nested content properly
- Adding callouts for important information
- Formatting tables for readability
- Preserving semantic meaning over exact visual replication

Return ONLY the optimized markdown, no explanations or commentary.
```

### 3. AiMarkdownOptimizer Service

**Purpose**: Orchestrate the AI optimization process with error handling and fallback

**Location**: `src/docx_to_notion/services/ai_markdown_optimizer.py`

**Dependencies**:
- `DocxToPdfConverter`
- `LangChainClient`
- Logging

**Interface**:
```python
class AiMarkdownOptimizer:
    def __init__(
        self,
        langchain_client: LangChainClient,
        pdf_converter: DocxToPdfConverter,
        enabled: bool = True
    ):
        """Initialize AI markdown optimizer.
        
        Args:
            langchain_client: LangChain client for API calls
            pdf_converter: DOCX to PDF converter
            enabled: Whether optimization is enabled
        """
        
    def optimize(
        self,
        markdown_content: str,
        docx_path: str,
        progress_callback: Callable[[str], None] | None = None
    ) -> str:
        """Optimize markdown using AI analysis.
        
        Args:
            markdown_content: Raw markdown from DOCX conversion
            docx_path: Path to original DOCX file
            progress_callback: Optional callback for progress updates
            
        Returns:
            Optimized markdown (or original if optimization fails/disabled)
        """
```

**Implementation Notes**:
- Coordinates PDF conversion and AI optimization
- Implements graceful fallback to original markdown on any failure
- Cleans up temporary PDF files in all code paths (try/finally)
- Calls progress callbacks for TUI integration
- Logs all steps and errors for debugging
- Returns original markdown if optimization is disabled

**Error Handling Strategy**:
1. PDF conversion fails → Skip AI, return original markdown
2. AI API fails → Return original markdown
3. AI returns invalid markdown → Validate and return original if invalid
4. Timeout → Return original markdown
5. Any exception → Log error, return original markdown

This ensures the migration never fails due to AI optimization issues.

### 4. Configuration Extension

**Location**: `src/docx_to_notion/models/config.py`

**New Fields in HierarchicalConfig**:
```python
@dataclass
class HierarchicalConfig:
    # ... existing fields ...
    
    # AI Optimization fields
    openrouter_api_key: str | None = None
    enable_ai_optimization: bool = False
    ai_model: str = "google/gemini-2.5-flash-preview-09-2025"
    ai_optimization_timeout: int = 30
```

**Validation Rules**:
- If `enable_ai_optimization` is True, `openrouter_api_key` must be provided
- `ai_optimization_timeout` must be positive
- `ai_model` must be a non-empty string

**Configuration Sources** (priority order):
1. CLI arguments: `--enable-ai-optimization`, `--openrouter-api-key`
2. Environment variables: `OPENROUTER_API_KEY`, `ENABLE_AI_OPTIMIZATION`
3. JSON config file: `openrouter_api_key`, `enable_ai_optimization`

## Data Models

### No New Data Models Required

The feature uses existing models:
- `ConversionResult` (from `models/conversion.py`) - already contains markdown content
- `HierarchicalConfig` (extended as shown above)

Temporary data (PDF paths) are managed as strings within service methods.

## Error Handling

### Error Categories and Responses

1. **Configuration Errors** (startup)
   - Missing API key when optimization enabled → Raise `ValueError` with clear message
   - Invalid timeout value → Raise `ValueError`
   - Action: Fail fast during config validation

2. **PDF Conversion Errors** (runtime)
   - DOCX to PDF conversion fails → Log warning, skip AI optimization
   - PDF file unreadable → Log warning, skip AI optimization
   - Action: Continue with original markdown

3. **AI API Errors** (runtime)
   - Network timeout → Log warning, return original markdown
   - Rate limit exceeded → Log warning with retry suggestion, return original markdown
   - Invalid API key → Log error, return original markdown
   - API returns error → Log error with details, return original markdown
   - Action: Always fall back to original markdown

4. **Response Validation Errors** (runtime)
   - AI returns non-markdown content → Log warning, return original markdown
   - AI returns empty response → Log warning, return original markdown
   - Action: Validate before using AI output

### Logging Strategy

- **DEBUG**: Detailed API requests/responses, PDF paths, optimization steps
- **INFO**: Optimization enabled/disabled, successful optimizations, fallback events
- **WARNING**: PDF conversion failures, AI API issues, validation failures
- **ERROR**: Configuration errors, unexpected exceptions

### Graceful Degradation

The system is designed to never fail a migration due to AI optimization:
- Optimization is opt-in (disabled by default)
- All failures result in using original markdown
- Progress continues regardless of optimization success
- Users see warnings in logs but migration completes

## Testing Strategy

### Unit Tests

**Test File**: `tests/test_ai_markdown_optimization.py`

**DocxToPdfConverter Tests**:
- Test successful DOCX to PDF conversion
- Test handling of missing DOCX file
- Test handling of corrupted DOCX file
- Test cleanup of temporary PDF files
- Test cross-platform compatibility

**LangChainClient Tests**:
- Test client initialization with valid API key
- Test client initialization with missing API key (should raise ValueError)
- Test successful markdown optimization with mocked API
- Test timeout handling
- Test rate limit handling
- Test invalid API response handling
- Test multimodal message construction

**AiMarkdownOptimizer Tests**:
- Test optimization when enabled with successful AI response
- Test optimization when disabled (should return original)
- Test fallback when PDF conversion fails
- Test fallback when AI API fails
- Test fallback when AI returns invalid markdown
- Test progress callback invocation
- Test PDF cleanup in all code paths (success and failure)

**Configuration Tests**:
- Test validation with AI optimization enabled and valid API key
- Test validation failure when optimization enabled but API key missing
- Test validation with invalid timeout values
- Test loading from environment variables
- Test loading from JSON config file

### Integration Tests

**Test File**: `tests/test_ai_optimization_integration.py`

**End-to-End Tests**:
- Test full pipeline with AI optimization enabled (mocked API)
- Test full pipeline with AI optimization disabled
- Test pipeline continues when AI optimization fails
- Test TUI progress callbacks during optimization
- Test CLI logging during optimization

### Manual Testing Checklist

- [ ] Test with real OpenRouter API key and Gemini model
- [ ] Verify PDF conversion works on macOS, Linux, Windows
- [ ] Verify optimized markdown renders better in Notion than original
- [ ] Test with various document types (simple, complex, tables, images)
- [ ] Verify graceful fallback when API key is invalid
- [ ] Verify graceful fallback when network is unavailable
- [ ] Test TUI shows optimization progress
- [ ] Test CLI logs optimization status
- [ ] Verify temporary PDF files are cleaned up
- [ ] Test with large documents (performance)

## Performance Considerations

### Optimization Impact

**Additional Time Per Document**:
- PDF conversion: ~1-2 seconds per document
- AI API call: ~3-10 seconds per document (depends on document size)
- Total overhead: ~4-12 seconds per document

**Mitigation Strategies**:
- Process documents sequentially (no parallel AI calls to avoid rate limits)
- Use fast model (Gemini 2.5 Flash Preview is optimized for speed)
- Implement timeout to prevent hanging (default 30 seconds)
- Make optimization opt-in (disabled by default)

### Resource Management

**Disk Space**:
- Temporary PDF files created during processing
- Cleanup after each document (not at end of batch)
- Typical PDF size: 100KB - 5MB per document

**Memory**:
- PDF loaded into memory for base64 encoding
- Markdown content held in memory
- No significant memory overhead beyond existing pipeline

**API Costs**:
- Gemini 2.5 Flash Preview pricing (via OpenRouter):
  - Input: ~$0.075 per 1M tokens
  - Output: ~$0.30 per 1M tokens
- Typical document: 1,000-5,000 tokens input, 1,000-5,000 tokens output
- Estimated cost: $0.001-$0.005 per document

## Dependencies

### New Python Packages

Add to `pyproject.toml`:

```toml
dependencies = [
    # ... existing dependencies ...
    "langchain-openai>=0.2.0",
    "langchain-core>=0.3.0",
    "docx2pdf>=0.1.8",
]
```

**Package Justifications**:
- `langchain-openai`: Provides OpenRouter integration with multimodal support
- `langchain-core`: Core LangChain types and abstractions
- `docx2pdf`: Cross-platform DOCX to PDF conversion

### Platform Requirements

- **Python**: 3.13+ (existing requirement)
- **LibreOffice** (optional, improves `docx2pdf` reliability):
  - macOS: `brew install libreoffice`
  - Linux: `apt-get install libreoffice` or `yum install libreoffice`
  - Windows: Included with `docx2pdf`

## Migration Path

### Backward Compatibility

- Feature is opt-in (disabled by default)
- Existing configurations work without changes
- No breaking changes to existing services
- Pipeline behavior unchanged when optimization disabled

### Rollout Strategy

1. **Phase 1**: Implement services with comprehensive tests
2. **Phase 2**: Integrate into pipeline with feature flag
3. **Phase 3**: Document configuration and usage
4. **Phase 4**: Test with real API and various documents
5. **Phase 5**: Enable for users who opt-in

### Configuration Migration

No migration needed - new optional fields with sensible defaults.

Users who want to enable the feature:
1. Obtain OpenRouter API key
2. Set `OPENROUTER_API_KEY` environment variable or add to config
3. Set `ENABLE_AI_OPTIMIZATION=true` or add `--enable-ai-optimization` flag

## Security Considerations

### API Key Management

- API keys stored in environment variables (not in code)
- Config validation ensures keys are not logged
- Keys passed to services via dependency injection
- No API keys in error messages or logs

### Data Privacy

- Documents sent to OpenRouter/Google Gemini API
- Users should review OpenRouter and Google's data policies
- Consider adding warning in documentation about data transmission
- No document content stored by our application beyond normal processing

### Input Validation

- Validate markdown content before sending to API
- Validate API responses before using
- Sanitize file paths to prevent directory traversal
- Limit document size to prevent excessive API costs

## Monitoring and Observability

### Metrics to Track

- Number of documents optimized successfully
- Number of optimization failures (by error type)
- Average optimization time per document
- API timeout occurrences
- Fallback usage rate

### Logging Points

- Optimization enabled/disabled status (INFO)
- Each document optimization start (INFO)
- PDF conversion success/failure (INFO/WARNING)
- AI API call success/failure (INFO/WARNING)
- Fallback to original markdown (WARNING)
- Cleanup operations (DEBUG)
- API response validation (DEBUG)

### User Feedback

- TUI: Show "Optimizing with AI..." progress message
- TUI: Show "AI optimization complete" or "Using original markdown" status
- CLI: Log optimization status for each document
- Final report: Include optimization success rate

## Future Enhancements

### Potential Improvements

1. **Caching**: Cache AI optimizations to avoid re-processing same documents
2. **Batch Processing**: Send multiple documents to AI in single request
3. **Model Selection**: Allow users to choose different AI models
4. **Custom Prompts**: Allow users to customize the optimization prompt
5. **Quality Metrics**: Measure and report optimization quality
6. **A/B Testing**: Compare original vs optimized rendering in Notion
7. **Streaming**: Stream AI responses for faster perceived performance
8. **Local Models**: Support local LLM inference for privacy-conscious users

### Not in Scope

- Training custom models
- Image enhancement or OCR
- Document translation
- Content summarization
- Automated formatting rules without AI
