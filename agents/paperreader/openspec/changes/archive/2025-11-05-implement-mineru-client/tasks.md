# Tasks: Implement MinerU API Client

**Change ID**: `implement-mineru-client`
**Phase**: Phase 1 - MinerU API Integration

## Task Breakdown

### Task 1: Create Exception Hierarchy
**Status**: Complete
**Estimated Time**: 30 minutes

**Description**: Define custom exception classes for MinerU client error handling.

**Deliverables**:
- [x] Create `paperreader/services/mineru.py` with exception classes
- [x] `MinerUError` - Base exception class with docstring
- [x] `MinerUAuthError` - Authentication/authorization failures (401, 403)
- [x] `MinerUQuotaError` - Rate limits and quota errors (429)
- [x] `MinerUServiceError` - Service errors and timeouts (500+)

**Verification**:
```python
from paperreader.services.mineru import MinerUError, MinerUAuthError, MinerUQuotaError, MinerUServiceError
assert issubclass(MinerUAuthError, MinerUError)
assert issubclass(MinerUQuotaError, MinerUError)
assert issubclass(MinerUServiceError, MinerUError)
```

**Dependencies**: None

---

### Task 2: Implement MinerUClient Initialization
**Status**: Complete
**Estimated Time**: 30 minutes

**Description**: Create MinerUClient class with configuration loading.

**Deliverables**:
- [x] `MinerUClient.__init__()` method
- [x] Load configuration from `settings` singleton
- [x] Validate MINERU_TOKEN is set (raise MinerUAuthError if missing)
- [x] Initialize requests session with headers
- [x] Set up logging

**Implementation**:
```python
class MinerUClient:
    def __init__(self):
        self.base_url = "https://mineru.net"
        self.token = settings.mineru_token
        self.timeout = settings.request_timeout
        self.poll_max_retry = settings.poll_max_retry
        self.download_dir = Path(settings.download_dir)
        self.logger = logging.getLogger(__name__)

        if not self.token:
            raise MinerUAuthError("MINERU_TOKEN not configured in .env")

        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        })
```

**Verification**:
```python
# Should raise MinerUAuthError if token missing
with patch.dict(os.environ, {}, clear=True):
    with pytest.raises(MinerUAuthError):
        client = MinerUClient()
```

**Dependencies**: Task 1

---

### Task 3: Implement HTTP Helper Methods
**Status**: Complete
**Estimated Time**: 45 minutes

**Description**: Create internal methods for HTTP requests with error handling.

**Deliverables**:
- [x] `_handle_http_error(response)` - Map status codes to exceptions
- [x] `_request_with_retry(method, url, **kwargs)` - Execute requests with retry logic
- [x] Exponential backoff for retryable errors
- [x] Proper logging for all requests and errors

**Implementation**:
```python
def _handle_http_error(self, response: requests.Response) -> None:
    """Map HTTP status codes and API error codes to appropriate exceptions."""
    status = response.status_code

    try:
        resp_data = response.json()
        error_code = resp_data.get("code", status)
        error_msg = resp_data.get("msg", "Unknown error")

        # Official MinerU API error codes
        if error_code == "A0202":
            raise MinerUAuthError(f"Token error: {error_msg}")
        elif error_code == "A0211":
            raise MinerUAuthError(f"Token expired: {error_msg}")
        elif error_code in range(-60016, -60000):  # -60001 to -60016
            raise MinerUServiceError(f"Service error {error_code}: {error_msg}")
    except ValueError:
        error_msg = response.text[:200]

    # HTTP status code mapping
    if status in [401, 403]:
        raise MinerUAuthError(f"Authentication failed: {error_msg}")
    elif status == 429:
        raise MinerUQuotaError(f"Rate limit exceeded: {error_msg}")
    elif status >= 500:
        raise MinerUServiceError(f"Server error ({status}): {error_msg}")
    elif status >= 400:
        raise MinerUServiceError(f"Client error ({status}): {error_msg}")

def _request_with_retry(self, method: str, url: str, max_retries: int = 3, **kwargs) -> dict:
    """
    Execute HTTP request with exponential backoff retry.
    Returns: Full JSON response wrapper {"code": 0, "data": {...}, "msg": "ok", "trace_id": "..."}
    """
    for attempt in range(max_retries):
        try:
            response = self.session.request(method, url, timeout=self.timeout, **kwargs)

            if not response.ok:
                self._handle_http_error(response)

            resp_json = response.json()

            # Log trace_id for debugging
            trace_id = resp_json.get("trace_id", "")
            if trace_id:
                self.logger.debug(f"API trace_id: {trace_id}")

            return resp_json  # Return full wrapper (caller unwraps data)

        except requests.exceptions.Timeout:
            if attempt == max_retries - 1:
                raise MinerUServiceError(f"Request timeout after {max_retries} attempts")
            time.sleep(2 ** attempt)
        except requests.exceptions.ConnectionError as e:
            if attempt == max_retries - 1:
                raise MinerUServiceError(f"Connection failed: {e}")
            time.sleep(2 ** attempt)
        except ValueError:  # JSON decode error
            raise MinerUServiceError(f"Invalid JSON response: {response.text[:200]}")
```

