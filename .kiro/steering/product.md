# Product Overview

DOCX to Notion Migration Tool - A Python application that migrates Microsoft Word documents to Notion while preserving folder hierarchy. Offers both an interactive TUI and traditional CLI interface.

## Core Functionality

- Recursively scans folders for DOCX files
- Converts DOCX → Markdown → Notion blocks
- Creates hierarchical Notion structure using database-as-storage model
- All content (folders and documents) stored as database rows that are also full pages
- Each folder page contains an inline database showing its immediate children
- Document pages contain the converted DOCX content
- Preserves parent-child relationships matching source folder structure
- Handles images, rate limiting, retries, and error recovery
- Provides real-time progress tracking and detailed migration reports
- No status tracking in Notion - clean, content-focused databases

## Key Features

### Dual Interface
- **Interactive TUI**: Terminal user interface with form-based configuration, real-time validation, live progress display, and scrollable logs
- **Traditional CLI**: Command-line interface for automation, scripting, and CI/CD integration

### Migration Capabilities
- Database-as-storage architecture where rows ARE pages (not links to pages)
- Hierarchical page structure with inline databases per folder
- Simplified database schema (Name and Type only, no status tracking)
- Batch processing with configurable batch sizes
- Automatic retry with exponential backoff
- Rate limiting to respect Notion API constraints
- Comprehensive error handling and logging
- Failed conversions don't create partial entries (atomic operations)
- Root page title preservation option
- Support for environment variables, JSON configuration, and CLI arguments

### User Experience
- Real-time progress updates with visual indicators
- Interactive configuration validation
- Detailed migration reports with success/failure statistics
- Keyboard shortcuts for efficient navigation
- Scrollable log viewer during migration

## Target Users

Developers and teams migrating document repositories from file systems to Notion workspaces, whether through interactive sessions or automated workflows.
