# Tasks: Integrate Search Agent Service

## Phase 1: Backend Configuration and Client

### Task 1.1: Add search agent environment variables
- [ ] Add SEARCH_API_HOST, SEARCH_API_PORT, DEFAULT_PAPER_COUNT to `backend/config.py` Settings class
- [ ] Add default values: host="localhost", port=8066, default_count=10
- [ ] Update `backend/.env.example` with new variables and documentation comments
- [ ] Verify config loads correctly with `python -c "from config import get_settings; print(get_settings())"`

**Dependencies**: None
**Validation**: Config values accessible from settings object

### Task 1.2: Create search agent HTTP client
- [ ] Create `backend/services/search_agent_client.py` with AsyncClient wrapper
- [ ] Implement `__init__(base_url, timeout=120.0)` with httpx.AsyncClient
- [ ] Add `create_search_task(query: str, max_results: int)` → task_id
- [ ] Add `get_task_status(task_id: str)` → TaskStatus response
- [ ] Add `wait_for_completion(task_id: str, poll_interval: float)` → results
- [ ] Include proper error handling for network errors, timeouts

**Dependencies**: Task 1.1
**Validation**: Manual test with running search service: `pytest tests/test_search_client.py` (create simple test)

### Task 1.3: Define response schemas
- [ ] Add `TaskStatus`, `ProgressInfo`, `SourceProgress` Pydantic models to `backend/schemas.py`
- [ ] Add `SearchAgentResult` schema matching search_api.md response structure
- [ ] Extend `PaperSearchResult` class with new fields: pdf_url, first_author_hindex, influential_citations
- [ ] Ensure backward compatibility: new fields are Optional[]

**Dependencies**: None (parallel with 1.2)
**Validation**: Schema validation tests, mypy type checking passes

## Phase 2: Service Layer Integration

### Task 2.1: Create SearchAgentService
- [ ] Create `backend/services/search_agent_service.py` with SearchAgentService class
- [ ] Implement `search_papers(query: str, limit: int)` method using async task API
- [ ] Add result mapping from SearchAgentResult → PaperSearchResult
- [ ] Implement adaptive polling with exponential backoff (1s → 3s max)
- [ ] Add comprehensive error handling (service unavailable, task failed, timeout)
- [ ] Include logging for search operations and errors

**Dependencies**: Task 1.2, Task 1.3
**Validation**: Unit tests for result mapping, integration test with real service

### Task 2.2: Add dependency injection helper
- [ ] Create `get_search_agent_service()` dependency function in `backend/dependencies.py`
- [ ] Initialize SearchAgentClient with config values
- [ ] Return SearchAgentService instance
- [ ] Follow pattern of existing dependencies (get_db, get_ai_service)

**Dependencies**: Task 2.1
**Validation**: Verify injection works in router endpoint

## Phase 3: Router Layer (Following summary_router.py Pattern)

### Task 3.1: Create search router
- [ ] Create new file `backend/routers/search_router.py` following `summary_router.py` pattern
- [ ] Add router with prefix="/api/v1" and tags=["Search"]
- [ ] Define SearchRequest Pydantic model (query, limit, workspace_id fields)
- [ ] Import necessary dependencies (get_current_user, get_db, get_search_agent_service)

**Dependencies**: Task 2.2
**Validation**: Router imports successfully, no syntax errors

### Task 3.2: Implement search endpoint with validation
- [ ] Add `POST /api/v1/search` endpoint
- [ ] Implement pre-request validation (query length min 3 chars)
- [ ] Use DEFAULT_PAPER_COUNT if limit not specified
- [ ] Call SearchAgentService.search_papers()
- [ ] Return results in consistent format: `{"results": [...], "query": "...", "count": n}`
- [ ] Add error handling for service unavailable (HTTP 503), validation errors (HTTP 400)

**Dependencies**: Task 3.1
**Validation**: Curl tests pass, frontend receives expected format