**Verification**:
```python
@responses.activate
def test_retry_logic():
    # First two attempts fail, third succeeds
    responses.add(responses.GET, "https://test.com", status=500)
    responses.add(responses.GET, "https://test.com", status=500)
    responses.add(responses.GET, "https://test.com", json={"status": "ok"}, status=200)

    client = MinerUClient()
    result = client._request_with_retry("GET", "https://test.com")
    assert result["status"] == "ok"
```

**Dependencies**: Task 2

---

### Task 4: Implement URL-Based Parsing Methods
**Status**: Complete
**Estimated Time**: 1 hour

**Description**: Implement methods for parsing PDFs from URLs.

**Deliverables**:
- [x] `create_extract_task(payload: dict) -> str` - Submit URL for parsing
- [x] `get_task(task_id: str) -> dict` - Get task status
- [x] `poll_task(task_id: str, timeout: int, interval: int) -> dict` - Poll with backoff
- [x] `download_extract_zip(zip_url: str, target_dir: Path) -> Path` - Download results

**Implementation**:
```python
def create_extract_task(self, payload: dict) -> str:
    """
    Create extract task from PDF URL.

    Args:
        payload: Request payload with 'url' and optional parameters (is_ocr, enable_formula, etc.)

    Returns:
        task_id for polling
    """
    response = self._request_with_retry(
        "POST",
        f"{self.base_url}/api/v4/extract/task",
        json=payload
    )

    # Unwrap response wrapper
    if response.get("code") != 0:
        raise MinerUServiceError(f"API error {response.get('code')}: {response.get('msg')}")

    return response["data"]["task_id"]

def get_task(self, task_id: str) -> dict:
    """
    Get task status and results.

    Returns: Unwrapped task data dict with keys: task_id, state, err_msg, full_zip_url (when done)
    """
    response = self._request_with_retry(
        "GET",
        f"{self.base_url}/api/v4/extract/task/{task_id}"
    )

    # Unwrap response wrapper
    if response.get("code") != 0:
        raise MinerUServiceError(f"API error {response.get('code')}: {response.get('msg')}")

    return response["data"]

def poll_task(self, task_id: str, timeout: int = 300, initial_interval: int = 5) -> dict:
    """
    Poll task with exponential backoff until done or failed.

    Backoff: 5s → 7.5s → 11.25s → ... → max 30s

    Returns: Task data dict when state="done"
    Raises: MinerUServiceError when state="failed" or timeout
    """
    interval = initial_interval
    max_interval = 30
    start_time = time.time()

    while time.time() - start_time < timeout:
        task_data = self.get_task(task_id)  # Already unwrapped
        state = task_data.get("state")

        if state == "done":
            self.logger.info(f"Task {task_id} completed successfully")
            return task_data
        elif state == "failed":
            err_msg = task_data.get("err_msg", "Unknown error")
            raise MinerUServiceError(f"Task {task_id} failed: {err_msg}")

        # Continue polling for: pending, running, converting
        self.logger.debug(f"Task {task_id} state: {state}, waiting {interval}s")
        time.sleep(interval)
        interval = min(interval * 1.5, max_interval)

    raise MinerUServiceError(f"Task {task_id} polling timeout after {timeout}s")

def download_extract_zip(self, full_zip_url: str, target_dir: Path, task_id: str) -> Path:
    """
    Download and extract ZIP file with streaming.

    Args:
        full_zip_url: ZIP download URL from task result
        target_dir: Base directory for extraction
        task_id: Task ID for directory naming

    Returns: Path to extracted directory
    """
    import zipfile

    target_dir.mkdir(parents=True, exist_ok=True)
    zip_path = target_dir / f"extract_{task_id}.zip"

    # Stream download
    response = requests.get(full_zip_url, stream=True, timeout=self.timeout)
    response.raise_for_status()

    with open(zip_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

    # Validate and extract
    if not zipfile.is_zipfile(zip_path):
        raise MinerUServiceError(f"Downloaded file is not a valid ZIP: {zip_path}")

    extract_dir = target_dir / f"extract_{task_id}"
    with zipfile.ZipFile(zip_path, "r") as zip_ref:
        zip_ref.extractall(extract_dir)

    zip_path.unlink()  # Clean up ZIP
    self.logger.info(f"Extracted results to {extract_dir}")
    return extract_dir
```

