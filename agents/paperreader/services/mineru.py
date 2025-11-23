"""MinerU API client for PDF parsing.

This module provides a Python client for the MinerU API (https://mineru.net/api/v4),
which offers PDF parsing capabilities with structured content extraction.

The client supports two workflows:
1. URL-based parsing: Submit a public PDF URL for processing
2. File upload: Upload local PDF files via presigned S3 URLs for batch processing

Authentication requires a MINERU_TOKEN environment variable.
"""

import logging
from typing import Optional


# Exception Hierarchy
# ====================

class MinerUError(Exception):
    """Base exception for all MinerU client errors.

    All exceptions raised by the MinerU client inherit from this class,
    allowing calling code to catch all MinerU-related errors with a single
    except clause.
    """
    pass


class MinerUAuthError(MinerUError):
    """Authentication or authorization failure (non-retryable).

    Raised when:
    - MINERU_TOKEN is missing or invalid
    - API returns HTTP 401 (Unauthorized) or 403 (Forbidden)
    - API returns error code A0202 (token error) or A0211 (token expired)

    This error is non-retryable and requires user intervention to fix
    authentication credentials.
    """
    pass


class MinerUQuotaError(MinerUError):
    """Rate limit or quota exhaustion (non-retryable).

    Raised when:
    - API returns HTTP 429 (Too Many Requests)
    - Daily quota limit is exceeded (2000 pages/day for high-priority)

    This error is non-retryable within the current time window. Users should
    wait for quota reset or upgrade their plan.
    """
    pass


class MinerUServiceError(MinerUError):
    """Service errors, timeouts, or network issues (potentially retryable).

    Raised when:
    - API returns HTTP 500-599 (Server Error)
    - API returns HTTP 400-499 (Client Error, excluding auth errors)
    - API returns error codes -60001 to -60016 (service-specific errors)
    - Network connection fails or times out
    - Response is malformed JSON or missing expected fields

    This error may be retryable depending on the specific cause. The client
    implements automatic retry logic with exponential backoff for transient
    errors (network timeouts, 5xx errors).
    """
    pass
