"""Rate limiter for Notion API calls."""

import logging
import time
from collections import deque
from typing import Deque


logger = logging.getLogger(__name__)


class RateLimiter:
    """Manages rate limiting for Notion API calls using a sliding window algorithm.
    
    Tracks API calls over time and ensures the application stays within
    the configured rate limits (default: 2700 calls per 15 minutes).
    """
    
    def __init__(self, max_calls: int = 2700, window_seconds: int = 900):
        """Initialize the rate limiter.
        
        Args:
            max_calls: Maximum number of API calls allowed in the time window
            window_seconds: Time window in seconds (default: 900 = 15 minutes)
        """
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self.request_timestamps: Deque[float] = deque()
        logger.info(f"RateLimiter initialized: {max_calls} calls per {window_seconds}s")

    def acquire(self) -> None:
        """Block until a request slot is available.
        
        This method implements rate limiting by:
        1. Removing expired timestamps from the tracking window
        2. Checking if we're at the rate limit
        3. Sleeping if necessary to stay under the limit (2 requests per second)
        """
        current_time = time.time()
        
        # Remove timestamps outside the current window
        self._remove_expired_timestamps(current_time)
        
        # If we're at the limit, wait until the oldest request expires
        if len(self.request_timestamps) >= self.max_calls:
            oldest_timestamp = self.request_timestamps[0]
            wait_time = oldest_timestamp + self.window_seconds - current_time
            if wait_time > 0:
                logger.warning(f"Rate limit reached. Waiting {wait_time:.2f}s")
                time.sleep(wait_time)
                # Remove expired timestamps again after sleeping
                self._remove_expired_timestamps(time.time())
        
        # Conservative approach: limit to 2 requests per second
        if len(self.request_timestamps) > 0:
            last_request_time = self.request_timestamps[-1]
            time_since_last_request = current_time - last_request_time
            min_interval = 0.5  # 2 requests per second = 0.5 seconds between requests
            
            if time_since_last_request < min_interval:
                time.sleep(min_interval - time_since_last_request)
                current_time = time.time()
        
        # Record this request
        self.request_timestamps.append(current_time)
    
    def _remove_expired_timestamps(self, current_time: float) -> None:
        """Remove timestamps that are outside the current window.
        
        Args:
            current_time: Current timestamp to compare against
        """
        cutoff_time = current_time - self.window_seconds
        
        while self.request_timestamps and self.request_timestamps[0] < cutoff_time:
            self.request_timestamps.popleft()

    def handle_rate_limit_error(self, retry_after: int) -> None:
        """Handle a 429 rate limit error from the Notion API.
        
        Respects the Retry-After header value and waits before allowing
        the next request.
        
        Args:
            retry_after: Number of seconds to wait (from Retry-After header)
        """
        if retry_after > 0:
            logger.warning(f"Handling 429 rate limit error. Waiting {retry_after}s")
            time.sleep(retry_after)
    
    def get_remaining_quota(self) -> int:
        """Get the number of remaining API calls available in the current window.
        
        Returns:
            Number of API calls that can be made before hitting the rate limit
        """
        current_time = time.time()
        self._remove_expired_timestamps(current_time)
        return max(0, self.max_calls - len(self.request_timestamps))
    
    @staticmethod
    def calculate_exponential_backoff(attempt: int, base_delay: float = 1.0) -> float:
        """Calculate exponential backoff delay for retry attempts.
        
        Args:
            attempt: The retry attempt number (0-indexed)
            base_delay: Base delay in seconds (default: 1.0)
            
        Returns:
            Delay in seconds: base_delay * 2^attempt
        """
        return base_delay * (2 ** attempt)
