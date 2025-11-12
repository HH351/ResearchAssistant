# Specification: Search Integration with Unified Service Layer

## Capability Overview

Refactors the paper search functionality to use the unified AI service layer, replacing direct Semantic Scholar API calls with the standardized `SearchService` adapter while maintaining identical API contracts.

## MODIFIED Requirements

### Requirement: Refactor search endpoint to use service layer

The `POST /papers/search` endpoint MUST use `SearchService` instead of direct httpx calls.

#### Scenario: Search papers through service layer

**GIVEN** a search query with limit and offset parameters
**WHEN** calling the `/papers/search` endpoint
**THEN** the system MUST:
  - Accept `PaperSearch` schema (already implemented)
  - Call `search_service.search_papers(query, limit, offset)`
  - Return identical response format as current implementation
  - Include all paper fields: semantic_scholar_id, title, authors, abstract, publication_info, citation_count, importance_score, pdf_url
  - Generate PDF URL from ArXiv external IDs when available

#### Scenario: Handle search errors consistently

**GIVEN** the `/papers/search` endpoint
**WHEN** Semantic Scholar API returns an error or times out
**THEN** the system MUST:
  - Catch `ServiceTimeoutError` and return HTTP 504 with message "搜索请求超时"
  - Catch `ServiceError` and return HTTP 500 with message "Semantic Scholar API错误: {status_code}"
  - Catch generic exceptions and return HTTP 500 with message "搜索失败: {error_message}"
  - Log error details at WARNING level

### Requirement: Implement SearchService adapter methods

The system MUST provide a `SearchService` class that encapsulates Semantic Scholar API communication logic.

#### Scenario: Search papers with query parameters

**GIVEN** a search query and pagination parameters
**WHEN** calling `search_service.search_papers(query, limit, offset)`
**THEN** the system MUST:
  - Build Semantic Scholar API URL with query parameters
  - Include required fields: paperId, title, abstract, authors, year, venue, citationCount, externalIds
  - Set authentication header with API key from config
  - Make GET request via AIServiceClient
  - Parse response and extract paper data array
  - Map each paper to the required format with all fields
  - Return list of formatted paper objects

#### Scenario: Generate PDF URLs from ArXiv IDs

**GIVEN** a paper with externalIds from Semantic Scholar
**WHEN** processing search results
**THEN** the system MUST:
  - Check if `externalIds` contains `ArXiv` key
  - If present, construct PDF URL: `https://arxiv.org/pdf/{arXivId}.pdf`
  - If absent, set `pdf_url` to `None`
  - Include this logic in the SearchService adapter, not in the router

#### Scenario: Map authors format

**GIVEN** author data from Semantic Scholar (array with name/authorId fields)
**WHEN** formatting search results
**THEN** the system MUST:
  - Extract authors array from API response
  - Map each author to extract name field
  - Return as list of author names in output

### Requirement: Handle Semantic Scholar API rate limits

The system MUST respect Semantic Scholar API rate limits and handle 429 responses properly.

#### Scenario: Handle rate limiting

**GIVEN** a search request
**WHEN** Semantic Scholar returns HTTP 429 (Too Many Requests)
**THEN** the system MUST:
  - Raise `ServiceRateLimitError` from AIServiceClient
  - Return HTTP 503 to client with message "搜索服务暂时不可用，请稍后重试"
  - Log rate limit event at WARNING level
  - Include retry-after information if provided in response headers

### Requirement: Maintain search API compatibility

The refactored endpoint MUST maintain 100% backward compatibility with existing API contracts.

#### Scenario: Preserve request format

**GIVEN** the current frontend makes search requests with specific fields
**WHEN** the backend is refactored to use SearchService
**THEN** the system MUST:
  - Accept the exact same request format
  - Use the same PaperSearch Pydantic model
  - Not require any frontend changes

#### Scenario: Preserve response format

**GIVEN** the current frontend expects search responses in a specific format
**WHEN** the backend is refactored
**THEN** the system MUST:
  - Return identical response format
  - Include all existing fields
  - Maintain same field names and structure
  - Return same HTTP status codes

## Cross-References

- **Depends on**: `service-client` capability
- **Related to**: `mindmap-integration`, `idea-generation` capabilities
