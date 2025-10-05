---
inclusion: always
---

# Product Overview

Python CLI tool that migrates DOCX documents to Notion while preserving folder hierarchy. Offers both interactive TUI and traditional CLI interfaces.

## Core Architecture

**Database-as-Storage Model**: All content exists as database rows that are also full pages. Folders contain inline databases showing immediate children. Documents contain converted content. Rows ARE pages, not links to pages.

## Migration Pipeline

1. Scan source folder recursively for DOCX files
2. Convert DOCX → Markdown (via `markitdown`)
3. **Optional**: AI-powered markdown optimization (via Google Gemini 2.5 Flash Preview through OpenRouter)
4. Transform markdown → Notion blocks (via `md2notionpage`)
5. Create hierarchical structure with inline databases per folder
6. Process in parent-first order to maintain hierarchy
7. Failed conversions don't create partial entries (atomic operations)

## Database Schema

Simplified schema per folder database: Name (title) and Type (select: Folder/Document). No status tracking or migration metadata in Notion.

## Interface Modes

**TUI Mode** (`--tui`): Interactive form with real-time validation, live progress display, scrollable logs, keyboard shortcuts (Q/Ctrl+C: quit, F1: help, Ctrl+R: reset)

**CLI Mode** (default): Traditional command-line for automation and scripting. Returns exit codes: 0 (success), 1 (error), 130 (interrupted)

## Configuration

Three methods with priority: CLI args > Environment variables > JSON config file

**Required**: `notion_token` (starts with `ntn_`), `root_page_id` (32-char hex), `source_folder` (absolute path)

**Optional**: `preserve_root_title` (default: true), `batch_size` (default: 10), `retry_limit` (default: 3), `image_upload_mode` (default: "notion"), `log_level` (default: "INFO")

**AI Optimization (Optional)**: `enable_ai_optimization` (default: false), `openrouter_api_key`, `ai_model` (default: "google/gemini-2.5-flash-preview-09-2025"), `ai_optimization_timeout` (default: 30)

Logs written to `.docx_to_notion_logs/` in source folder.

## AI-Powered Markdown Optimization

Optional feature that enhances markdown conversion for better Notion rendering. Uses multimodal AI (Google Gemini via OpenRouter) to analyze both markdown text and PDF rendering of original DOCX.

**Requirements**: Two system tools must be installed
- LibreOffice (DOCX to PDF): `brew install --cask libreoffice` (macOS) or `apt-get install libreoffice` (Linux)
- Poppler (PDF to images): `brew install poppler` (macOS) or `apt-get install poppler-utils` (Linux)

**Benefits**: Better formatting, smarter headings, enhanced lists, callouts, improved tables
**Performance**: Adds ~4-12 seconds per document
**Cost**: ~$0.003-$0.005 per document
**Privacy**: Document content transmitted to OpenRouter/Google Gemini API when enabled
**Fallback**: Always falls back to original markdown on failure (no migration failures)
