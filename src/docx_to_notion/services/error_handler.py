"""Error handling service for DOCX to Notion migration."""

from enum import Enum
import logging

from ..models import ErrorAction


logger = logging.getLogger(__name__)


class ErrorCategory(Enum):
    """Categories of errors that can occur during migration."""
    CONFIG = "config"
    FILESYSTEM = "filesystem"
    CONVERSION = "conversion"
    API = "api"


class ErrorHandler:
    """Handles errors and determines retry/skip/abort actions.
    
    This class centralizes error handling logic and implements retry strategies
    with exponential backoff for transient errors. Pages are created atomically
    as database rows - either the page is created successfully or it's not created
    at all. There are no partial states or orphaned pages to clean up.
    
    Attributes:
        max_retries: Maximum number of retry attempts for transient errors
    """
    
    def __init__(self, max_retries: int = 3):
        """Initialize ErrorHandler with retry configuration.
        
        Args:
            max_retries: Maximum number of retry attempts (default: 3)
        """
        self.max_retries: int = max_retries
        logger.info(f"ErrorHandler initialized with max_retries={max_retries}")
    
    def handle_conversion_error(
        self, 
        file_path: str, 
        error: Exception
    ) -> ErrorAction:
        """Handle DOCX conversion errors.
        
        Conversion errors are typically permanent (corrupted files, unsupported
        features), so they result in skipping the file. No database row is created
        for failed conversions - the page either exists or it doesn't.
        
        Args:
            file_path: Path to the file that failed conversion
            error: The exception that occurred
            
        Returns:
            ErrorAction indicating to skip the file (no database row created)
        """
        error_msg = f"Conversion failed for {file_path}: {str(error)}"
        logger.error(f"{error_msg} - No database row will be created")
        
        return ErrorAction(
            action="skip",
            wait_seconds=0,
            message=error_msg
        )
    
    def handle_api_error(
        self, 
        error: Exception, 
        attempt: int
    ) -> ErrorAction:
        """Handle Notion API errors with retry logic.
        
        Implements retry logic for transient errors (rate limits, network issues,
        server errors) and fails fast for permanent errors (authentication,
        not found, invalid data). Pages are created atomically - either the
        database row is created successfully or it's not created at all.
        
        Args:
            error: The exception that occurred
            attempt: Current attempt number (1-indexed)
            
        Returns:
            ErrorAction with retry, skip, or abort decision
        """
        error_str = str(error)
        error_type = type(error).__name__
        
        # Check for rate limit errors (429)
        if "429" in error_str or "rate limit" in error_str.lower():
            if attempt <= self.max_retries:
                wait_time = self._calculate_backoff(attempt)
                logger.warning(
                    f"Rate limit hit (attempt {attempt}/{self.max_retries}). " +
                    f"Waiting {wait_time}s before retry."
                )
                return ErrorAction(
                    action="retry",
                    wait_seconds=wait_time,
                    message=f"Rate limit exceeded, retrying after {wait_time}s"
                )
            else:
                logger.error(f"Max retries exceeded for rate limit error")
                return ErrorAction(
                    action="abort",
                    wait_seconds=0,
                    message="Rate limit retries exhausted"
                )
        
        # Check for authentication errors (401)
        if "401" in error_str or "unauthorized" in error_str.lower():
            logger.error("Authentication failed - invalid Notion token")
            return ErrorAction(
                action="abort",
                wait_seconds=0,
                message="Authentication failed - check Notion token"
            )
        
        # Check for not found errors (404)
        if "404" in error_str or "not found" in error_str.lower():
            logger.error(f"Resource not found: {error_str} - No database row will be created")
            return ErrorAction(
                action="skip",
                wait_seconds=0,
                message="Resource not found - skipping (no database row created)"
            )
        
        # Check for server errors (500, 502, 503) - these are retryable
        if (any(code in error_str for code in ["500", "502", "503"]) or
            "server error" in error_str.lower()):
            if attempt <= self.max_retries:
                wait_time = self._calculate_backoff(attempt)
                logger.warning(
                    f"Server error (attempt {attempt}/{self.max_retries}). " +
                    f"Waiting {wait_time}s before retry."
                )
                return ErrorAction(
                    action="retry",
                    wait_seconds=wait_time,
                    message=f"Server error, retrying after {wait_time}s"
                )
            else:
                logger.error(f"Max retries exceeded for server error")
                return ErrorAction(
                    action="skip",
                    wait_seconds=0,
                    message="Server error retries exhausted - skipping"
                )
        
        # Check for network/timeout errors - these are retryable
        if any(keyword in error_str.lower() for keyword in
               ["timeout", "connection", "network"]):
            if attempt <= self.max_retries:
                wait_time = self._calculate_backoff(attempt)
                logger.warning(
                    f"Network error (attempt {attempt}/{self.max_retries}). " +
                    f"Waiting {wait_time}s before retry."
                )
                return ErrorAction(
                    action="retry",
                    wait_seconds=wait_time,
                    message=f"Network error, retrying after {wait_time}s"
                )
            else:
                logger.error(f"Max retries exceeded for network error")
                return ErrorAction(
                    action="skip",
                    wait_seconds=0,
                    message="Network error retries exhausted - skipping"
                )
        
        # Unknown error - skip to be safe (no database row created)
        logger.error(f"Unknown API error ({error_type}): {error_str} - No database row will be created")
        return ErrorAction(
            action="skip",
            wait_seconds=0,
            message=f"Unknown error: {error_str} (no database row created)"
        )
    
    def should_retry(self, error: Exception, attempt: int) -> bool:
        """Determine if an operation should be retried.
        
        Args:
            error: The exception that occurred
            attempt: Current attempt number (1-indexed)
            
        Returns:
            True if the operation should be retried, False otherwise
        """
        if attempt > self.max_retries:
            return False
        
        error_str = str(error).lower()
        
        # Retryable errors
        retryable_indicators = [
            "429", "rate limit",
            "500", "502", "503", "server error",
            "timeout", "connection", "network"
        ]
        
        return any(indicator in error_str for indicator in retryable_indicators)
    
    def _calculate_backoff(self, attempt: int, base_delay: float = 1.0) -> int:
        """Calculate exponential backoff delay.
        
        Uses exponential backoff: base_delay * 2^(attempt-1)
        For base_delay=1.0: 1s, 2s, 4s for attempts 1, 2, 3
        
        Args:
            attempt: Current attempt number (1-indexed)
            base_delay: Base delay in seconds (default: 1.0)
            
        Returns:
            Delay in seconds as an integer
        """
        return int(base_delay * float(2 ** (attempt - 1)))