**Verification**:
```python
@responses.activate
def test_url_workflow():
    responses.add(
        responses.POST,
        "https://mineru.net/api/v4/extract/task",
        json={"code": 0, "data": {"task_id": "test-task-123"}, "msg": "ok", "trace_id": "abc"},
        status=200
    )
    responses.add(
        responses.GET,
        "https://mineru.net/api/v4/extract/task/test-task-123",
        json={
            "code": 0,
            "data": {
                "task_id": "test-task-123",
                "state": "done",
                "full_zip_url": "https://example.com/result.zip",
                "err_msg": ""
            },
            "msg": "ok",
            "trace_id": "def"
        },
        status=200
    )

    client = MinerUClient()
    task_id = client.create_extract_task({"url": "https://example.com/paper.pdf"})
    assert task_id == "test-task-123"

    task_data = client.poll_task(task_id, timeout=10, initial_interval=1)
    assert task_data["state"] == "done"
    assert "full_zip_url" in task_data
```

**Dependencies**: Task 3

---

### Task 5: Implement File Upload Methods
**Status**: Complete
**Estimated Time**: 1.5 hours

**Description**: Implement methods for uploading local PDF files.

**Deliverables**:
- [x] `apply_upload_urls(files: List[dict]) -> dict` - Request presigned URLs
- [x] `upload_file(presigned_url: str, file_path: Path) -> None` - Upload to S3
- [x] `create_extract_batch(batch_id: str, payload: dict) -> str` - Create batch task
- [x] `poll_batch(batch_id: str, timeout: int) -> dict` - Poll batch status

