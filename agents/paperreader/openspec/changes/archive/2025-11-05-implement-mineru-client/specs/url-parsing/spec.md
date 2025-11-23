# Capability: URL-Based PDF Parsing

**Change ID**: `implement-mineru-client`
**Capability**: `url-parsing`

## Overview

Enable parsing of academic PDFs directly from URLs without requiring file downloads. The client SHALL submit a URL to the MinerU API and retrieve structured JSON extraction results.

## ADDED Requirements

### Requirement: Task Creation
The client SHALL provide a `create_extract_task()` method that accepts a payload dictionary with required 'url' parameter, sends POST request to `/api/v4/extract/task` endpoint, unwraps the response wrapper `{"code": 0, "data": {...}}`, and returns a task_id string for polling.

#### Scenario: Create task from valid URL
**Given**: A valid PDF URL and configured API token
**When**: Client calls `create_extract_task({"url": "https://example.com/paper.pdf"})`
**Then**: Method SHALL return a non-empty task_id string

### Requirement: Task Status Retrieval
The client SHALL provide a `get_task()` method that accepts a task_id string parameter, sends GET request to `/api/v4/extract/task/{task_id}` endpoint, unwraps the response wrapper, and returns complete task data dictionary including state, err_msg, extract_progress, and full_zip_url (when done).

#### Scenario: Retrieve task status
**Given**: A valid task_id from previous create_extract_task() call
**When**: Client calls `get_task(task_id)`
**Then**: Method SHALL return dict with 'state' key having value in ['pending', 'running', 'converting', 'done', 'failed']

### Requirement: Task Polling with Backoff
The client SHALL provide a `poll_task()` method that accepts task_id, timeout (default 300s), and initial_interval (default 5s) parameters, polls task status using exponential backoff with 1.5x multiplier, SHALL NOT exceed 30s maximum interval between polls, returns task data when state is "done", and raises MinerUServiceError when state is "failed" or timeout exceeded.

#### Scenario: Successful URL parsing
**Given**: A valid PDF URL submitted for parsing
**When**: Client calls `poll_task(task_id, timeout=300)`
**Then**:
- Polling SHALL wait with exponential backoff
- Method SHALL return task data with state="done" and full_zip_url
- Total time SHALL be ≤ configured timeout

#### Scenario: Immediate task completion
**Given**: MinerU processes task before first poll
**When**: Client calls `poll_task()` immediately after task creation
**Then**:
- First `get_task()` call SHALL return state="done"
- No additional polling SHALL occur
- Method SHALL return immediately with results

#### Scenario: Long-running task
**Given**: PDF requires 2+ minutes to process
**When**: Client polls task with 300s timeout
**Then**:
- Poll interval SHALL start at 5s
- Poll interval SHALL increase: 5s → 7.5s → 11.25s → 16.87s → 25.3s → 30s
- Once at 30s, interval SHALL remain constant
- Polling SHALL continue until done or timeout

#### Scenario: Task failure
**Given**: MinerU cannot process the PDF (invalid URL, corrupted file)
**When**: Task state becomes "failed"
**Then**:
- `poll_task()` SHALL raise MinerUServiceError
- Exception message SHALL include err_msg from API response
- No further polling SHALL occur

### Requirement: Optional Processing Parameters
The client SHALL support optional MinerU parameters in task creation including is_ocr (boolean) for OCR on scanned PDFs, enable_formula (boolean) for LaTeX formula extraction, enable_table (boolean) for table structure detection, and language (string) for document language hint.

#### Scenario: Task creation with options
**Given**: User wants OCR and formula extraction enabled
**When**: Client calls `create_extract_task({"url": "...", "is_ocr": True, "enable_formula": True})`
**Then**:
- Task SHALL be created with specified options
- API request SHALL include all provided optional parameters
