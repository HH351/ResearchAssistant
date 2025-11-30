"""PDF download utility for fetching PDFs from URLs.

This module provides functionality to download PDFs from URLs with:
- Aria2 support for fast multi-connection downloads (primary)
- Automatic resume of interrupted downloads
- Configurable retry on errors
- Fallback to requests library if aria2 is unavailable
"""

import logging
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Optional

import requests

logger = logging.getLogger(__name__)

# Constants
MAX_FILE_SIZE_MB = 200
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
DOWNLOAD_CHUNK_SIZE = 8192  # 8KB chunks for requests fallback
DEFAULT_TIMEOUT = 120  # seconds

# Aria2 default settings
ARIA2_DEFAULT_CONNECTIONS = 8  # Number of connections per download
ARIA2_DEFAULT_MAX_TRIES = 5  # Maximum retry attempts
ARIA2_DEFAULT_RETRY_WAIT = 3  # Seconds to wait between retries
ARIA2_DEFAULT_SPLIT = 8  # Split file into N parts for parallel download


class PDFDownloadError(Exception):
    """Base exception for PDF download errors."""
    pass


class FileSizeExceededError(PDFDownloadError):
    """Raised when PDF file size exceeds the limit."""
    pass


class InvalidContentTypeError(PDFDownloadError):
    """Raised when URL does not point to a PDF file."""
    pass


class Aria2NotFoundError(PDFDownloadError):
    """Raised when aria2c is not installed."""
    pass


def is_aria2_available() -> bool:
    """Check if aria2c is installed and available.

    Returns:
        True if aria2c is available, False otherwise
    """
    return shutil.which("aria2c") is not None


