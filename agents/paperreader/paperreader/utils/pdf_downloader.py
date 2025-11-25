"""PDF download utility for fetching PDFs from URLs.

This module provides functionality to download PDFs from URLs with validation,
progress tracking, and error handling.
"""

import logging
import uuid
from pathlib import Path
from typing import Optional

import requests

logger = logging.getLogger(__name__)

# Constants
MAX_FILE_SIZE_MB = 200
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
DOWNLOAD_CHUNK_SIZE = 8192  # 8KB chunks
DEFAULT_TIMEOUT = 60  # seconds


class PDFDownloadError(Exception):
    """Base exception for PDF download errors."""

    pass


class FileSizeExceededError(PDFDownloadError):
    """Raised when PDF file size exceeds the limit."""

    pass


class InvalidContentTypeError(PDFDownloadError):
    """Raised when URL does not point to a PDF file."""

    pass


def download_pdf_from_url(
    url: str,
    temp_dir: Path,
    timeout: int = DEFAULT_TIMEOUT,
    max_size_bytes: int = MAX_FILE_SIZE_BYTES,
) -> Path:
    """Download PDF from URL to temporary directory with validation.

    Downloads PDF using streaming transfer to handle large files efficiently.
    Validates Content-Type and file size before/during download.

    Args:
        url: HTTP(S) URL pointing to a PDF file
        temp_dir: Directory where temporary file will be created
        timeout: Request timeout in seconds (default: 60)
        max_size_bytes: Maximum allowed file size in bytes (default: 200MB)

    Returns:
        Path object pointing to the downloaded temporary file

    Raises:
        FileSizeExceededError: If PDF size exceeds max_size_bytes
        InvalidContentTypeError: If URL does not return PDF content
        PDFDownloadError: For network errors or other download failures
        requests.exceptions.Timeout: If download exceeds timeout
        requests.exceptions.ConnectionError: For network connectivity issues

    Example:
        >>> from pathlib import Path
        >>> temp_dir = Path("./data/downloads")
        >>> temp_dir.mkdir(parents=True, exist_ok=True)
        >>> pdf_path = download_pdf_from_url(
        ...     "https://arxiv.org/pdf/2301.00001.pdf",
        ...     temp_dir
        ... )
        >>> print(f"Downloaded to: {pdf_path}")
        >>> # Cleanup
        >>> pdf_path.unlink()
    """
    logger.info(f"Starting PDF download from URL: {url}")

    # Ensure temp directory exists
    temp_dir = Path(temp_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)

    # Generate unique filename
    unique_id = uuid.uuid4()
    temp_file = temp_dir / f"downloaded_{unique_id}.pdf"

    try:
        # Send HEAD request first to check Content-Type and size
        logger.debug(f"Sending HEAD request to validate URL: {url}")
        head_response = requests.head(url, timeout=timeout, allow_redirects=True)
        head_response.raise_for_status()

        # Validate Content-Type
        content_type = head_response.headers.get("Content-Type", "").lower()
        logger.debug(f"Content-Type: {content_type}")

        if "application/pdf" not in content_type and "application/octet-stream" not in content_type:
            raise InvalidContentTypeError(
                f"URL does not point to a PDF file. "
                f"Content-Type: {content_type}. "
                f"Expected: application/pdf"
            )

        # Validate file size from Content-Length header
        content_length = head_response.headers.get("Content-Length")
        if content_length:
            file_size = int(content_length)
            file_size_mb = file_size / (1024 * 1024)
            logger.info(f"PDF size: {file_size_mb:.2f} MB")

            if file_size > max_size_bytes:
                raise FileSizeExceededError(
                    f"PDF exceeds {MAX_FILE_SIZE_MB}MB size limit. "
                    f"File size: {file_size_mb:.2f} MB"
                )

        # Download file with streaming
        logger.info(f"Downloading PDF to temporary file: {temp_file}")
        response = requests.get(url, timeout=timeout, stream=True, allow_redirects=True)
        response.raise_for_status()

        # Download with chunked transfer and size monitoring
        bytes_downloaded = 0
        with open(temp_file, "wb") as f:
            for chunk in response.iter_content(chunk_size=DOWNLOAD_CHUNK_SIZE):
                if chunk:  # Filter out keep-alive chunks
                    f.write(chunk)
                    bytes_downloaded += len(chunk)

                    # Check size during download (in case Content-Length was missing)
                    if bytes_downloaded > max_size_bytes:
                        # Clean up partial download
                        f.close()
                        temp_file.unlink()
                        raise FileSizeExceededError(
                            f"PDF exceeds {MAX_FILE_SIZE_MB}MB size limit during download. "
                            f"Downloaded: {bytes_downloaded / (1024 * 1024):.2f} MB"
                        )

        downloaded_size_mb = bytes_downloaded / (1024 * 1024)
        logger.info(
            f"Download completed successfully. "
            f"Size: {downloaded_size_mb:.2f} MB, "
            f"Path: {temp_file}"
        )

        return temp_file

    except (FileSizeExceededError, InvalidContentTypeError):
        # Re-raise validation errors without modification
        raise

    except requests.exceptions.Timeout as e:
        # Clean up partial download if it exists
        if temp_file.exists():
            temp_file.unlink()
        raise PDFDownloadError(
            f"Download timeout after {timeout} seconds. "
            f"Check network connectivity or try again later. "
            f"Original error: {str(e)}"
        ) from e

    except requests.exceptions.ConnectionError as e:
        # Clean up partial download if it exists
        if temp_file.exists():
            temp_file.unlink()
        raise PDFDownloadError(
            f"Network connection error. "
            f"Check your internet connection, VPN, or firewall settings. "
            f"Original error: {str(e)}"
        ) from e

    except requests.exceptions.HTTPError as e:
        # Clean up partial download if it exists
        if temp_file.exists():
            temp_file.unlink()
        status_code = e.response.status_code if e.response else "unknown"
        raise PDFDownloadError(
            f"HTTP error {status_code} while downloading PDF. "
            f"URL may be invalid or inaccessible. "
            f"Original error: {str(e)}"
        ) from e

    except Exception as e:
        # Clean up partial download if it exists
        if temp_file.exists():
            temp_file.unlink()
        raise PDFDownloadError(
            f"Unexpected error during PDF download: {str(e)}"
        ) from e
