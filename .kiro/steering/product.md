# Product Overview

## DOCX to Notion Indexer

A Python-based document migration tool that systematically converts Microsoft Word documents (.docx) to Notion pages while preserving directory structure and document formatting.

### Core Functionality
- **Directory Indexing**: Recursively scans directories to catalog all files and identify DOCX documents for processing
- **Document Processing**: Extracts content from DOCX files and creates structured Notion pages with proper formatting
- **Hierarchy Preservation**: Maintains original folder structure by creating corresponding parent pages in Notion
- **Progress Tracking**: Uses SQLite database to track processing status and enable resumable operations
- **MCP Integration**: Leverages Model Context Protocol servers for Notion API and Word document processing

### Key Features
- One-by-one document processing to manage AI context constraints
- Graceful error handling with detailed logging and status reporting
- CLI interface with progress indicators and user prompts
- Configurable processing options (batch size, retries, timeouts)
- Support for dry-run mode and existing file skipping

### Target Users
- Teams migrating documentation from file systems to Notion
- Organizations consolidating Word documents into structured knowledge bases
- Users needing to preserve document hierarchy during migration