def download_pdf_with_aria2(
    url: str,
    temp_dir: Path,
    timeout: int = DEFAULT_TIMEOUT,
    max_size_bytes: int = MAX_FILE_SIZE_BYTES,
    connections: int = ARIA2_DEFAULT_CONNECTIONS,
    max_tries: int = ARIA2_DEFAULT_MAX_TRIES,
    retry_wait: int = ARIA2_DEFAULT_RETRY_WAIT,
    split: int = ARIA2_DEFAULT_SPLIT,
) -> Path:
    """Download PDF using aria2c with resume and retry support.

    Features:
    - Multi-connection parallel download (faster)
    - Automatic resume of interrupted downloads (断点续传)
    - Configurable retry on errors
    - File size validation

    Args:
        url: HTTP(S) URL pointing to a PDF file
        temp_dir: Directory where file will be downloaded
        timeout: Download timeout in seconds (default: 120)
        max_size_bytes: Maximum allowed file size in bytes (default: 200MB)
        connections: Number of connections per server (default: 8)
        max_tries: Maximum retry attempts (default: 5)
        retry_wait: Seconds to wait between retries (default: 3)
        split: Number of parts to split file for parallel download (default: 8)

    Returns:
        Path object pointing to the downloaded file

    Raises:
        Aria2NotFoundError: If aria2c is not installed
        FileSizeExceededError: If PDF size exceeds max_size_bytes
        InvalidContentTypeError: If URL does not return PDF content
        PDFDownloadError: For download failures
    """
    if not is_aria2_available():
        raise Aria2NotFoundError(
            "aria2c is not installed. Install with: apt install aria2 (Linux) "
            "or brew install aria2 (macOS)"
        )

    logger.info(f"Starting aria2 download from URL: {url}")

    # Ensure temp directory exists
    temp_dir = Path(temp_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)

    # Generate unique filename
    unique_id = uuid.uuid4()
    output_filename = f"downloaded_{unique_id}.pdf"
    output_path = temp_dir / output_filename

    # Build aria2c command
    # Key options:
    # -c, --continue: Resume download if .aria2 control file exists
    # -x: Max connections per server
    # -s: Split file into N parts
    # -k: Min split size (1M = 1MB minimum per part)
    # --max-tries: Number of retries
    # --retry-wait: Wait time between retries
    # --timeout: Connection timeout
    # --file-allocation=none: Don't pre-allocate (faster start)
    # --allow-overwrite=true: Allow overwriting existing files
    # --auto-file-renaming=false: Don't rename on collision
    # --check-certificate=false: Skip SSL verification (some arxiv mirrors have issues)
    # -d: Output directory
    # -o: Output filename

    cmd = [
        "aria2c",
        "--continue=true",  # 断点续传
        "--all-proxy=http://127.0.0.1:7890",
        f"--max-connection-per-server={connections}",
        f"--split={split}",
        "--min-split-size=1M",
        f"--max-tries={max_tries}",
        f"--retry-wait={retry_wait}",
        f"--timeout={timeout}",
        "--file-allocation=none",
        "--allow-overwrite=true",
        "--auto-file-renaming=false",
        "--check-certificate=false",
        "--console-log-level=warn",
        f"--dir={temp_dir}",
        f"--out={output_filename}",
        url
    ]

    logger.debug(f"aria2c command: {' '.join(cmd)}")

    try:
        # Run aria2c
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout + 60  # Give extra time beyond aria2's internal timeout
        )

        if result.returncode != 0:
            error_msg = result.stderr or result.stdout or "Unknown error"

            # Check for specific error patterns
            if "404" in error_msg or "Not Found" in error_msg:
                raise PDFDownloadError(f"URL not found (404): {url}")
            elif "403" in error_msg or "Forbidden" in error_msg:
                raise PDFDownloadError(f"Access forbidden (403): {url}")
            elif "timeout" in error_msg.lower():
                raise PDFDownloadError(f"Download timeout after {timeout} seconds: {url}")
            else:
                raise PDFDownloadError(f"aria2c failed with exit code {result.returncode}: {error_msg}")

        # Verify file exists and check size
        if not output_path.exists():
            raise PDFDownloadError(f"Download completed but file not found: {output_path}")

        file_size = output_path.stat().st_size
        file_size_mb = file_size / (1024 * 1024)

        logger.info(f"Download completed. Size: {file_size_mb:.2f} MB, Path: {output_path}")

        # Validate file size
        if file_size > max_size_bytes:
            output_path.unlink()  # Clean up oversized file
            raise FileSizeExceededError(
                f"PDF exceeds {MAX_FILE_SIZE_MB}MB size limit. "
                f"File size: {file_size_mb:.2f} MB"
            )

        # Validate it's actually a PDF (check magic bytes)
        with open(output_path, 'rb') as f:
            magic_bytes = f.read(5)
            if magic_bytes != b'%PDF-':
                output_path.unlink()  # Clean up non-PDF file
                raise InvalidContentTypeError(
                    f"Downloaded file is not a valid PDF. "
                    f"Magic bytes: {magic_bytes!r}"
                )

        # Clean up aria2 control file if exists
        control_file = output_path.with_suffix('.pdf.aria2')
        if control_file.exists():
            control_file.unlink()

        return output_path

    except subprocess.TimeoutExpired:
        # Clean up partial download
        if output_path.exists():
            output_path.unlink()
        raise PDFDownloadError(
            f"Download timeout after {timeout + 60} seconds. "
            f"Check network connectivity or try again later."
        )
    except (FileSizeExceededError, InvalidContentTypeError, PDFDownloadError):
        raise
    except Exception as e:
        # Clean up partial download
        if output_path.exists():
            output_path.unlink()
        raise PDFDownloadError(f"Unexpected error during aria2 download: {str(e)}") from e