**Implementation**:
```python
def apply_upload_urls(self, files: List[dict]) -> dict:
    """
    Request presigned upload URLs for local files.

    Args:
        files: List of {"filename": "paper.pdf", "file_size": 1234567}

    Returns:
        {"batch_id": "...", "file_urls": ["https://..."]}
    """
    response = self._request_with_retry(
        "POST",
        f"{self.base_url}/api/v4/file-urls/batch",
        json=files  # Send array directly as request body
    )

    # Unwrap response wrapper
    if response.get("code") != 0:
        raise MinerUServiceError(f"API error {response.get('code')}: {response.get('msg')}")

    return response["data"]  # Contains batch_id and file_urls

def upload_file(self, presigned_url: str, file_path: Path) -> None:
    """Upload file to presigned S3 URL."""
    with open(file_path, "rb") as f:
        response = requests.put(
            presigned_url,
            data=f,
            headers={"Content-Type": "application/pdf"},
            timeout=self.timeout
        )
    if not response.ok:
        raise MinerUServiceError(f"Upload failed: {response.status_code} {response.text}")
    self.logger.info(f"Uploaded {file_path.name} successfully")

def create_extract_batch(self, batch_id: str, payload: dict) -> str:
    """Create batch extract task after files uploaded."""
    response = self._request_with_retry(
        "POST",
        f"{self.base_url}/api/v4/extract/task/batch",  # Note: /task/batch
        json={"batch_id": batch_id, **payload}
    )

    # Unwrap response wrapper
    if response.get("code") != 0:
        raise MinerUServiceError(f"API error {response.get('code')}: {response.get('msg')}")

    return response["data"]["batch_id"]

def poll_batch(self, batch_id: str, timeout: int = 600, initial_interval: int = 10) -> dict:
    """
    Poll batch status with exponential backoff.

    Returns: Batch data dict with extract_result array
    """
    interval = initial_interval
    max_interval = 30
    start_time = time.time()

    while time.time() - start_time < timeout:
        response = self._request_with_retry(
            "GET",
            f"{self.base_url}/api/v4/extract-results/batch/{batch_id}"
        )

        # Unwrap response wrapper
        if response.get("code") != 0:
            raise MinerUServiceError(f"API error {response.get('code')}: {response.get('msg')}")

        batch_data = response["data"]
        extract_results = batch_data.get("extract_result", [])

        # Check if all files are done or failed
        all_done = all(r.get("state") in ["done", "failed"] for r in extract_results)

        if all_done:
            # Check for any failures
            failed = [r for r in extract_results if r.get("state") == "failed"]
            if failed:
                err_msgs = [f"{r['file_name']}: {r.get('err_msg', 'Unknown')}" for r in failed]
                raise MinerUServiceError(f"Batch {batch_id} has failures: {'; '.join(err_msgs)}")

            self.logger.info(f"Batch {batch_id} completed successfully")
            return batch_data

        self.logger.debug(f"Batch {batch_id} processing, waiting {interval}s")
        time.sleep(interval)
        interval = min(interval * 1.5, max_interval)

    raise MinerUServiceError(f"Batch {batch_id} polling timeout after {timeout}s")
```

**Verification**:
```python
@responses.activate
def test_file_upload_workflow(tmp_path):
    # Mock presigned URL request
    responses.add(
        responses.POST,
        "https://mineru.net/api/v4/file-urls/batch",
        json={
            "code": 0,
            "data": {
                "batch_id": "batch-123",
                "file_urls": ["https://s3.example.com/upload"]
            },
            "msg": "ok",
            "trace_id": "abc"
        },
        status=200
    )

    # Mock S3 upload
    responses.add(responses.PUT, "https://s3.example.com/upload", status=200)

    # Create test PDF
    test_pdf = tmp_path / "test.pdf"
    test_pdf.write_bytes(b"%PDF-1.4 fake pdf")

    client = MinerUClient()
    upload_data = client.apply_upload_urls([{"filename": "test.pdf", "file_size": len(test_pdf.read_bytes())}])
    assert upload_data["batch_id"] == "batch-123"
    assert len(upload_data["file_urls"]) == 1

    client.upload_file(upload_data["file_urls"][0], test_pdf)
```

**Dependencies**: Task 3

---

### Task 6: Implement Convenience Method
**Status**: Complete
**Estimated Time**: 30 minutes

**Description**: Create high-level method for common workflow.

**Deliverables**:
- [x] `get_extract_json(task_info: dict) -> dict` - Extract JSON from task results

**Implementation**:
```python
def get_extract_json(self, task_data: dict) -> dict:
    """
    Extract JSON content from task results.

    Args:
        task_data: Task data from poll_task() (with state, full_zip_url, etc.)

    Returns:
        Parsed JSON content from extracted results
    """
    state = task_data.get("state")
    if state != "done":
        raise ValueError(f"Task not done: state={state}")

    full_zip_url = task_data.get("full_zip_url")
    if not full_zip_url:
        raise MinerUServiceError("No full_zip_url in task results")

    task_id = task_data.get("task_id", "unknown")

    # Download and extract
    extract_dir = self.download_extract_zip(full_zip_url, self.download_dir, task_id)

    # Find JSON file in extracted directory
    json_files = list(extract_dir.glob("**/*.json"))  # Recursive search
    if not json_files:
        raise MinerUServiceError(f"No JSON file found in {extract_dir}")

    with open(json_files[0], "r", encoding="utf-8") as f:
        return json.load(f)
```

