"""Logging configuration for the DOCX to Notion migration tool."""

import logging
import sys
from pathlib import Path
from typing import Optional


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    log_dir: Optional[str] = None
) -> None:
    """Configure logging with file and console handlers.
    
    Sets up logging infrastructure with:
    - Console handler for user-facing messages
    - File handler for detailed logs (if log_file or log_dir specified)
    - Formatted messages with timestamp, level, and message
    - Configurable log levels (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Optional path to log file (overrides log_dir)
        log_dir: Optional directory for log files (creates timestamped file)
    """
    # Convert log level string to logging constant
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    
    # Clear any existing handlers
    root_logger.handlers.clear()
    
    # Create formatters
    # Detailed format for file logs
    detailed_formatter = logging.Formatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Simpler format for console (no timestamp for cleaner output)
    console_formatter = logging.Formatter(
        fmt='%(levelname)s - %(message)s'
    )
    
    # Console handler - always enabled
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)
    
    # File handler - optional
    if log_file or log_dir:
        file_path = _get_log_file_path(log_file, log_dir)
        
        # Ensure parent directory exists
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(file_path, mode='a', encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)  # Always log DEBUG to file
        file_handler.setFormatter(detailed_formatter)
        root_logger.addHandler(file_handler)
        
        root_logger.info(f"Logging to file: {file_path}")
    
    # Log initial setup
    root_logger.info(f"Logging initialized at {log_level} level")


def _get_log_file_path(log_file: Optional[str], log_dir: Optional[str]) -> Path:
    """Determine the log file path.
    
    Args:
        log_file: Explicit log file path (takes precedence)
        log_dir: Directory for log files (creates timestamped file)
        
    Returns:
        Path object for the log file
    """
    if log_file:
        return Path(log_file)
    
    if log_dir:
        from datetime import datetime
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"docx_to_notion_{timestamp}.log"
        return Path(log_dir) / filename
    
    # Fallback (shouldn't reach here based on caller logic)
    return Path("docx_to_notion.log")


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance for a module.
    
    This is a convenience function that wraps logging.getLogger()
    to provide consistent logger creation across the application.
    
    Args:
        name: Name of the logger (typically __name__)
        
    Returns:
        Logger instance
    """
    return logging.getLogger(name)