def download_pdf_with_requests(
    url: str,
    temp_dir: Path,
    timeout: int = DEFAULT_TIMEOUT,
    max_size_bytes: int = MAX_FILE_SIZE_BYTES,
) -> Path:
    """Download PDF using requests library (fallback method).

    Downloads PDF using streaming transfer to handle large files efficiently.
    Validates Content-Type and file size before/during download.

    Args:
        url: HTTP(S) URL pointing to a PDF file
        temp_dir: Directory where temporary file will be created
        timeout: Request timeout in seconds (default: 120)
        max_size_bytes: Maximum allowed file size in bytes (default: 200MB)

    Returns:
        Path object pointing to the downloaded temporary file

    Raises:
        FileSizeExceededError: If PDF size exceeds max_size_bytes
        InvalidContentTypeError: If URL does not return PDF content
        PDFDownloadError: For network errors or other download failures
    """
    logger.info(f"Starting requests download from URL: {url}")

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
        raise

    except requests.exceptions.Timeout as e:
        if temp_file.exists():
            temp_file.unlink()
        raise PDFDownloadError(
            f"Download timeout after {timeout} seconds. "
            f"Check network connectivity or try again later. "
            f"Original error: {str(e)}"
        ) from e

    except requests.exceptions.ConnectionError as e:
        if temp_file.exists():
            temp_file.unlink()
        raise PDFDownloadError(
            f"Network connection error. "
            f"Check your internet connection, VPN, or firewall settings. "
            f"Original error: {str(e)}"
        ) from e

    except requests.exceptions.HTTPError as e:
        if temp_file.exists():
            temp_file.unlink()
        status_code = e.response.status_code if e.response else "unknown"
        raise PDFDownloadError(
            f"HTTP error {status_code} while downloading PDF. "
            f"URL may be invalid or inaccessible. "
            f"Original error: {str(e)}"
        ) from e

    except Exception as e:
        if temp_file.exists():
            temp_file.unlink()
        raise PDFDownloadError(
            f"Unexpected error during PDF download: {str(e)}"
        ) from e


def download_pdf_from_url(
    url: str,
    temp_dir: Path,
    timeout: int = DEFAULT_TIMEOUT,
    max_size_bytes: int = MAX_FILE_SIZE_BYTES,
    use_aria2: bool = True,
    aria2_connections: int = ARIA2_DEFAULT_CONNECTIONS,
    aria2_max_tries: int = ARIA2_DEFAULT_MAX_TRIES,
    aria2_retry_wait: int = ARIA2_DEFAULT_RETRY_WAIT,
) -> Path:
    """Download PDF from URL with automatic method selection.

    Primary: Uses aria2c for fast multi-connection download with resume support.
    Fallback: Uses requests library if aria2 is unavailable.

    Args:
        url: HTTP(S) URL pointing to a PDF file
        temp_dir: Directory where temporary file will be created
        timeout: Request timeout in seconds (default: 120)
        max_size_bytes: Maximum allowed file size in bytes (default: 200MB)
        use_aria2: Whether to try aria2 first (default: True)
        aria2_connections: Number of connections for aria2 (default: 8)
        aria2_max_tries: Maximum retry attempts for aria2 (default: 5)
        aria2_retry_wait: Seconds between retries for aria2 (default: 3)

    Returns:
        Path object pointing to the downloaded temporary file

    Raises:
        FileSizeExceededError: If PDF size exceeds max_size_bytes
        InvalidContentTypeError: If URL does not return PDF content
        PDFDownloadError: For network errors or other download failures

    Example:
        >>> from pathlib import Path
        >>> temp_dir = Path("./data/downloads")
        >>> pdf_path = download_pdf_from_url(
        ...     "https://arxiv.org/pdf/2301.00001.pdf",
        ...     temp_dir
        ... )
        >>> print(f"Downloaded to: {pdf_path}")
    """
    if use_aria2 and is_aria2_available():
        logger.info("Using aria2 for download (fast mode with resume support)")
        try:
            return download_pdf_with_aria2(
                url=url,
                temp_dir=temp_dir,
                timeout=timeout,
                max_size_bytes=max_size_bytes,
                connections=aria2_connections,
                max_tries=aria2_max_tries,
                retry_wait=aria2_retry_wait,
            )
        except Aria2NotFoundError:
            logger.warning("aria2c not found, falling back to requests")
        except PDFDownloadError as e:
            # If aria2 fails for network reasons, don't retry with requests
            # (same network issue would likely occur)
            raise
    elif use_aria2:
        logger.warning("aria2c not installed, falling back to requests library")

    # Fallback to requests
    logger.info("Using requests library for download (standard mode)")
    return download_pdf_with_requests(
        url=url,
        temp_dir=temp_dir,
        timeout=timeout,
        max_size_bytes=max_size_bytes,
    )