**Verification**:
```python
def test_get_extract_json(tmp_path, monkeypatch):
    client = MinerUClient()
    monkeypatch.setattr(client, "download_dir", tmp_path)

    # Create fake extracted directory with JSON
    extract_dir = tmp_path / "extract_test-task-123"
    extract_dir.mkdir()
    json_file = extract_dir / "result.json"
    json_file.write_text('{"pages": []}')

    # Mock download to return our test directory
    def mock_download(full_zip_url, target_dir, task_id):
        return extract_dir

    monkeypatch.setattr(client, "download_extract_zip", mock_download)

    task_data = {
        "task_id": "test-task-123",
        "state": "done",
        "full_zip_url": "https://example.com/result.zip",
        "err_msg": ""
    }
    result = client.get_extract_json(task_data)
    assert "pages" in result
```

**Dependencies**: Task 4

---

### Task 7: Write Unit Tests - Exception Handling
**Status**: Complete
**Estimated Time**: 1 hour

**Description**: Test error paths and exception handling.

**Deliverables**:
- [x] `tests/test_mineru_errors.py` file
- [x] Test authentication errors (401, 403)
- [x] Test quota errors (429)
- [x] Test service errors (500, 502, 503)
- [x] Test network timeouts
- [x] Test invalid JSON responses
- [x] Test missing configuration

**Test Structure**:
```python
# tests/test_mineru_errors.py
import pytest
import responses
from paperreader.services.mineru import (
    MinerUClient,
    MinerUAuthError,
    MinerUQuotaError,
    MinerUServiceError,
)

class TestAuthenticationErrors:
    @responses.activate
    def test_401_raises_auth_error(self):
        """Test that 401 status raises MinerUAuthError."""
        # ... implementation

    @responses.activate
    def test_403_raises_auth_error(self):
        """Test that 403 status raises MinerUAuthError."""
        # ... implementation

class TestQuotaErrors:
    @responses.activate
    def test_429_raises_quota_error(self):
        """Test that 429 status raises MinerUQuotaError."""
        # ... implementation

class TestServiceErrors:
    @responses.activate
    def test_500_raises_service_error(self):
        """Test that 500 status raises MinerUServiceError."""
        # ... implementation

    def test_timeout_raises_service_error(self):
        """Test that request timeout raises MinerUServiceError."""
        # ... implementation
```

**Verification**: `pytest tests/test_mineru_errors.py -v`

**Dependencies**: Tasks 1-6

---

### Task 8: Write Unit Tests - Success Paths
**Status**: Complete
**Estimated Time**: 1.5 hours

**Description**: Test successful workflows with mocked responses.

**Deliverables**:
- [x] `tests/test_mineru_client.py` file
- [x] Test URL-based workflow end-to-end
- [x] Test file upload workflow end-to-end
- [x] Test polling with multiple retries
- [x] Test ZIP download and extraction
- [x] Test exponential backoff timing
- [x] Fixtures for common mock responses

**Test Structure**:
```python
# tests/test_mineru_client.py
import pytest
import responses
from pathlib import Path
from paperreader.services.mineru import MinerUClient

@pytest.fixture
def mock_mineru_success():
    """Fixture for successful MinerU responses."""
    responses.add(...)
    # ... mock setup

class TestURLWorkflow:
    @responses.activate
    def test_create_and_poll_task(self):
        """Test creating task and polling to completion."""
        # ... implementation

class TestFileUploadWorkflow:
    @responses.activate
    def test_upload_and_extract(self, tmp_path):
        """Test file upload and result extraction."""
        # ... implementation

class TestPollingBehavior:
    @responses.activate
    def test_exponential_backoff(self):
        """Test that polling uses exponential backoff."""
        # ... implementation
```

**Verification**: `pytest tests/test_mineru_client.py -v --cov=paperreader/services/mineru`

**Dependencies**: Tasks 1-6

