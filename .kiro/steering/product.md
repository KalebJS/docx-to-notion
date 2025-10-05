---
inclusion: always
---

# Product Overview

Python CLI tool that migrates DOCX documents to Notion while preserving folder hierarchy. Offers both interactive TUI and traditional CLI interfaces.

## Core Architecture

**Database-as-Storage Model**: All content exists as database rows that are also full pages. Folders contain inline databases showing immediate children. Documents contain converted content. Rows ARE pages, not links to pages.

## Migration Pipeline

1. Scan source folder recursively for DOCX files
2. Convert DOCX → Markdown (via `markitdown`) → Notion blocks (via `md2notionpage`)
3. Create hierarchical structure with inline databases per folder
4. Process in parent-first order to maintain hierarchy
5. Failed conversions don't create partial entries (atomic operations)

## Database Schema

Simplified schema per folder database: Name (title) and Type (select: Folder/Document). No status tracking or migration metadata in Notion.

## Interface Modes

**TUI Mode** (`--tui`): Interactive form with real-time validation, live progress display, scrollable logs, keyboard shortcuts (Q/Ctrl+C: quit, F1: help, Ctrl+R: reset)

**CLI Mode** (default): Traditional command-line for automation and scripting. Returns exit codes: 0 (success), 1 (error), 130 (interrupted)

## Configuration

Three methods with priority: CLI args > Environment variables > JSON config file

**Required**: `notion_token` (starts with `ntn_`), `root_page_id` (32-char hex), `source_folder` (absolute path)

**Optional**: `preserve_root_title` (default: true), `batch_size` (default: 10), `retry_limit` (default: 3), `image_upload_mode` (default: "notion"), `log_level` (default: "INFO")

Logs written to `.docx_to_notion_logs/` in source folder.
