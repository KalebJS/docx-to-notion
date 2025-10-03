# Product Overview

DOCX to Notion Migration Tool - A Python CLI application that migrates Microsoft Word documents to Notion while preserving folder hierarchy.

## Core Functionality

- Recursively scans folders for DOCX files
- Converts DOCX → Markdown → Notion blocks
- Creates Notion pages with parent-child relationships matching source folder structure
- Handles images, rate limiting, retries, and error recovery
- Provides progress tracking and detailed migration reports

## Key Features

- Batch processing with configurable batch sizes
- Automatic retry with exponential backoff
- Rate limiting to respect Notion API constraints (2700 calls per 15 minutes)
- Comprehensive error handling and logging
- Support for both environment variables and JSON configuration

## Target Users

Developers and teams migrating document repositories from file systems to Notion workspaces.
