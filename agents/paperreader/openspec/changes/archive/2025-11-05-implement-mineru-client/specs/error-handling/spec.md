# Capability: Error Handling and Exception Hierarchy

**Change ID**: `implement-mineru-client`
**Capability**: `error-handling`

## Overview

Provide comprehensive error handling with a structured exception hierarchy that enables calling code to distinguish between recoverable and non-recoverable failures, and take appropriate action.

## ADDED Requirements

### Requirement: Exception Hierarchy
The client SHALL define a three-tier exception hierarchy: MinerUError base class for all MinerU client exceptions, MinerUAuthError for authentication and authorization failures (non-retryable), MinerUQuotaError for rate limits and quota exhaustion (non-retryable), and MinerUServiceError for service errors, timeouts, and network issues (potentially retryable).

#### Scenario: Distinguish error types
**Given**: Application code catching MinerU exceptions
**When**: Different error types occur
**Then**:
- MinerUAuthError SHALL indicate credential issues
- MinerUQuotaError SHALL indicate rate limiting
- MinerUServiceError SHALL indicate service problems
- All SHALL inherit from MinerUError base class

### Requirement: HTTP Status Code Mapping
The client SHALL map HTTP status codes AND API error codes to appropriate exceptions: Official codes A0202/A0211 to MinerUAuthError (token error/expired), Official codes -60001 to -60016 to MinerUServiceError (service-specific errors), HTTP 401/403 to MinerUAuthError (invalid token, insufficient permissions), HTTP 429 to MinerUQuotaError (rate limit exceeded, quota exhausted), HTTP 400-499 (other) to MinerUServiceError (invalid request, bad parameters), HTTP 500-599 to MinerUServiceError (server errors, maintenance), and network errors to MinerUServiceError (connection failed, timeout).

#### Scenario: Handle authentication failure
**Given**: Invalid or expired API token
**When**: API returns response with code="A0202" or HTTP 401
**Then**:
- MinerUAuthError SHALL be raised
- Error message SHALL include "Token error" or "Authentication failed"
- Error message SHALL include error code from response

#### Scenario: Handle quota exceeded
**Given**: User has exhausted daily quota
**When**: API returns HTTP 429 or quota-related error code
**Then**:
- MinerUQuotaError SHALL be raised
- Error message SHALL include "Rate limit exceeded" or "Quota exhausted"
- Error code SHALL be included in message

#### Scenario: Handle service error
**Given**: MinerU service encounters processing error
**When**: API returns error code in range -60001 to -60016 or HTTP 503
**Then**:
- MinerUServiceError SHALL be raised
- Error message SHALL include error code
- Error message SHALL include msg field from API response

### Requirement: Error Message Quality
Exception messages SHALL include HTTP status code when applicable, API error code from response body (code field), API error message from response body (msg field), context about the operation that failed, task ID or batch ID when relevant, and trace_id when available for debugging.

#### Scenario: Detailed error message
**Given**: Task polling fails with service error
**When**: MinerUServiceError is raised
**Then**:
- Message SHALL include task_id
- Message SHALL include error code from response (if available)
- Message SHALL include msg field from API response
- Message SHALL be actionable for debugging
- trace_id SHALL be logged for support escalation

### Requirement: Configuration Validation
The client SHALL validate configuration on initialization: raise MinerUAuthError if MINERU_TOKEN is empty or not set, provide clear error message indicating environment variable name, and fail fast before making any API calls.

#### Scenario: Missing API token
**Given**: MINERU_TOKEN is not set in environment
**When**: User attempts to initialize MinerUClient
**Then**:
- MinerUAuthError SHALL be raised during __init__
- Error message SHALL state "MINERU_TOKEN not configured in .env"
- No API calls SHALL be attempted

### Requirement: Response Validation
The client SHALL validate API responses: verify response wrapper structure `{"code": 0, "data": {...}, "msg": "ok", "trace_id": "..."}`, check code field is 0 for success, unwrap data field for caller, verify data contains expected fields (task_id, state, etc.), raise MinerUServiceError for malformed JSON or non-zero code, and handle missing or unexpected response structures gracefully.

#### Scenario: Handle malformed JSON response
**Given**: API returns HTML error page instead of JSON
**When**: Client attempts to parse response
**Then**:
- JSON parsing failure SHALL be caught
- MinerUServiceError SHALL be raised
- Error message SHALL indicate "Invalid JSON response"
- Response text preview (first 200 chars) SHALL be included for debugging

#### Scenario: Handle API error code
**Given**: API returns response with code != 0
**When**: Client unwraps response
**Then**:
- MinerUServiceError (or specific subclass) SHALL be raised before returning to caller
- Error message SHALL include code and msg from response
- trace_id SHALL be logged for debugging
