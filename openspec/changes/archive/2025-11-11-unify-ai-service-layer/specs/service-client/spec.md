# Specification: Unified AI Service Client Layer

## Capability Overview

Provides a centralized, reusable client for communicating with external AI and academic services, eliminating code duplication and standardizing error handling, retries, and configuration.

## ADDED Requirements

### Requirement: Base service client implementation

The system MUST provide a base `AIServiceClient` class that encapsulates all HTTP communication with external services.

#### Scenario: Initialize client with configuration

**GIVEN** valid service configuration (base_url, api_key, timeout, max_retries)
**WHEN** creating a new `AIServiceClient` instance
**THEN** the client MUST be initialized with:
  - An `httpx.AsyncClient` with connection pooling
  - Configured timeout limits
  - Retry policy settings
  - API key authentication headers

#### Scenario: Make HTTP request with automatic retry

**GIVEN** a service endpoint and request parameters
**WHEN** calling the `request()` method
**THEN** the system MUST:
  - Execute the HTTP request with proper authentication
  - Implement exponential backoff retry (1s, 2s, 4s delays)
  - Return parsed JSON response on success
  - Raise specific exception types for different failures:
    - `ServiceTimeoutError` for timeouts
    - `ServiceRateLimitError` for 429 responses
    - `ServiceError` for 5xx server errors
    - `ServiceClientError` for 4xx client errors

#### Scenario: Handle connection pooling

**GIVEN** multiple concurrent requests
**WHEN** making requests through the same client instance
**THEN** the system MUST:
  - Reuse TCP connections (connection pooling)
  - Respect maximum connection limits (default: 100)
  - Distribute requests efficiently across available connections

### Requirement: Centralized configuration management

The system MUST centralize service configuration in the existing `Settings` class.

#### Scenario: Load service URLs from environment

**GIVEN** environment variables or `.env` file
**WHEN** the application starts
**THEN** the system MUST load configuration for:
  - `SEMANTIC_SCHOLAR_API_URL` and `SEMANTIC_SCHOLAR_API_KEY`
  - `LLM_API_URL` and `LLM_API_KEY`
  - `EXTERNAL_MINDMAP_API_URL` and `EXTERNAL_MINDMAP_API_KEY` (optional)
  - Global service client settings (timeout, max_retries, max_connections)

#### Scenario: Override default timeouts per service

**GIVEN** different services with varying latency characteristics
**WHEN** configuring the client
**THEN** the system MUST allow:
  - Default timeout: 30 seconds for most operations
  - Extended timeout: 120 seconds for LLM generation tasks
  - Short timeout: 10 seconds for simple lookups

### Requirement: Consistent error handling and logging

The system MUST implement consistent error handling and request/response logging.

#### Scenario: Log request and response details

**GIVEN** a service request is made
**WHEN** the request completes (success or failure)
**THEN** the system MUST log:
  - Request endpoint and method
  - Response status code
  - Response time (latency)
  - Error details (if applicable)
  - At DEBUG level for success, WARNING/ERROR for failures

#### Scenario: Categorize errors by type

**GIVEN** various HTTP error responses
**WHEN** an error occurs
**THEN** the system MUST categorize and handle appropriately:
  - **4xx errors**: Client errors (bad request, unauthorized, not found)
  - **5xx errors**: Server errors (internal error, service unavailable)
  - **429 errors**: Rate limiting (special handling with retry-after)
  - **Timeouts**: Network or service unresponsiveness

### Requirement: Proper resource management

The system MUST properly manage client resources and cleanup.

#### Scenario: Cleanup client connections

**GIVEN** an active AIServiceClient instance
**WHEN** the application shuts down or client is no longer needed
**THEN** the system MUST:
  - Close all active HTTP connections
  - Release connection pool resources
  - Prevent resource leaks

## MODIFIED Requirements

### Requirement: Refactor router dependencies to use service layer

Router modules MUST use the new service layer instead of direct httpx calls.

#### Scenario: Inject SearchService dependency

**GIVEN** the `papers_router.py` module
**WHEN** handling search requests
**THEN** the system MUST:
  - Use `Depends(get_search_service)` for dependency injection
  - Remove direct httpx client creation in route handlers
  - Delegate all external API calls to the service layer

#### Scenario: Inject LLMService dependency

**GIVEN** the `mindmap_router.py` or `idea_router.py` modules
**WHEN** handling generation requests
**THEN** the system MUST:
  - Use `Depends(get_llm_service)` for dependency injection
  - Remove duplicated timeout and retry logic
  - Use standardized error handling from service layer

## REMOVED Requirements

### Requirement: Remove direct HTTP client usage from routers

Router modules MUST NOT create their own httpx clients or implement custom retry logic.

#### Scenario: Eliminate duplicated client code

**GIVEN** the current implementation with httpx clients in each router
**WHEN** the refactoring is complete
**THEN** the system MUST remove:
  - Direct `httpx.AsyncClient()` instantiation in route handlers
  - Custom timeout configurations in individual routers
  - Manual retry loops with sleep
  - Ad-hoc error handling for external API calls

## Cross-References

- **Depends on**: Nothing (foundational layer)
- **Required by**: `mindmap-integration`, `search-integration`, `idea-generation` capabilities