### Task 3.3: Implement task status endpoint
- [ ] Add `GET /api/v1/search/tasks/{task_id}` endpoint
- [ ] Call SearchAgentService.get_task_status(task_id)
- [ ] Return TaskStatus schema with progress information
- [ ] Handle 404 for non-existent or expired tasks
- [ ] Require authentication (current_user dependency)

**Dependencies**: Task 3.1
**Validation**: Curl test to verify progress updates work

### Task 3.4: Register router in main.py
- [ ] Import search_router in `backend/main.py`
- [ ] Register with `app.include_router(search_router.router)`
- [ ] Verify router appears in /docs Swagger UI
- [ ] Test endpoints are accessible at `/api/v1/search` and `/api/v1/search/tasks/{id}`

**Dependencies**: Task 3.2, Task 3.3
**Validation**: Swagger docs show new endpoints, manual test passes

## Phase 4: Optional Enhancements

### Task 4.1: Add search history logging (Optional)
- [ ] Create SearchHistory model in `backend/models.py` (user_id, workspace_id, query, timestamp, result_count)
- [ ] Add database migration for search_history table
- [ ] Implement logging in search_router.py when workspace_id provided
- [ ] Add endpoint to retrieve user's search history (optional)

**Dependencies**: Task 3.2
**Validation**: Search history saved to database, retrievable via query

## Phase 5: Cleanup and Documentation

### Task 5.1: Remove old search service
- [ ] Remove `backend/services/search_service.py` (old Semantic Scholar client)
- [ ] Remove AIServiceClient usage for search (keep for other features if used)
- [ ] Remove SEMANTIC_SCHOLAR_API_KEY from .env.example if only used for search
- [ ] Remove any search-related code from papers_router.py (if applicable)

**Dependencies**: Task 3.2 (ensure new service works first)
**Validation**: Application still runs, no import errors, search still works

### Task 5.2: Update documentation
- [ ] Add search agent setup instructions to README.md or setup docs
- [ ] Document required environment variables in .env.example comments
- [ ] Add API documentation to openapi.json or FastAPI /docs
- [ ] Include curl examples for testing search endpoints

**Dependencies**: All previous tasks
**Validation**: Documentation is clear and accurate

## Phase 6: Frontend Integration (Optional - Future Enhancement)

### Task 6.1: Add progress tracking UI
- [ ] Create ProgressIndicator component showing stage and percentage
- [ ] Update search page/component to poll task status
- [ ] Display per-source progress details
- [ ] Add cancel/retry buttons for failed searches

**Dependencies**: Task 3.3
**Validation**: Manual UI testing, progress updates visible

### Task 6.2: Enhance search results display
- [ ] Show PDF download buttons when pdf_url available
- [ ] Display author H-index and influential citation metrics
- [ ] Add sorting by relevance, citations, author authority
- [ ] Update result cards with enriched metadata

**Dependencies**: Task 6.1 (parallel)
**Validation**: Manual testing, verify all metadata displays correctly

## Validation Gates

**After Phase 1**: Config loads, client can connect to service
**After Phase 2**: Backend can search and get results programmatically
**After Phase 3**: Router layer works, endpoints accessible at /api/v1/search
**After Phase 4**: Search history logging works (if implemented)
**After Phase 5**: Old code removed, docs updated, clean codebase
**After Phase 6**: Full UX with progress tracking (if implemented)

## Rollback Plan

If integration fails:
1. Remove search_router.py registration from main.py
2. Delete new files (search_router.py, search_agent_client.py, search_agent_service.py)
3. Restore search_service.py from git history (if deleted)
4. Revert .env.example and config.py changes
5. Rollback database migration if search history was added
6. System returns to Semantic Scholar-based search

## Performance Targets

- Search task creation: < 100ms
- Task status polling response: < 50ms
- Full search completion: 5-20s for standard queries, up to 60s for complex
- Frontend progress update latency: < 2s (polling interval)
