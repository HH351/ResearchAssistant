# Capability: Task Polling with Exponential Backoff

**Change ID**: `implement-mineru-client`
**Capability**: `polling-retry`

## Overview

Implement intelligent polling mechanism with exponential backoff to efficiently wait for asynchronous task completion while minimizing API load and respecting rate limits.

## ADDED Requirements

### Requirement: Exponential Backoff Algorithm
The polling mechanism SHALL implement exponential backoff that starts with configurable initial interval (default 5s), increases interval by multiplier 1.5x after each poll, SHALL NOT exceed maximum interval of 30s, and continues until task completion or timeout.

#### Scenario: Backoff interval progression
**Given**: Task polling with 5s initial interval
**When**: Multiple polls are required before completion
**Then**:
- First poll SHALL occur at t=5s
- Second poll SHALL occur at t=12.5s (5 + 7.5)
- Third poll SHALL occur at t=23.75s (12.5 + 11.25)
- Intervals SHALL cap at 30s maximum

### Requirement: Timeout Enforcement
The polling mechanism SHALL enforce timeout limits that accept timeout parameter in seconds, track total elapsed time since polling started, raise MinerUServiceError when timeout exceeded, with default timeout of 300s for single tasks and 600s for batches.

#### Scenario: Timeout exceeded
**Given**: Task takes longer than configured timeout
**When**: Elapsed time exceeds timeout parameter
**Then**:
- Polling SHALL stop immediately
- MinerUServiceError SHALL be raised
- Error message SHALL include task_id and elapsed time

### Requirement: Terminal Status Detection
The polling mechanism SHALL recognize terminal statuses: "done" for successful completion (return results), "failed" for task failure (raise MinerUServiceError with err_msg details), and "pending"/"running"/"converting" for continue polling.

#### Scenario: Detect successful completion
**Given**: Task completes successfully
**When**: Poll returns state="done"
**Then**:
- Polling SHALL stop
- Method SHALL return full task data dict (unwrapped from response wrapper)
- Result SHALL include full_zip_url

#### Scenario: Detect task failure
**Given**: Task fails during processing
**When**: Poll returns state="failed"
**Then**:
- Polling SHALL stop
- MinerUServiceError SHALL be raised
- Error message SHALL include err_msg from task data

### Requirement: Retry Logic for Transient Errors
The polling mechanism SHALL retry HTTP requests on transient errors: network timeouts (retry up to 3 times with 1s, 2s, 4s backoff), HTTP 500-599 (retry up to 3 times with exponential backoff), HTTP 429 (respect Retry-After header if present), and SHALL NOT retry on authentication errors (401, 403).

#### Scenario: Retry on network timeout
**Given**: Network drops during poll attempt
**When**: Connection timeout occurs
**Then**:
- Request SHALL be retried up to 3 times
- Backoff SHALL be 1s, 2s, 4s between retries
- If all retries fail, MinerUServiceError SHALL be raised

### Requirement: Progress Logging
The polling mechanism SHALL log progress: log each poll attempt with current state, log backoff interval before sleeping, log final state (done/failed/timeout), using DEBUG level for routine polls and INFO for state changes.

#### Scenario: Log polling progress
**Given**: Task being polled with multiple attempts
**When**: Each poll executes
**Then**:
- DEBUG log SHALL record state and extract_progress details (if available)
- DEBUG log SHALL record wait interval before sleep
- INFO log SHALL record final completion or failure with task_id
