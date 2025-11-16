# Design: MinerU API Client

**Change ID**: `implement-mineru-client`
**Phase**: Phase 1 - MinerU API Integration

## Architecture Overview

```
┌─────────────────┐
│   demo.py       │  (CLI entry point)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ MinerUClient    │  (services/mineru.py)
│                 │
│ • URL parsing   │
│ • File upload   │
│ • Polling logic │
│ • Error handling│
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ MinerU API      │  (https://mineru.net)
│ (External)      │
└─────────────────┘
```

## Key Design Decisions

### 1. HTTP Client Selection

**Decision**: Use `requests` library (synchronous)

**Rationale**:
- Already in dependencies (pyproject.toml)
- Simpler API for synchronous operations
- Sufficient for polling-based workflows
- No async complexity needed for initial implementation
- Excellent mocking support with `responses` library (already in dev deps)

**Alternative Considered**: httpx (async-capable)
- Would add unnecessary complexity for Phase 1
- Can migrate to async in future phases if needed
- Polling loops are naturally synchronous operations

### 2. Polling Strategy

**Decision**: Exponential backoff with configurable limits

**Implementation**:
```python
def poll_task(self, task_id: str, timeout: int = 300, initial_interval: int = 5) -> dict:
    """
    Poll task with exponential backoff.

    Backoff strategy:
    - Start: 5s
    - Max interval: 30s
    - Growth: interval = min(interval * 1.5, 30)
    - Max retries: from config.poll_max_retry (default 40)

    Returns: Task data dict (unwrapped from response wrapper)
    """
    interval = initial_interval
    max_interval = 30
    elapsed = 0

    while elapsed < timeout:
        response = self.get_task(task_id)  # Returns unwrapped data dict
        state = response.get("state")

        if state == "done":
            return response
        elif state == "failed":
            err_msg = response.get("err_msg", "Unknown error")
            raise MinerUServiceError(f"Task failed: {err_msg}")

        # Continue polling for: pending, running, converting states
        time.sleep(interval)
        elapsed += interval
        interval = min(interval * 1.5, max_interval)

    raise MinerUServiceError(f"Polling timeout after {timeout}s for task {task_id}")
```

**Rationale**:
- Reduces API load (fewer requests than fixed interval)
- Faster for quick tasks (short initial interval)
- Prevents timeout for long tasks (max interval cap)
- Configurable via Settings.poll_max_retry and method parameters

### 3. Exception Hierarchy

**Decision**: Three-tier custom exception structure

```python
class MinerUError(Exception):
    """Base exception for all MinerU client errors."""
    pass

class MinerUAuthError(MinerUError):
    """Authentication/authorization failures (401, 403)."""
    pass

class MinerUQuotaError(MinerUError):
    """Rate limit or quota exceeded (429, quota errors)."""
    pass

class MinerUServiceError(MinerUError):
    """Service errors, timeouts, invalid responses (500+, network errors)."""
    pass
```

**Rationale**:
- **MinerUAuthError**: User must fix credentials (non-retryable)
- **MinerUQuotaError**: User must wait or upgrade plan (non-retryable)
- **MinerUServiceError**: May be transient, retry with backoff (retryable)

**Error Mapping**:
```python
def _handle_http_error(self, response: requests.Response) -> None:
    """Map HTTP status codes and API error codes to exceptions."""
    status_code = response.status_code

    try:
        resp_data = response.json()
        error_code = resp_data.get("code", status_code)
        error_msg = resp_data.get("msg", "Unknown error")

        # Official MinerU API error codes
        if error_code == "A0202":
            raise MinerUAuthError(f"Token error: {error_msg}")
        elif error_code == "A0211":
            raise MinerUAuthError(f"Token expired: {error_msg}")
        elif error_code in range(-60016, -60000):  # -60001 to -60016
            # Service-specific errors (file issues, quota, processing failures)
            raise MinerUServiceError(f"Service error {error_code}: {error_msg}")

        # HTTP status code mapping
        if status_code in [401, 403]:
            raise MinerUAuthError(f"Authentication failed: {error_msg}")
        elif status_code == 429:
            raise MinerUQuotaError(f"Rate limit exceeded: {error_msg}")
        elif status_code >= 500:
            raise MinerUServiceError(f"Server error {status_code}: {error_msg}")
        elif status_code >= 400:
            raise MinerUServiceError(f"Client error {status_code}: {error_msg}")

    except ValueError:
        # Non-JSON response
        if status_code in [401, 403]:
            raise MinerUAuthError(f"Authentication failed ({status_code})")
        elif status_code == 429:
            raise MinerUQuotaError(f"Rate limit exceeded ({status_code})")
        else:
            raise MinerUServiceError(f"HTTP {status_code}: {response.text[:200]}")
```

