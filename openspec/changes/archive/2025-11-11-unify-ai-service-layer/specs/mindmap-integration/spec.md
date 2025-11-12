# Specification: Mindmap Integration with Unified Service Layer

## Capability Overview

Refactors the mindmap generation functionality to use the unified AI service layer, standardizing external service calls and error handling while maintaining backward compatibility.

## MODIFIED Requirements

### Requirement: Refactor mindmap parse endpoint to use service layer

The `POST /mindmap/parse` endpoint MUST use `LLMService` instead of direct httpx calls to external mindmap service.

#### Scenario: Parse PDF and generate mindmap through service layer

**GIVEN** a paper_id and optional pdf_url
**WHEN** calling the `/mindmap/parse` endpoint
**THEN** the system MUST:
  - Accept `ParsePDFRequest` schema (paper_id, pdf_url)
  - Retrieve paper details from database (title, abstract)
  - Call `llm_service.generate_mindmap(paper_id, title, abstract, pdf_url)`
  - Delete existing mindmap data for the paper (nodes, summaries, arrows)
  - Store new mindmap nodes, summaries, and arrows in database
  - Return success response with node count
  - Maintain identical response format as current implementation

#### Scenario: Handle external mindmap service errors

**GIVEN** the `/mindmap/parse` endpoint
**WHEN** external mindmap service returns an error or times out
**THEN** the system MUST:
  - Catch `ServiceTimeoutError` and return HTTP 500 with message "思维导图生成失败: 服务超时"
  - Catch `ServiceError` and return HTTP 500 with message "思维导图生成失败: {error_message}"
  - Rollback database transaction (don't save partial data)
  - Log error details at WARNING level
  - Provide clear error message to user

### Requirement: Implement LLMService mindmap generation method

The system MUST provide a `generate_mindmap` method in `LLMService` that calls the external FastAPI mindmap service.

#### Scenario: Call external mindmap service with paper data

**GIVEN** paper_id, title, abstract, and optional pdf_url
**WHEN** calling `llm_service.generate_mindmap(...)`
**THEN** the system MUST:
  - Build request payload with all paper information
  - Make POST request to external service endpoint (e.g., `/generate`)
  - Set authentication header with bearer token from config
  - Set 120-second timeout for mindmap generation (longer than default)
  - Parse JSON response
  - Return structured mindmap data with nodeData, summaries, arrows

#### Scenario: Parse JSON response with code blocks

**GIVEN** a response from external mindmap service that may contain code blocks
**WHEN** processing the response
**THEN** the system MUST:
  - Check if response is a string containing code block markers
  - Extract JSON content from code blocks if present
  - Parse clean JSON string
  - Handle both string and direct JSON response formats
  - Raise error if JSON parsing fails

#### Scenario: Check external service availability

**GIVEN** the external mindmap service may not be configured
**WHEN** attempting to generate a mindmap
**THEN** the system MUST:
  - Check `settings.USE_EXTERNAL_MINDMAP_SERVICE` flag
  - If False, raise HTTPException with status 503 and message "外部思维导图服务暂未启用"
  - Log service unavailable event at INFO level
  - Prevent calling external service when disabled

### Requirement: Process mindmap data structure

The system MUST properly parse and structure the mindmap data returned by the external service.

#### Scenario: Extract mindmap node data

**GIVEN** mindmap response with nodeData field
**WHEN** processing the response
**THEN** the system MUST:
  - Validate that nodeData exists and contains valid data
  - Extract root node and children hierarchy
  - Return nodeData structure for database storage
  - Raise error if nodeData is missing or invalid

#### Scenario: Extract mindmap summaries

**GIVEN** mindmap response with summaries field
**WHEN** processing the response
**THEN** the system MUST:
  - Check if summaries array exists
  - Extract each summary with id, label, parent, start, end fields
  - Return summaries array (even if empty)
  - Preserve all summary fields for database storage

#### Scenario: Extract mindmap arrows

**GIVEN** mindmap response with arrows field (optional)
**WHEN** processing the response
**THEN** the system MUST:
  - Check if arrows array exists (optional field)
  - Extract each arrow with id, label, from, to, delta1, delta2, bidirectional fields
  - Return arrows array for database storage
  - Handle missing arrows field gracefully (treat as empty array)

### Requirement: Maintain mindmap API compatibility

The refactored mindmap endpoints MUST maintain 100% backward compatibility.

#### Scenario: Preserve request format

**GIVEN** the current frontend makes mindmap parse requests with specific fields
**WHEN** the backend is refactored to use LLMService
**THEN** the system MUST:
  - Accept the exact same request format
  - Use the same ParsePDFRequest Pydantic model
  - Not require any frontend changes

#### Scenario: Preserve response format for parse endpoint

**GIVEN** the current frontend expects parse response in specific format
**WHEN** the backend is refactored
**THEN** the system MUST:
  - Return identical response format
  - Include success, message, and nodeCount fields
  - Maintain same HTTP status codes

#### Scenario: Preserve node retrieval endpoint format

**GIVEN** the `/mindmap/{paper_id}/nodes` endpoint returns mindmap nodes
**WHEN** the service layer is refactored
**THEN** the system MUST:
  - Return same list of MindmapNode objects
  - Maintain same database query logic
  - Return identical field structure

#### Scenario: Preserve summaries and arrows endpoints

**GIVEN** the summaries and arrows endpoints
**WHEN** the service layer is refactored
**THEN** the system MUST:
  - Return same data structures
  - Maintain same database query logic
  - Return identical response formats

## Cross-References

- **Depends on**: `service-client` capability
- **Related to**: `search-integration`, `idea-generation` capabilities
