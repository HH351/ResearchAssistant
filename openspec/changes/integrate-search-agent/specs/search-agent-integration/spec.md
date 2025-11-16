# Search Agent Integration

## ADDED Requirements

### Requirement: Search agent HTTP client
The backend MUST connect to the external search agent service using configurable host and port settings.

#### Scenario: Client initialization with config
**Given** SEARCH_API_HOST and SEARCH_API_PORT are set in .env
**When** the application starts
**Then** an HTTP client is created with base URL `http://{host}:{port}`
**And** the client is configured for async operations with 120s timeout

#### Scenario: Service health check
**Given** the search agent service is configured
**When** the backend needs to verify connectivity
**Then** it can check service health via GET /health or similar
**And** log connection status for monitoring

### Requirement: Async task-based paper search
Users MUST be able to search for academic papers using natural language queries that are processed asynchronously with task tracking.

#### Scenario: Create search task with user query
**Given** a user enters the search query "深度学习目标检测综述，最近三年"
**When** the search is initiated
**Then** a POST request to /tasks/search is made with `{"user_query": "<query>"}`
**And** a task_id is returned immediately (HTTP 202 Accepted)
**And** the user interface shows a "Searching..." state

#### Scenario: Poll for task completion
**Given** a search task with ID "abc-123" has been created
**When** the backend polls GET /tasks/abc-123 every 1-2 seconds
**Then** the response includes status ("created"|"parsing"|"searching"|"ranking"|"completed"|"failed")
**And** includes progress information with overall_percent and stage_description
**And** when status becomes "completed", results are available in the response

#### Scenario: Handle failed search task
**Given** a search task fails due to LLM parsing error
**When** the task status is polled
**Then** status is "failed" with error message
**And** the user sees a friendly error message suggesting query simplification
**And** the error is logged for monitoring

### Requirement: Enriched paper metadata
Search results MUST include enhanced metadata beyond basic paper information, including PDF URLs and author metrics.

#### Scenario: Results include PDF download links
**Given** search results are returned from the agent
**When** a paper has an open-access PDF available
**Then** the pdf_url field contains a direct download link
**And** open_access field is true
**And** the frontend can display a download button

#### Scenario: Results include author authority metrics
**Given** search results include author information
**When** first author H-index is available
**Then** first_author_hindex field is populated
**And** influential_citations field shows quality-adjusted citation count
**And** UI can sort/filter by author authority

### Requirement: Multi-source search aggregation
The search agent MUST query multiple academic databases and intelligently merge results.

#### Scenario: Query multiple sources concurrently
**Given** a search query "transformer architecture"
**When** the search task executes
**Then** the agent queries Semantic Scholar, OpenAlex, and arXiv in parallel
**And** progress shows status for each source individually
**And** results are deduplicated and merged

#### Scenario: Handle partial source failures
**Given** a search task is running
**When** one source (e.g., arXiv) fails but others succeed
**Then** the task still completes successfully
**And** results from successful sources are returned
**And** source failure is noted in progress but doesn't fail the task

### Requirement: Configurable search parameters
Search behavior MUST be configurable via environment variables for deployment flexibility.

#### Scenario: Default paper count configuration
**Given** DEFAULT_PAPER_COUNT=10 in .env
**When** a search is performed without specifying result count
**Then** the query requests 10 papers from the search agent
**And** LLM prompt includes "返回10篇论文" or "max_results: 10"

#### Scenario: Override default paper count per request
**Given** DEFAULT_PAPER_COUNT=10 in .env
**When** a search request specifies limit=50
**Then** the search agent is asked for 50 results
**And** the default is ignored for this specific request

#### Scenario: Service endpoint configuration
**Given** SEARCH_API_HOST=192.168.1.100 and SEARCH_API_PORT=9000
**When** the application starts
**Then** all search requests are sent to http://192.168.1.100:9000
**And** no hardcoded URLs are used in the code

### Requirement: Router layer with pre-request validation
The system MUST provide a FastAPI router layer that validates requests before calling the search agent service, following the pattern established by summary_router.py.

#### Scenario: Create dedicated search router
**Given** the backend follows the summary_router.py pattern
**When** the search functionality is implemented
**Then** a new file `backend/routers/search_router.py` is created
**And** it uses router prefix="/api/v1" and tags=["Search"]
**And** it is registered in main.py with `app.include_router(search_router.router)`

#### Scenario: Validate query before search
**Given** a user submits a search with query "ab"
**When** the router receives the request
**Then** validation rejects it with HTTP 400 "Query too short"
**And** the search agent service is not called
**And** the user sees an error message

#### Scenario: Optional search history logging
**Given** a search request includes workspace_id
**When** the search completes successfully
**Then** the query is logged to search history table
**And** includes user_id, workspace_id, query, timestamp, result_count
**And** this enables analytics and user query history

#### Scenario: Router in Swagger documentation
**Given** the search router is registered
**When** a developer visits /docs
**Then** search endpoints appear in Swagger UI
**And** POST /api/v1/search is documented
**And** GET /api/v1/search/tasks/{task_id} is documented

## REMOVED Requirements

### Requirement: Direct Semantic Scholar API access
The backend no longer needs direct integration with Semantic Scholar API for paper search.

**Rationale**: The search agent service aggregates multiple sources including Semantic Scholar, eliminating the need for direct integration. The search agent provides a superset of S2 functionality with better results.

**Impact**: `backend/services/search_service.py` will be replaced. Any direct usage of AIServiceClient for search operations will be removed.
