"""MinerU API client for PDF parsing.

This module provides a Python client for the MinerU API (https://mineru.net/api/v4),
which offers PDF parsing capabilities with structured content extraction.

The client supports two workflows:
1. URL-based parsing: Submit a public PDF URL for processing
2. File upload: Upload local PDF files via presigned S3 URLs for batch processing

Authentication requires a MINERU_TOKEN environment variable.
"""

import logging
import os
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


# MinerU Client
# ==============

import requests
from pathlib import Path
from paperreader.config import settings


class MinerUClient:
    """Client for interacting with MinerU API v4.

    The MinerU API provides PDF parsing with structured content extraction.
    Supports two workflows:
    1. URL-based parsing: Submit public PDF URLs for processing
    2. File upload: Upload local PDFs via presigned S3 URLs for batch processing

    Authentication is required via MINERU_TOKEN environment variable.

    Example:
        >>> client = MinerUClient()
        >>> task_data = client.create_extract_task({"url": "https://example.com/paper.pdf"})
        >>> result = client.poll_task(task_data["task_id"])
    """

    def __init__(self):
        """Initialize MinerU client with configuration from settings.

        Loads configuration from the global settings singleton and validates
        that required authentication token is present.

        Raises:
            MinerUAuthError: If MINERU_TOKEN is not configured in .env

        Note:
            All API configuration (base_url, timeout, retry limits) is loaded
            from environment variables via the settings singleton.
        """
        self.base_url = "https://mineru.net"
        self.token = settings.mineru_token
        self.timeout = settings.request_timeout
        self.upload_timeout = settings.upload_timeout
        self.poll_max_retry = settings.poll_max_retry
        self.download_dir = Path(settings.download_dir)
        self.logger = logging.getLogger(__name__)

        # Validate token is configured
        if not self.token:
            raise MinerUAuthError("MINERU_TOKEN not configured in .env")

        # Initialize requests session with auth headers
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        })

        self.logger.info("MinerUClient initialized successfully")

    def _handle_http_error(self, response: requests.Response) -> None:
        """Map HTTP status codes and API error codes to appropriate exceptions.

        Examines both HTTP status codes and MinerU API error codes from the
        response body to raise the most specific exception type.

        Args:
            response: The HTTP response object with potential error

        Raises:
            MinerUAuthError: For authentication failures (401, 403, A0202, A0211)
            MinerUQuotaError: For rate limit errors (429)
            MinerUServiceError: For server errors, timeouts, malformed responses
        """
        status = response.status_code

        # Try to parse JSON response for API error codes
        try:
            resp_data = response.json()
            error_code = resp_data.get("code", status)
            error_msg = resp_data.get("msg", "Unknown error")
            trace_id = resp_data.get("trace_id", "")

            # Log trace_id for debugging
            if trace_id:
                self.logger.debug(f"API error trace_id: {trace_id}")

            # Official MinerU API error codes
            if error_code == "A0202":
                raise MinerUAuthError(f"Token error: {error_msg}")
            elif error_code == "A0211":
                raise MinerUAuthError(f"Token expired: {error_msg}")
            elif isinstance(error_code, int) and -60016 <= error_code <= -60001:
                raise MinerUServiceError(f"Service error {error_code}: {error_msg}")

        except ValueError:
            # Not JSON, use raw response text
            error_msg = response.text[:200]

        # HTTP status code mapping
        if status in [401, 403]:
            raise MinerUAuthError(f"Authentication failed ({status}): {error_msg}")
        elif status == 429:
            raise MinerUQuotaError(f"Rate limit exceeded: {error_msg}")
        elif status >= 500:
            raise MinerUServiceError(f"Server error ({status}): {error_msg}")
        elif status >= 400:
            raise MinerUServiceError(f"Client error ({status}): {error_msg}")

    def _request_with_retry(
        self,
        method: str,
        url: str,
        max_retries: int = 3,
        **kwargs
    ) -> dict:
        """Execute HTTP request with exponential backoff retry logic.

        Retries on transient errors (network timeouts, 500+ status codes) with
        exponential backoff: 1s, 2s, 4s between attempts.

        Non-retryable errors (authentication, quota) are raised immediately.

        Args:
            method: HTTP method (GET, POST, PUT, etc.)
            url: Full URL to request
            max_retries: Maximum retry attempts (default: 3)
            **kwargs: Additional arguments passed to requests.request()

        Returns:
            Full JSON response wrapper: {"code": 0, "data": {...}, "msg": "ok", "trace_id": "..."}
            Caller is responsible for unwrapping the data field and checking code.

        Raises:
            MinerUAuthError: For authentication failures (non-retryable)
            MinerUQuotaError: For rate limit errors (non-retryable)
            MinerUServiceError: For server errors, timeouts, malformed responses
        """
        import time

        for attempt in range(max_retries):
            try:
                self.logger.debug(f"{method} {url} (attempt {attempt + 1}/{max_retries})")
                response = self.session.request(method, url, timeout=self.timeout, **kwargs)

                # Check for HTTP errors
                if not response.ok:
                    self._handle_http_error(response)

                # Parse JSON response
                try:
                    resp_json = response.json()
                except ValueError as e:
                    raise MinerUServiceError(f"Invalid JSON response: {response.text[:200]}")

                # Log trace_id for debugging
                trace_id = resp_json.get("trace_id", "")
                if trace_id:
                    self.logger.debug(f"API trace_id: {trace_id}")

                return resp_json  # Return full wrapper (caller unwraps)

            except (MinerUAuthError, MinerUQuotaError):
                # Non-retryable errors - raise immediately
                raise

            except requests.exceptions.Timeout:
                if attempt == max_retries - 1:
                    raise MinerUServiceError(f"Request timeout after {max_retries} attempts")
                wait_time = 2 ** attempt  # Exponential backoff: 1s, 2s, 4s
                self.logger.warning(f"Request timeout, retrying in {wait_time}s...")
                time.sleep(wait_time)

            except requests.exceptions.ConnectionError as e:
                if attempt == max_retries - 1:
                    raise MinerUServiceError(f"Connection failed: {e}")
                wait_time = 2 ** attempt
                self.logger.warning(f"Connection error, retrying in {wait_time}s...")
                time.sleep(wait_time)

            except MinerUServiceError as e:
                # Service errors (5xx) are retryable
                if attempt == max_retries - 1:
                    raise
                wait_time = 2 ** attempt
                self.logger.warning(f"Service error: {e}, retrying in {wait_time}s...")
                time.sleep(wait_time)

    # URL-Based Parsing Methods
    # =========================

    def create_extract_task(self, payload: dict) -> str:
        """Create extract task from PDF URL.

        Submits a PDF URL to MinerU API for asynchronous parsing. The API will
        download and process the PDF, returning a task_id for status polling.

        Args:
            payload: Request payload containing:
                - url (str, required): Public PDF URL
                - is_ocr (bool, optional): Enable OCR for scanned PDFs
                - enable_formula (bool, optional): Extract LaTeX formulas
                - enable_table (bool, optional): Detect table structures
                - language (str, optional): Document language hint

        Returns:
            task_id: String identifier for polling task status

        Raises:
            MinerUServiceError: If API returns error code != 0

        Example:
            >>> client = MinerUClient()
            >>> task_id = client.create_extract_task({
            ...     "url": "https://example.com/paper.pdf",
            ...     "is_ocr": False
            ... })
        """
        response = self._request_with_retry(
            "POST",
            f"{self.base_url}/api/v4/extract/task",
            json=payload
        )

        # Unwrap response wrapper and check code
        if response.get("code") != 0:
            error_code = response.get("code")
            error_msg = response.get("msg", "Unknown error")
            trace_id = response.get("trace_id", "")
            raise MinerUServiceError(
                f"API error {error_code}: {error_msg} (trace_id: {trace_id})"
            )

        task_id = response["data"]["task_id"]
        self.logger.info(f"Created extract task: {task_id}")
        return task_id

    def get_task(self, task_id: str) -> dict:
        """Get task status and results.

        Retrieves current status of a task. Does not block; caller should
        implement polling logic using poll_task().

        Args:
            task_id: Task identifier from create_extract_task()

        Returns:
            Unwrapped task data dict with keys:
                - task_id (str): Task identifier
                - state (str): One of ['pending', 'running', 'converting', 'done', 'failed']
                - err_msg (str): Error message if state='failed'
                - full_zip_url (str): Download URL when state='done'
                - extract_progress (dict, optional): Progress details during processing

        Raises:
            MinerUServiceError: If API returns error code != 0

        Example:
            >>> task_data = client.get_task("task-123")
            >>> if task_data["state"] == "done":
            ...     zip_url = task_data["full_zip_url"]
        """
        response = self._request_with_retry(
            "GET",
            f"{self.base_url}/api/v4/extract/task/{task_id}"
        )

        # Unwrap response wrapper and check code
        if response.get("code") != 0:
            error_code = response.get("code")
            error_msg = response.get("msg", "Unknown error")
            trace_id = response.get("trace_id", "")
            raise MinerUServiceError(
                f"API error {error_code}: {error_msg} (trace_id: {trace_id})"
            )

        return response["data"]

    def poll_task(
        self,
        task_id: str,
        timeout: int = 300,
        initial_interval: int = 5
    ) -> dict:
        """Poll task with exponential backoff until completion or timeout.

        Implements intelligent polling with exponential backoff (1.5x multiplier)
        starting at initial_interval and capping at 30s maximum.

        Backoff sequence: 5s → 7.5s → 11.25s → 16.87s → 25.3s → 30s (capped)

        Args:
            task_id: Task identifier from create_extract_task()
            timeout: Maximum seconds to wait (default: 300)
            initial_interval: Starting poll interval in seconds (default: 5)

        Returns:
            Task data dict when state='done', containing full_zip_url

        Raises:
            MinerUServiceError: When state='failed' or timeout exceeded

        Example:
            >>> task_id = client.create_extract_task({"url": "..."})
            >>> result = client.poll_task(task_id, timeout=300)
            >>> zip_url = result["full_zip_url"]
        """
        import time

        interval = initial_interval
        max_interval = 30
        start_time = time.time()

        self.logger.info(f"Polling task {task_id} (timeout: {timeout}s)")

        while time.time() - start_time < timeout:
            task_data = self.get_task(task_id)  # Already unwrapped
            state = task_data.get("state")

            # Terminal states
            if state == "done":
                elapsed = time.time() - start_time
                self.logger.info(f"Task {task_id} completed in {elapsed:.1f}s")
                return task_data

            elif state == "failed":
                err_msg = task_data.get("err_msg", "Unknown error")
                raise MinerUServiceError(f"Task {task_id} failed: {err_msg}")

            # Continue polling for: pending, running, converting
            progress = task_data.get("extract_progress", {})
            self.logger.debug(
                f"Task {task_id} state: {state}, progress: {progress}, "
                f"waiting {interval}s"
            )

            time.sleep(interval)
            interval = min(interval * 1.5, max_interval)  # Exponential backoff

        # Timeout exceeded
        elapsed = time.time() - start_time
        raise MinerUServiceError(
            f"Task {task_id} polling timeout after {elapsed:.1f}s (limit: {timeout}s)"
        )

    def download_extract_zip(
        self,
        full_zip_url: str,
        target_dir: Path,
        task_id: str
    ) -> Path:
        """Download and extract ZIP file with streaming and validation.

        Downloads result ZIP using chunked transfer to avoid memory issues with
        large files. Validates ZIP integrity before extraction and cleans up
        ZIP file after successful extraction.

        Args:
            full_zip_url: ZIP download URL from task result
            target_dir: Base directory for extraction
            task_id: Task ID for creating unique directory name

        Returns:
            Path to extracted directory (target_dir/extract_{task_id}/)

        Raises:
            MinerUServiceError: If download fails, ZIP is corrupted, or extraction fails

        Example:
            >>> result = client.poll_task(task_id)
            >>> extract_dir = client.download_extract_zip(
            ...     result["full_zip_url"],
            ...     Path("data/downloads"),
            ...     task_id
            ... )
        """
        import zipfile

        target_dir.mkdir(parents=True, exist_ok=True)
        zip_path = target_dir / f"extract_{task_id}.zip"

        self.logger.info(f"Downloading results for task {task_id}")

        # Track whether we need curl fallback
        use_curl_fallback = False
        
        # Try requests with SSL adapter first
        try:
            import ssl
            from requests.adapters import HTTPAdapter
            from urllib3.util.ssl_ import create_urllib3_context

            class TLSAdapter(HTTPAdapter):
                def init_poolmanager(self, *args, **kwargs):
                    ctx = create_urllib3_context()
                    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
                    kwargs['ssl_context'] = ctx
                    return super().init_poolmanager(*args, **kwargs)

            session = requests.Session()
            session.mount('https://', TLSAdapter())

            # Stream download with chunked transfer
            response = session.get(full_zip_url, stream=True, timeout=self.timeout)
            response.raise_for_status()

            with open(zip_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:  # Filter out keep-alive chunks
                        f.write(chunk)

            self.logger.info(f"Downloaded ZIP via requests: {zip_path} ({zip_path.stat().st_size} bytes)")

        except (requests.exceptions.SSLError, ssl.SSLError) as e:
            self.logger.warning(f"SSL error with requests, falling back to curl: {e}")
            use_curl_fallback = True

        except (requests.exceptions.ConnectionError, OSError) as e:
            # Handle DNS resolution failures, connection timeouts, and network errors
            error_str = str(e).lower()
            if any(keyword in error_str for keyword in ['name resolution', 'connection', 'timeout', 'network']):
                self.logger.warning(f"Network error with requests, falling back to curl: {e}")
                use_curl_fallback = True
            else:
                raise MinerUServiceError(f"Download failed: {e}")

        except requests.exceptions.RequestException as e:
            # For other request errors, raise immediately
            raise MinerUServiceError(f"Download failed: {e}")

        # Fallback to curl if needed
        if use_curl_fallback:
            try:
                import subprocess
                self.logger.info("Using curl fallback for download")

                # Build curl command with official recommended flags
                curl_cmd = [
                    "curl", "-o", str(zip_path),
                    "--tlsv1.2",           # TLS version as per official docs
                    "--noproxy", "*",      # Bypass proxy issues
                    "--retry", "3",        # Retry on transient failures
                    "--retry-delay", "2",  # Wait between retries
                    "--connect-timeout", "30",  # DNS resolution + connection timeout
                    "-L",                  # Follow redirects
                    "-v",                  # Verbose for debugging
                    full_zip_url
                ]

                # Optional: Use -k for SSL verification bypass if MINERU_TLS_INSECURE is set
                # (Only for debugging, not recommended for production)
                if os.getenv("MINERU_TLS_INSECURE") == "1":
                    curl_cmd.insert(1, "-k")
                    self.logger.warning("Using -k flag to skip SSL verification (MINERU_TLS_INSECURE=1)")

                result = subprocess.run(
                    curl_cmd,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout
                )

                if result.returncode != 0:
                    error_msg = result.stderr.lower()
                    if "could not resolve host" in error_msg or "name resolution" in error_msg:
                        raise MinerUServiceError(
                            f"DNS resolution failed for {full_zip_url}\n"
                            "Troubleshooting steps:\n"
                            "1. Check your internet connection\n"
                            "2. Try using a VPN or proxy if accessing from restricted networks\n"
                            "3. Test DNS manually: ping cdn-mineru.openxlab.org.cn\n"
                            "4. Try setting different DNS servers (e.g., 8.8.8.8, 1.1.1.1)\n"
                            f"5. Test download manually: curl -v --tlsv1.2 '{full_zip_url}'\n"
                            f"\nOriginal error: {result.stderr}"
                        )
                    raise MinerUServiceError(f"Curl download failed: {result.stderr}")

                self.logger.info(f"Downloaded ZIP via curl successfully: {zip_path} ({zip_path.stat().st_size} bytes)")

            except subprocess.TimeoutExpired:
                raise MinerUServiceError(f"Download timeout after {self.timeout}s")
            except FileNotFoundError:
                raise MinerUServiceError("curl command not found. Please install curl or fix SSL configuration.")
            except Exception as e:
                raise MinerUServiceError(f"Curl download failed: {e}")

        # Validate ZIP integrity
        if not zipfile.is_zipfile(zip_path):
            raise MinerUServiceError(
                f"Downloaded file is not a valid ZIP: {zip_path}"
            )

        # Extract to unique directory
        extract_dir = target_dir / f"extract_{task_id}"
        try:
            with zipfile.ZipFile(zip_path, "r") as zip_ref:
                zip_ref.extractall(extract_dir)
                file_count = len(zip_ref.namelist())

            self.logger.info(
                f"Extracted {file_count} files to {extract_dir}"
            )

        except zipfile.BadZipFile as e:
            raise MinerUServiceError(f"ZIP extraction failed: {e}")

        finally:
            # Clean up ZIP file
            if zip_path.exists():
                zip_path.unlink()

        return extract_dir

    # File Upload Methods
    # ===================

    def apply_upload_urls(self, files: list, **options) -> dict:
        """Request presigned S3 upload URLs for local files.

        Initiates batch upload workflow by requesting presigned URLs from
        MinerU API. URLs expire after 24 hours.

        Args:
            files: List of file metadata dicts containing:
                - name (str): Name of the PDF file
                - is_ocr (bool, optional): Enable OCR
                - data_id (str, optional): Business data ID
            **options: Optional processing parameters:
                - enable_formula (bool): Extract LaTeX formulas (default: True)
                - enable_table (bool): Detect tables (default: True)
                - language (str): Document language (default: "ch")

        Returns:
            Dict containing:
                - batch_id (str): Batch identifier for subsequent operations
                - file_urls (List[str]): Presigned S3 URLs for PUT uploads

        Raises:
            MinerUServiceError: If API returns error or file exceeds size limits

        Example:
            >>> client = MinerUClient()
            >>> upload_data = client.apply_upload_urls([
            ...     {"name": "paper.pdf", "is_ocr": False}
            ... ])
            >>> batch_id = upload_data["batch_id"]
            >>> presigned_urls = upload_data["file_urls"]
        """
        # Build request payload according to official API spec
        payload = {
            "enable_formula": options.get("enable_formula", True),
            "enable_table": options.get("enable_table", True),
            "language": options.get("language", "ch"),
            "files": files
        }

        response = self._request_with_retry(
            "POST",
            f"{self.base_url}/api/v4/file-urls/batch",
            json=payload
        )

        # Unwrap response wrapper
        if response.get("code") != 0:
            error_code = response.get("code")
            error_msg = response.get("msg", "Unknown error")
            trace_id = response.get("trace_id", "")
            raise MinerUServiceError(
                f"API error {error_code}: {error_msg} (trace_id: {trace_id})"
            )

        upload_data = response["data"]
        batch_id = upload_data["batch_id"]
        url_count = len(upload_data["file_urls"])
        self.logger.info(f"Received {url_count} presigned URLs for batch {batch_id}")
        return upload_data

    def upload_file(self, presigned_url: str, file_path: Path) -> None:
        """Upload file to presigned S3 URL.

        Uploads local PDF file to S3 using PUT request. Must complete before
        presigned URL expires (24 hours from generation).

        Handles SSL/TLS errors as per official documentation by:
        1. Setting TLS version to 1.2 or higher
        2. Falling back to curl command if requests fails

        Args:
            presigned_url: Presigned S3 URL from apply_upload_urls()
            file_path: Path to local PDF file

        Raises:
            MinerUServiceError: If upload fails or file is not readable

        Example:
            >>> upload_data = client.apply_upload_urls([...])
            >>> client.upload_file(
            ...     upload_data["file_urls"][0],
            ...     Path("paper.pdf")
            ... )
        """
        if not file_path.exists():
            raise MinerUServiceError(f"File not found: {file_path}")

        if not file_path.is_file():
            raise MinerUServiceError(f"Not a file: {file_path}")

        file_size = file_path.stat().st_size
        self.logger.info(f"Uploading {file_path.name} ({file_size} bytes)")

        # Try requests with SSL adapter first
        try:
            import ssl
            from requests.adapters import HTTPAdapter
            from urllib3.util.ssl_ import create_urllib3_context

            # Create custom SSL context for TLS 1.2+
            class TLSAdapter(HTTPAdapter):
                def init_poolmanager(self, *args, **kwargs):
                    ctx = create_urllib3_context()
                    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
                    kwargs['ssl_context'] = ctx
                    return super().init_poolmanager(*args, **kwargs)

            session = requests.Session()
            session.mount('https://', TLSAdapter())

            with open(file_path, "rb") as f:
                # Do NOT add custom headers - presigned URLs include signature
                # that would be invalidated by extra headers not in the signature
                response = session.put(
                    presigned_url,
                    data=f,
                    timeout=self.upload_timeout
                )

            if not response.ok:
                raise MinerUServiceError(
                    f"Upload failed ({response.status_code}): {response.text[:200]}"
                )

            self.logger.info(f"Uploaded {file_path.name} successfully")
            return

        except (requests.exceptions.SSLError, ssl.SSLError) as e:
            self.logger.warning(f"SSL error with requests, falling back to curl: {e}")
            # Fall through to curl fallback

        except (requests.exceptions.ConnectionError, OSError) as e:
            # Handle DNS resolution failures, connection timeouts, and network errors
            # These can often be bypassed by curl with different network settings
            error_str = str(e).lower()
            if any(keyword in error_str for keyword in ['name resolution', 'connection', 'timeout', 'network']):
                self.logger.warning(f"Network error with requests, falling back to curl: {e}")
                # Fall through to curl fallback
            else:
                raise MinerUServiceError(f"Upload error: {e}")

        except Exception as e:
            # For other non-retryable errors, raise immediately
            raise MinerUServiceError(f"Upload error: {e}")

        # Fallback to curl (as recommended by official docs)
        try:
            import subprocess
            self.logger.info(f"Using curl fallback for upload")

            # Build curl command with official recommended flags
            curl_cmd = [
                "curl", "-X", "PUT", "-T", str(file_path),
                "--tlsv1.2",           # TLS version as per official docs
                "--noproxy", "*",      # Bypass proxy issues
                "--retry", "3",        # Retry on transient failures
                "--retry-delay", "2",  # Wait between retries
                "--connect-timeout", "30",  # DNS resolution + connection timeout
                "-L",                  # Follow redirects
                "-v",                  # Verbose for debugging
                presigned_url
            ]
            
            # Optional: Use -k for SSL verification bypass if MINERU_TLS_INSECURE is set
            if os.getenv("MINERU_TLS_INSECURE") == "1":
                curl_cmd.insert(1, "-k")
                self.logger.warning("Using -k flag to skip SSL verification (MINERU_TLS_INSECURE=1)")
            
            result = subprocess.run(
                curl_cmd,
                capture_output=True,
                text=True,
                timeout=self.upload_timeout
            )

            if result.returncode != 0:
                error_msg = result.stderr.lower()
                if "could not resolve host" in error_msg or "name resolution" in error_msg:
                    raise MinerUServiceError(
                        "DNS resolution failed for Aliyun OSS upload\n"
                        "Troubleshooting steps:\n"
                        "1. Check your internet connection\n"
                        "2. Try using a VPN or proxy if accessing from mainland China\n"
                        "3. Test DNS manually: ping mineru.oss-cn-shanghai.aliyuncs.com\n"
                        "4. Try setting different DNS servers (e.g., 8.8.8.8, 1.1.1.1)\n"
                        "5. Check if Aliyun OSS is accessible from your network\n"
                        f"\nOriginal error: {result.stderr[:200]}"
                    )
                raise MinerUServiceError(
                    f"curl upload failed (exit {result.returncode}): {result.stderr[:200]}"
                )

            self.logger.info(f"Uploaded {file_path.name} successfully via curl")

        except FileNotFoundError:
            raise MinerUServiceError(
                "curl not found. Install curl or fix SSL/TLS configuration. "
                "See: https://github.com/opendatalab/MinerU/blob/master/docs/README_API.md"
            )
        except subprocess.TimeoutExpired:
            raise MinerUServiceError(f"curl upload timeout after {self.upload_timeout}s")
        except Exception as e:
            raise MinerUServiceError(f"curl upload error: {e}")

    def create_extract_batch(self, batch_id: str, payload: dict) -> str:
        """Create batch extract task after files are uploaded.

        Initiates batch processing of files previously uploaded via presigned URLs.
        Must be called after all files in the batch have been uploaded to S3.

        Args:
            batch_id: Batch identifier from apply_upload_urls()
            payload: Processing parameters:
                - is_ocr (bool, optional): Enable OCR for scanned PDFs
                - enable_formula (bool, optional): Extract LaTeX formulas
                - enable_table (bool, optional): Detect table structures
                - language (str, optional): Document language hint

        Returns:
            batch_id: Same batch identifier for polling status

        Raises:
            MinerUServiceError: If API returns error

        Example:
            >>> upload_data = client.apply_upload_urls([...])
            >>> # ... upload files ...
            >>> batch_id = client.create_extract_batch(
            ...     upload_data["batch_id"],
            ...     {"is_ocr": False}
            ... )
        """
        response = self._request_with_retry(
            "POST",
            f"{self.base_url}/api/v4/extract/task/batch",
            json={"batch_id": batch_id, **payload}
        )

        # Unwrap response wrapper
        if response.get("code") != 0:
            error_code = response.get("code")
            error_msg = response.get("msg", "Unknown error")
            trace_id = response.get("trace_id", "")
            raise MinerUServiceError(
                f"API error {error_code}: {error_msg} (trace_id: {trace_id})"
            )

        result_batch_id = response["data"]["batch_id"]
        self.logger.info(f"Created batch extract task: {result_batch_id}")
        return result_batch_id

    def poll_batch(
        self,
        batch_id: str,
        timeout: int = 600,
        initial_interval: int = 10
    ) -> dict:
        """Poll batch status with exponential backoff until all files complete.

        Polls batch status, checking that all files reach terminal state
        (done or failed). Uses exponential backoff similar to poll_task().

        Args:
            batch_id: Batch identifier from create_extract_batch()
            timeout: Maximum seconds to wait (default: 600 for batches)
            initial_interval: Starting poll interval (default: 10s for batches)

        Returns:
            Batch data dict containing:
                - batch_id (str): Batch identifier
                - extract_result (List[dict]): Results for each file with keys:
                    - file_name (str): Original filename
                    - state (str): 'done' or 'failed'
                    - full_zip_url (str): Download URL when state='done'
                    - err_msg (str): Error message when state='failed'

        Raises:
            MinerUServiceError: If any file fails, timeout exceeded, or API error

        Example:
            >>> batch_id = client.create_extract_batch(...)
            >>> results = client.poll_batch(batch_id, timeout=600)
            >>> for result in results["extract_result"]:
            ...     if result["state"] == "done":
            ...         print(f"Success: {result['full_zip_url']}")
        """
        import time

        interval = initial_interval
        max_interval = 30
        start_time = time.time()

        self.logger.info(f"Polling batch {batch_id} (timeout: {timeout}s)")

        while time.time() - start_time < timeout:
            response = self._request_with_retry(
                "GET",
                f"{self.base_url}/api/v4/extract-results/batch/{batch_id}"
            )

            # Unwrap response wrapper
            if response.get("code") != 0:
                error_code = response.get("code")
                error_msg = response.get("msg", "Unknown error")
                trace_id = response.get("trace_id", "")
                raise MinerUServiceError(
                    f"API error {error_code}: {error_msg} (trace_id: {trace_id})"
                )

            batch_data = response["data"]
            extract_results = batch_data.get("extract_result", [])

            # Check if all files have reached terminal state
            terminal_states = {"done", "failed"}
            all_terminal = all(
                r.get("state") in terminal_states for r in extract_results
            )

            if all_terminal:
                # Check for any failures
                failed = [r for r in extract_results if r.get("state") == "failed"]

                if failed:
                    err_msgs = [
                        f"{r['file_name']}: {r.get('err_msg', 'Unknown error')}"
                        for r in failed
                    ]
                    raise MinerUServiceError(
                        f"Batch {batch_id} has {len(failed)} failures: {'; '.join(err_msgs)}"
                    )

                # All files succeeded
                elapsed = time.time() - start_time
                file_count = len(extract_results)
                self.logger.info(
                    f"Batch {batch_id} completed {file_count} files in {elapsed:.1f}s"
                )
                return batch_data

            # Still processing - log progress
            done_count = sum(1 for r in extract_results if r.get("state") == "done")
            total_count = len(extract_results)
            self.logger.debug(
                f"Batch {batch_id} progress: {done_count}/{total_count} done, "
                f"waiting {interval}s"
            )

            time.sleep(interval)
            interval = min(interval * 1.5, max_interval)

        # Timeout exceeded
        elapsed = time.time() - start_time
        raise MinerUServiceError(
            f"Batch {batch_id} polling timeout after {elapsed:.1f}s (limit: {timeout}s)"
        )

    # Convenience Methods
    # ===================

    def get_extract_json(self, task_data: dict) -> dict:
        """Extract JSON content from completed task results.

        High-level convenience method that downloads, extracts, and parses
        JSON content from a completed MinerU task. Handles the full workflow
        of downloading the ZIP, extracting it, finding the JSON file, and
        parsing it.

        Args:
            task_data: Task data dict from poll_task() or get_task() containing:
                - state (str): Must be "done"
                - full_zip_url (str): ZIP download URL
                - task_id (str): Task identifier for directory naming

        Returns:
            Parsed JSON content as Python dict. Structure depends on MinerU
            output format, typically includes page-level content with layout info.

        Raises:
            ValueError: If task state is not "done"
            MinerUServiceError: If full_zip_url missing, download fails, ZIP invalid,
                              or no JSON file found in extracted results

        Example:
            >>> task_id = client.create_extract_task({"url": "https://example.com/paper.pdf"})
            >>> result = client.poll_task(task_id)
            >>> json_data = client.get_extract_json(result)
            >>> pages = json_data["pages"]
        """
        import json

        # Validate task is completed
        state = task_data.get("state")
        if state != "done":
            raise ValueError(
                f"Task not done: state={state}. "
                f"Call poll_task() first to wait for completion."
            )

        # Validate ZIP URL is present
        full_zip_url = task_data.get("full_zip_url")
        if not full_zip_url:
            raise MinerUServiceError(
                "No full_zip_url in task results. "
                "Task may have failed or response is malformed."
            )

        task_id = task_data.get("task_id", "unknown")
        self.logger.info(f"Extracting JSON from task {task_id}")

        # Download and extract ZIP
        extract_dir = self.download_extract_zip(
            full_zip_url,
            self.download_dir,
            task_id
        )

        # Find JSON file (recursive search for nested structures)
        json_files = list(extract_dir.glob("**/*.json"))

        if not json_files:
            raise MinerUServiceError(
                f"No JSON file found in extracted results: {extract_dir}"
            )

        # Parse first JSON file found
        json_path = json_files[0]
        self.logger.info(f"Parsing JSON from {json_path.name}")

        try:
            with open(json_path, "r", encoding="utf-8") as f:
                json_data = json.load(f)
                self.logger.info(f"Successfully parsed JSON ({len(json_data)} top-level keys)")
                return json_data

        except json.JSONDecodeError as e:
            raise MinerUServiceError(f"Invalid JSON in {json_path.name}: {e}")
        except OSError as e:
            raise MinerUServiceError(f"Error reading {json_path.name}: {e}")
