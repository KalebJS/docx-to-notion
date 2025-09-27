"""
Data models and enums for the DOCX to Notion indexer.

This module contains all the core data structures used throughout the application
for tracking file processing status, storing file information, and handling
processing results.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class ProcessingStatus(Enum):
    """Enum representing the processing status of a file."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class FileInfo:
    """
    Data class representing information about a file in the system.

    This class tracks all metadata about files discovered during directory
    scanning and their processing status throughout the workflow.
    """

    id: int | None
    file_path: str
    relative_path: str
    file_type: str
    size: int
    status: ProcessingStatus
    created_at: datetime
    processed_at: datetime | None = None
    error_message: str | None = None


@dataclass
class ProcessingResult:
    """
    Data class representing the outcome of processing a document.

    This class encapsulates the results of attempting to convert a DOCX
    file to a Notion page, including success status and any relevant metadata.
    """

    success: bool
    notion_page_id: str | None = None
    error_message: str | None = None
    processing_time: float = 0.0


@dataclass
class AssistantPrompt:
    """
    Data class for structuring prompts sent to the AI assistant.

    This class organizes the information needed to instruct the assistant
    on how to process a specific document using available MCP tools.
    """

    instruction: str
    file_path: str
    parent_notion_id: str
    available_tools: list[str] = None

    def __post_init__(self):
        if self.available_tools is None:
            self.available_tools = []