### 4. File Upload Flow

**Decision**: Two-phase upload with presigned URLs

**Flow**:
```
1. Request presigned URLs:
   POST /api/v4/file-urls/batch
   Body: [{"filename": "paper.pdf", "file_size": 1234567}]
   → Returns: {"code": 0, "data": {"batch_id": "...", "file_urls": ["https://..."]}}

2. Upload files to S3:
   PUT {presigned_url}
   Headers: Content-Type: application/pdf
   Body: file bytes
   → Returns: HTTP 200 on success

3. Create extract batch:
   POST /api/v4/extract/task/batch
   Body: {"batch_id": "...", "is_ocr": false, ...}
   → Returns: {"code": 0, "data": {"batch_id": "..."}}

4. Poll batch status:
   GET /api/v4/extract-results/batch/{batch_id}
   → Returns: {"code": 0, "data": {"batch_id": "...", "extract_result": [...]}}
   Each result contains: {"file_name": "...", "state": "done", "full_zip_url": "..."}
```

**Rationale**:
- Presigned URLs avoid sending large files through MinerU servers
- S3 direct upload is faster and more reliable
- Batch API supports multiple files (future extensibility)
- Matches MinerU's recommended flow from documentation

### 5. Result Download and Extraction

**Decision**: Stream download to disk, validate ZIP before extraction

**Implementation**:
```python
def download_extract_zip(self, full_zip_url: str, target_dir: Path, task_id: str) -> Path:
    """
    Download ZIP with streaming to handle large files.
    Extract to target_dir with validation.

    Args:
        full_zip_url: ZIP download URL from task/batch result
        target_dir: Base directory for extractions
        task_id: Task or batch ID for directory naming

    Returns: Path to extracted directory
    """
    # Stream download to avoid memory issues
    response = requests.get(full_zip_url, stream=True, timeout=self.timeout)
    response.raise_for_status()

    zip_path = target_dir / f"extract_{task_id}.zip"

    with open(zip_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

    # Validate ZIP integrity
    if not zipfile.is_zipfile(zip_path):
        raise MinerUServiceError(f"Downloaded file is not a valid ZIP: {zip_path}")

    # Extract
    extract_dir = target_dir / f"extract_{task_id}"
    with zipfile.ZipFile(zip_path, "r") as zip_ref:
        zip_ref.extractall(extract_dir)

    # Clean up ZIP after extraction
    zip_path.unlink()

    return extract_dir
```

**Rationale**:
- Streaming prevents memory overflow for large ZIPs
- ZIP validation prevents extraction errors
- Auto-cleanup of ZIP files saves disk space
- Extracted directory named by task_id for traceability

### 6. API Response Wrapper Handling

**Decision**: All API responses are wrapped in a standard format

**Response Structure**:
```json
{
  "code": 0,           // 0 = success, A0xxx/negative = error
  "data": {...},       // Actual response data
  "msg": "ok",         // Human-readable message
  "trace_id": "..."    // Request trace ID for debugging
}
```

**Implementation Pattern**:
```python
def get_task(self, task_id: str) -> dict:
    """Get task status and results."""
    response = self._request_with_retry(
        "GET",
        f"{self.base_url}/api/v4/extract/task/{task_id}"
    )

    # Unwrap response wrapper
    if response.get("code") != 0:
        error_msg = response.get("msg", "Unknown error")
        raise MinerUServiceError(f"API error {response.get('code')}: {error_msg}")

    return response["data"]  # Return unwrapped data dict
```

**Rationale**:
- Consistent error detection across all API calls
- Trace IDs available for debugging in logs
- Unwrapping simplifies downstream code (callers work with data directly)
- Error codes (A0202, -60xxx) mapped to appropriate exception types

### 7. Configuration Integration

**Decision**: Use Settings singleton from config.py

**Configuration Points**:
```python
class MinerUClient:
    def __init__(self):
        self.base_url = "https://mineru.net"
        self.token = settings.mineru_token
        self.timeout = settings.request_timeout
        self.poll_max_retry = settings.poll_max_retry
        self.download_dir = Path(settings.download_dir)

        if not self.token:
            raise MinerUAuthError("MINERU_TOKEN not configured in .env")
```

**Rationale**:
- Single source of truth for configuration
- Respects user's environment variables
- Fails fast if credentials missing
- Consistent with Phase 0 design

## Data Structures

### Dataclasses (Future Phase 2 Integration)

```python
@dataclass
class ExtractResult:
    """Represents MinerU extraction output (to be defined in Phase 2)."""
    task_id: str
    pages: List[PageContent]  # Defined in parsers/pdf_structures.py
    metadata: dict
```

