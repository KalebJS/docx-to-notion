# Implementation Plan

- [x] 1. Add dependencies and update configuration model
  - Add `langchain-openai`, `langchain-core`, and `docx2pdf` to `pyproject.toml` dependencies
  - Extend `HierarchicalConfig` dataclass with AI optimization fields: `openrouter_api_key`, `enable_ai_optimization`, `ai_model`, `ai_optimization_timeout`
  - Add validation logic to `HierarchicalConfig.validate()` method to ensure API key is provided when optimization is enabled
  - Update CLI argument parser in `main.py` to accept `--enable-ai-optimization` and `--openrouter-api-key` flags
  - Update `config_manager.py` to load AI optimization settings from environment variables and JSON config
  - _Requirements: 1.3, 4.1, 4.2, 4.3, 4.4, 4.6_

- [x] 2. Implement DocxToPdfConverter service
  - Create `src/docx_to_notion/services/docx_to_pdf_converter.py` file
  - Implement `DocxToPdfConverter` class with `__init__`, `convert`, and `cleanup` methods
  - Use `docx2pdf` library to convert DOCX files to temporary PDF files in system temp directory
  - Implement error handling to return None on conversion failure
  - Add logging for all operations (DEBUG for details, INFO for success, WARNING for failures)
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 7.1, 7.5_

- [x] 2.1 Write unit tests for DocxToPdfConverter
  - Test successful DOCX to PDF conversion
  - Test handling of missing DOCX file (should return None)
  - Test handling of corrupted DOCX file (should return None)
  - Test cleanup method removes temporary PDF files
  - _Requirements: 2.1, 2.2, 2.3, 2.4_

- [x] 3. Implement LangChainClient service
  - Create `src/docx_to_notion/services/langchain_client.py` file
  - Implement `LangChainClient` class with `__init__` and `optimize_markdown` methods
  - Initialize `ChatOpenAI` from `langchain-openai` with OpenRouter base URL and API key
  - Implement multimodal message construction with text (markdown) and image (PDF as base64) content
  - Create system prompt that instructs AI to optimize markdown for Notion rendering
  - Implement timeout handling using the configured timeout value
  - Add validation to raise `ValueError` if API key is missing during initialization
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 3.1, 3.2, 3.3, 3.4, 3.5_

- [x] 3.1 Write unit tests for LangChainClient
  - Test client initialization with valid API key
  - Test client initialization with missing API key (should raise ValueError)
  - Test successful markdown optimization with mocked API response
  - Test timeout handling (should raise TimeoutError)
  - Test multimodal message construction with text and base64-encoded PDF
  - Test API error handling
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

- [x] 4. Implement AiMarkdownOptimizer service
  - Create `src/docx_to_notion/services/ai_markdown_optimizer.py` file
  - Implement `AiMarkdownOptimizer` class with `__init__` and `optimize` methods
  - Accept `LangChainClient`, `DocxToPdfConverter`, and `enabled` flag as constructor parameters
  - Implement optimization flow: convert DOCX to PDF, call LangChain client, return optimized markdown
  - Implement graceful fallback to original markdown on any failure (PDF conversion, AI API, validation)
  - Ensure PDF cleanup happens in all code paths using try/finally blocks
  - Call progress callbacks when provided for TUI integration
  - Return original markdown immediately if optimization is disabled
  - Add comprehensive logging for all steps and errors
  - _Requirements: 3.1, 3.6, 3.7, 6.1, 6.2, 6.3, 6.5, 7.1, 7.5_

- [x] 4.1 Write unit tests for AiMarkdownOptimizer
  - Test optimization when enabled with successful AI response
  - Test optimization when disabled (should return original markdown immediately)
  - Test fallback when PDF conversion fails (should return original markdown)
  - Test fallback when AI API fails (should return original markdown)
  - Test fallback when AI returns empty or invalid markdown
  - Test progress callback is invoked with appropriate messages
  - Test PDF cleanup happens in success and failure scenarios
  - _Requirements: 3.6, 3.7, 6.1, 6.2, 6.3, 6.5, 7.1, 7.5_

- [x] 5. Integrate AI optimization into migration pipeline
  - Modify `HierarchicalMigrationOrchestrator` in `hierarchical_migration_orchestrator.py` to accept optional `AiMarkdownOptimizer` instance
  - Initialize `AiMarkdownOptimizer` with dependencies when AI optimization is enabled in config
  - Insert optimization step after DOCX-to-Markdown conversion and before Notion block transformation
  - Pass markdown content and DOCX path to optimizer, receive optimized markdown
  - Use optimized markdown for Notion block conversion when optimization succeeds
  - Ensure pipeline uses original markdown when optimization is disabled or fails
  - Pass progress callbacks to optimizer for TUI integration
  - _Requirements: 5.1, 5.2, 5.3, 5.6_

- [x] 6. Update TUI and CLI for AI optimization feedback
  - Update TUI progress display in `progress_display.py` to show AI optimization status messages
  - Update CLI logging to indicate when AI optimization is being performed for each document
  - Add optimization success/failure counts to final migration report
  - Ensure progress callbacks from optimizer are displayed in TUI
  - Ensure CLI logs show INFO messages for optimization start/complete and WARNING for fallbacks
  - _Requirements: 5.4, 5.5_

- [x] 7. Write integration tests for AI optimization pipeline
  - Test full pipeline with AI optimization enabled using mocked LangChain API
  - Test full pipeline with AI optimization disabled (should behave as before)
  - Test pipeline continues processing remaining documents when AI optimization fails for one document
  - Test TUI progress callbacks are invoked during optimization
  - Test CLI logs contain appropriate optimization status messages
  - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 6.5_

- [x] 8. Update documentation and configuration examples
  - Update README.md with AI optimization feature description and configuration instructions
  - Add AI optimization fields to `.env.example` file with comments
  - Add AI optimization fields to `config.json.example` file with comments
  - Document how to obtain OpenRouter API key
  - Document expected behavior when optimization is enabled vs disabled
  - Add warning about data transmission to OpenRouter/Google Gemini API
  - Document estimated API costs and performance impact
  - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5_
