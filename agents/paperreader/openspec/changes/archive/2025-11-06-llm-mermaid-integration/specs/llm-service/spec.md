# llm-service Specification

## Purpose
OpenAI-compatible LLM client for generating Mermaid mindmaps from STTF input with retry logic and error handling.

## ADDED Requirements

### Requirement: LLM Client Configuration

The system SHALL accept configuration parameters for LLM service initialization.

#### Scenario: Service initialization with configuration

GIVEN a new LLMService instance is being created
WHEN initializing with configuration parameters
THEN it SHALL accept `base_url` parameter for API endpoint
AND it SHALL accept `api_key` parameter for authentication
AND it SHALL accept `model` parameter for model selection
AND it SHALL accept optional `temperature` parameter (default 0.7)
AND it SHALL accept optional `max_tokens` parameter (default 4000)
AND it SHALL read defaults from Settings if not provided

#### Scenario: Configuration validation

GIVEN invalid configuration parameters
WHEN initializing LLMService
THEN it SHALL raise ValueError for empty base_url
AND it SHALL raise ValueError for empty api_key
AND it SHALL raise ValueError for empty model name
AND it SHALL validate temperature range (0.0-2.0)
AND it SHALL validate max_tokens is positive integer

---

### Requirement: STTF-to-Mermaid Prompt Template

The system SHALL define a prompt template for converting STTF to Mermaid mindmaps.

#### Scenario: Prompt template structure

GIVEN STTF text needs to be converted to mindmap
WHEN constructing prompt
THEN it SHALL include clear instructions for Mermaid syntax
AND it SHALL require SourceID markers `[Px.By]` in node labels
AND it SHALL specify hierarchical structure requirements
AND it SHALL demand 2-space indentation
AND it SHALL prohibit explanatory text (code block only)
AND it SHALL have placeholder for `{sttf_full_text}` injection

#### Scenario: Complete STTF text injection

GIVEN prompt template with placeholder
WHEN injecting STTF text
THEN it SHALL include complete STTF text without truncation
AND it SHALL preserve all SourceID markers
AND it SHALL maintain original text structure
AND it SHALL not exceed model's context window (error if too large)

---

### Requirement: Mindmap Generation Method

The system SHALL implement mindmap generation from STTF input.

#### Scenario: Successful generation

GIVEN valid STTF text
WHEN calling `generate_mindmap(sttf_text)`
THEN it SHALL inject STTF into prompt template
AND it SHALL call OpenAI-compatible `/chat/completions` endpoint
AND it SHALL parse response to extract Mermaid code block
AND it SHALL return raw Mermaid string
AND it SHALL log generation request and response summary

#### Scenario: Response parsing

GIVEN LLM API returns response
WHEN extracting Mermaid content
THEN it SHALL extract text from markdown code blocks
AND it SHALL remove code fence markers (```)
AND it SHALL remove language specifier (mermaid)
AND it SHALL preserve indentation and newlines
AND it SHALL handle responses without code blocks gracefully

#### Scenario: Empty or invalid response

GIVEN LLM API returns empty or malformed response
WHEN parsing response
THEN it SHALL raise LLMServiceError with descriptive message
AND error SHALL include response body excerpt
AND error SHALL indicate parsing failure reason

---

### Requirement: Retry Logic with Exponential Backoff

The system SHALL implement retry logic for transient API failures.

#### Scenario: Retryable network errors

GIVEN network timeout or connection error
WHEN calling LLM API
THEN it SHALL retry up to 3 times
AND it SHALL use exponential backoff (1s, 2s, 4s)
AND it SHALL log each retry attempt
AND it SHALL raise LLMServiceError after exhausting retries

#### Scenario: Retryable server errors

GIVEN API returns 500, 502, or 503 status
WHEN receiving server error
THEN it SHALL retry up to 3 times
AND it SHALL use exponential backoff
AND it SHALL include status code in final error message

#### Scenario: Rate limiting with retry-after

GIVEN API returns 429 status with retry-after header
WHEN encountering rate limit
THEN it SHALL respect retry-after delay
AND it SHALL retry up to 3 times
AND it SHALL use retry-after value instead of exponential backoff
AND it SHALL log rate limit encountered

#### Scenario: Non-retryable errors

GIVEN authentication failure (401)
WHEN receiving auth error
THEN it SHALL NOT retry
AND it SHALL raise LLMServiceError immediately
AND error SHALL indicate authentication problem

GIVEN token limit exceeded (400)
WHEN receiving token limit error
THEN it SHALL NOT retry
AND it SHALL raise LLMServiceError immediately
AND error SHALL indicate token limit issue

GIVEN quota exceeded (403)
WHEN receiving quota error
THEN it SHALL NOT retry
AND it SHALL raise LLMServiceError immediately

---

### Requirement: Error Handling and Reporting

The system SHALL provide comprehensive error reporting for failures.

#### Scenario: LLMServiceError structure

GIVEN any LLM service failure
WHEN raising LLMServiceError
THEN error SHALL include descriptive message
AND error SHALL include HTTP status code (if applicable)
AND error SHALL include response body excerpt
AND error SHALL include model and endpoint used
AND error SHALL include retry count

#### Scenario: Error message clarity

GIVEN authentication failure
WHEN formatting error message
THEN it SHALL clearly indicate auth problem
AND it SHALL suggest checking API key configuration
AND it SHALL NOT expose full API key in message

GIVEN token limit exceeded
WHEN formatting error message
THEN it SHALL indicate token limit issue
AND it SHALL report input token count
AND it SHALL suggest using smaller STTF text or higher-limit model

---

### Requirement: HTTP Client Configuration

The system SHALL configure HTTP client for reliable API communication.

#### Scenario: HTTP client setup

GIVEN LLMService initialization
WHEN configuring httpx client
THEN it SHALL set timeout from Settings.request_timeout
AND it SHALL set Authorization header with Bearer token
AND it SHALL set Content-Type header to application/json
AND it SHALL enable connection pooling for reuse
AND it SHALL support async-compatible interface

#### Scenario: Request timeout handling

GIVEN API request takes too long
WHEN timeout threshold exceeded
THEN it SHALL raise TimeoutError
AND error SHALL be caught and converted to LLMServiceError
AND error SHALL indicate timeout duration
AND retry logic SHALL handle as retryable error

---

### Requirement: Logging and Observability

The system SHALL log API interactions for debugging and monitoring.

#### Scenario: Request logging

GIVEN API request about to be sent
WHEN calling generate_mindmap
THEN it SHALL log request details (endpoint, model)
AND it SHALL log input text size (character count)
AND it SHALL NOT log full STTF text (PII concern)
AND it SHALL log at INFO level for success, ERROR for failures

#### Scenario: Response logging

GIVEN API response received
WHEN processing response
THEN it SHALL log response status code
AND it SHALL log response size (character count)
AND it SHALL log generation time (latency)
AND it SHALL NOT log full Mermaid output (verbosity)