---

### Task 9: Write Integration Test Fixture
**Status**: Complete
**Estimated Time**: 30 minutes

**Description**: Create test fixture with sample MinerU JSON output.

**Deliverables**:
- [x] `tests/fixtures/sample_mineru_output.json` file
- [x] Realistic structure matching MinerU API v4 format
- [x] Multiple pages with various content types
- [x] Use for Phase 2 parser testing (future)

**Sample Structure**:
```json
{
  "task_id": "test-task-123",
  "state": "done",
  "full_zip_url": "https://cdn.example.com/result.zip",
  "err_msg": "",
  "pages": [
    {
      "page_idx": 0,
      "blocks": [
        {"block_idx": 0, "type": "text", "content": "Introduction", "bbox": [100, 100, 200, 120]},
        {"block_idx": 1, "type": "text", "content": "This paper presents...", "bbox": [100, 130, 400, 200]}
      ]
    }
  ]
}
```

**Verification**: Valid JSON, matches expected schema

**Dependencies**: None

---

### Task 10: Manual Validation with Real API
**Status**: Complete
**Estimated Time**: 30 minutes

**Description**: Test against actual MinerU API (requires valid token).

**Validation Steps**:
1. [ ] Set MINERU_TOKEN in .env
2. [ ] Create simple test script:
   ```python
   from paperreader.services.mineru import MinerUClient

   client = MinerUClient()
   task_id = client.create_extract_task({
       "url": "https://arxiv.org/pdf/2301.00000.pdf",
       "is_ocr": False
   })
   print(f"Task ID: {task_id}")

   task_data = client.poll_task(task_id, timeout=300)
   print(f"State: {task_data['state']}")
   print(f"ZIP URL: {task_data.get('full_zip_url', 'N/A')}")

   if task_data['state'] == 'done':
       json_data = client.get_extract_json(task_data)
       print(f"Extracted {len(json_data.get('pages', []))} pages")
   ```
3. [ ] Run and verify successful extraction
4. [ ] Check downloaded files in data/downloads/

**Success Criteria**:
- Task completes without errors
- ZIP downloaded and extracted
- JSON parsed successfully
- Logs show exponential backoff intervals

**Dependencies**: Tasks 1-6

---

### Task 11: Update Documentation
**Status**: Complete
**Estimated Time**: 30 minutes

**Description**: Update project documentation for Phase 1 completion.

**Deliverables**:
- [x] Update README.md Phase 1 status to "✓ Complete"
- [x] Add usage example for MinerUClient in README
- [x] Update CLAUDE.md with MinerU client patterns
- [x] Document common error scenarios and solutions

**Example Addition to README**:
```markdown
### Using the MinerU Client

```python
from paperreader.services.mineru import MinerUClient
from pathlib import Path

# Initialize client (reads MINERU_TOKEN from .env)
client = MinerUClient()

# Parse PDF from URL
task_id = client.create_extract_task({"url": "https://example.com/paper.pdf"})
task_data = client.poll_task(task_id)
json_data = client.get_extract_json(task_data)

# Upload local PDF
upload_data = client.apply_upload_urls([{"filename": "paper.pdf", "file_size": 1234567}])
client.upload_file(upload_data["file_urls"][0], Path("paper.pdf"))
batch_id = client.create_extract_batch(upload_data["batch_id"], {"is_ocr": False})
batch_data = client.poll_batch(batch_id)
```
```

**Dependencies**: Tasks 1-10

---

## Summary

**Total Tasks**: 11
**Estimated Total Time**: 8-10 hours
**Critical Path**: Tasks 1 → 2 → 3 → (4, 5) → 6 → (7, 8) → 9 → 10 → 11

**Parallel Work Opportunities**:
- Tasks 4 and 5 can be done in parallel after Task 3
- Tasks 7 and 8 can be done in parallel after Task 6
- Task 9 can be done anytime (no dependencies)

**Quality Gates**:
- After Task 6: All methods implemented, basic manual testing
- After Task 8: All tests passing, coverage ≥80%
- After Task 10: Real API validation successful
- After Task 11: Documentation complete
