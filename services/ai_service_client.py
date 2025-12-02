"""
Base client for all external AI service communications.
Provides unified interface with error handling, retries, and connection pooling.
"""

import logging
import asyncio
from typing import Dict, Any, Optional
import httpx

logger = logging.getLogger(__name__)


class AIServiceError(Exception):
    """Base exception for AI service errors"""
    pass


class ServiceTimeoutError(AIServiceError):
    """Raised when a service request times out"""
    def __init__(self, message: str = "Service request timed out"):
        self.message = message
        super().__init__(self.message)


class ServiceRateLimitError(AIServiceError):
    """Raised when a service returns 429 (Too Many Requests)"""
    def __init__(self, message: str = "Service rate limit exceeded"):
        self.message = message
        super().__init__(self.message)


class ServiceError(AIServiceError):
    """Raised for 5xx server errors"""
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(f"Service error {status_code}: {message}")


class ServiceClientError(AIServiceError):
    """Raised for 4xx client errors"""
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(f"Client error {status_code}: {message}")


class AIServiceClient:
    """
    Base client for external AI service communication.
    Provides unified interface with automatic retries, error handling, and connection pooling.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout: float = 30.0,
        max_retries: int = 3
    ):
        """
        Initialize the AI service client.

        Args:
            base_url: Base URL for the service
            api_key: API key for authentication
            timeout: Request timeout in seconds (default: 30.0)
            max_retries: Maximum number of retry attempts (default: 3)
        """
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries

        # Initialize httpx client with connection pooling
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            limits=httpx.Limits(max_connections=100)
        )

    async def request(
        self,
        method: str,
        endpoint: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Make a request to the service with automatic retry and error handling.

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint (will be appended to base_url)
            **kwargs: Additional arguments passed to httpx request

        Returns:
            JSON response as dictionary

        Raises:
            ServiceTimeoutError: If request times out
            ServiceRateLimitError: If service returns 429
            ServiceError: For 5xx server errors
            ServiceClientError: For 4xx client errors
        """
        url = f"{self.base_url}/{endpoint.lstrip('/')}"

        # Ensure headers exist
        if 'headers' not in kwargs:
            kwargs['headers'] = {}

        # Add API key to headers if provided
        if self.api_key:
            kwargs['headers']['Authorization'] = f"Bearer {self.api_key}"

        last_exception = None

        # Implement retry logic with exponential backoff
        for attempt in range(self.max_retries):
            try:
                logger.debug(f"Sending {method} request to {url} (attempt {attempt + 1}/{self.max_retries})")

                response = await self.client.request(method, url, **kwargs)

                logger.debug(f"Received response: {response.status_code}")

                # Handle different status codes
                if response.status_code in (200, 202):
                    # 200 OK: Request succeeded
                    # 202 Accepted: Request accepted for async processing
                    return response.json()

                elif response.status_code == 429:
                    # Rate limit error
                    if attempt < self.max_retries - 1:
                        wait_time = 2 ** attempt  # Exponential backoff: 1s, 2s, 4s
                        logger.warning(f"Rate limited. Retrying in {wait_time}s...")
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        raise ServiceRateLimitError(f"Rate limit exceeded after {self.max_retries} attempts")

                elif 400 <= response.status_code < 500:
                    # Client error
                    raise ServiceClientError(response.status_code, response.text)

                elif 500 <= response.status_code < 600:
                    # Server error
                    if attempt < self.max_retries - 1:
                        wait_time = 2 ** attempt  # Exponential backoff: 1s, 2s, 4s
                        logger.warning(f"Server error {response.status_code}. Retrying in {wait_time}s...")
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        raise ServiceError(response.status_code, response.text)

                else:
                    # Unexpected status code
                    raise AIServiceError(f"Unexpected status code: {response.status_code}")

            except httpx.TimeoutException as e:
                last_exception = e
                if attempt < self.max_retries - 1:
                    wait_time = 2  ** attempt  # Exponential backoff: 1s, 2s, 4s
                    logger.warning(f"Timeout error. Retrying in {wait_time}s...")
                    await asyncio.sleep(wait_time)
                else:
                    raise ServiceTimeoutError(f"Request timed out after {self.max_retries} attempts")

            except httpx.HTTPError as e:
                last_exception = e
                logger.error(f"HTTP error: {str(e)}")
                raise AIServiceError(f"HTTP request failed: {str(e)}")

        # If we get here, all retries failed
        if last_exception:
            raise AIServiceError(f"All retry attempts failed. Last error: {str(last_exception)}")
        else:
            raise AIServiceError("All retry attempts failed")

    async def close(self):
        """Close the client and release resources."""
        logger.debug("Closing AIServiceClient")
        await self.client.aclose()