**Note**: Full dataclass definitions deferred to Phase 2 (parsers module). Phase 1 returns raw JSON dicts.

## Error Handling Strategy

### Retry Logic

**Retryable Errors**:
- Network errors (ConnectionError, Timeout)
- HTTP 500-599 (server errors)
- HTTP 429 with Retry-After header

**Non-Retryable Errors**:
- HTTP 401/403 (authentication failures)
- HTTP 400-499 (client errors, invalid input)
- HTTP 429 without Retry-After (quota exhausted)

**Implementation**:
```python
def _request_with_retry(self, method: str, url: str, max_retries: int = 3, **kwargs) -> dict:
    """
    Execute HTTP request with exponential backoff retry.

    Returns: Full JSON response (with code, data, msg, trace_id wrapper)
    Raises: MinerUAuthError, MinerUQuotaError, MinerUServiceError
    """
    for attempt in range(max_retries):
        try:
            response = requests.request(method, url, timeout=self.timeout, **kwargs)

            # Handle HTTP errors (4xx, 5xx)
            if not response.ok:
                self._handle_http_error(response)

            # Parse JSON response
            resp_json = response.json()

            # Log trace_id for debugging
            trace_id = resp_json.get("trace_id", "")
            if trace_id:
                logger.debug(f"API trace_id: {trace_id}")

            return resp_json  # Return full response (caller unwraps data)

        except requests.exceptions.Timeout as e:
            if attempt == max_retries - 1:
                raise MinerUServiceError(f"Request timeout after {max_retries} attempts: {e}")
            time.sleep(2 ** attempt)  # 1s, 2s, 4s

        except requests.exceptions.ConnectionError as e:
            if attempt == max_retries - 1:
                raise MinerUServiceError(f"Connection failed: {e}")
            time.sleep(2 ** attempt)

        except ValueError as e:  # JSON decode error
            raise MinerUServiceError(f"Invalid JSON response: {response.text[:200]}")
```

## Testing Strategy

### Unit Tests with Mocks

**Tools**: pytest + responses library

**Test Categories**:
1. **Success Path Tests**
   - URL parsing workflow end-to-end
   - File upload workflow end-to-end
   - Polling with immediate success
   - Polling with multiple retries

2. **Error Path Tests**
   - Authentication failures (401, 403)
   - Quota exceeded (429)
   - Service errors (500+)
   - Network timeouts
   - Invalid JSON responses
   - Corrupted ZIP files

3. **Retry Logic Tests**
   - Exponential backoff intervals
   - Max retry limit enforcement
   - Retry-After header respect

**Example Test**:
```python
import responses
from paperreader.services.mineru import MinerUClient, MinerUAuthError

@responses.activate
def test_create_task_auth_error():
    responses.add(
        responses.POST,
        "https://mineru.net/api/v4/extract/task",
        json={"code": "A0202", "msg": "Token error", "data": None},
        status=401
    )

    client = MinerUClient()
    with pytest.raises(MinerUAuthError, match="Token error"):
        client.create_extract_task({"url": "https://example.com/paper.pdf"})

@responses.activate
def test_poll_task_success():
    task_id = "test-task-123"

    # Mock get_task to return running, then done
    responses.add(
        responses.GET,
        f"https://mineru.net/api/v4/extract/task/{task_id}",
        json={
            "code": 0,
            "data": {"task_id": task_id, "state": "running"},
            "msg": "ok",
            "trace_id": "abc123"
        }
    )
    responses.add(
        responses.GET,
        f"https://mineru.net/api/v4/extract/task/{task_id}",
        json={
            "code": 0,
            "data": {
                "task_id": task_id,
                "state": "done",
                "full_zip_url": "https://cdn.example.com/result.zip",
                "err_msg": ""
            },
            "msg": "ok",
            "trace_id": "def456"
        }
    )

    client = MinerUClient()
    result = client.poll_task(task_id, timeout=30, initial_interval=1)
    assert result["state"] == "done"
    assert "full_zip_url" in result
```

## Future Considerations

### Phase 2+ Enhancements

1. **Async Support**: Migrate to httpx with async/await for concurrent processing
2. **Caching**: Cache parsed results to avoid redundant API calls
3. **Progress Callbacks**: Add callback hooks for UI progress updates
4. **Batch Optimization**: Process multiple PDFs in parallel
5. **Local Caching**: Store downloaded ZIPs for debugging/replay

### Non-Goals for Phase 1

- WebSocket-based real-time status updates
- Resume interrupted downloads
- Incremental result streaming
- PDF preprocessing/validation
