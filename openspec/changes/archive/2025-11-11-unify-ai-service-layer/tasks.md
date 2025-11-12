# Implementation Tasks: Unify AI Service Layer

## Phase 1: Foundation - Unified Service Client (3-4 days)

### 1.1. Create AIServiceClient base class
**Priority**: High | **Estimated Time**: 1 day
- **File**: `backend/services/ai_service_client.py`
- **Tasks**:
  - Create `AIServiceClient` class with initialization parameters (base_url, api_key, timeout, max_retries)
  - Initialize `httpx.AsyncClient` with connection pooling
  - Implement `request()` method with error handling
  - Implement retry logic with exponential backoff (1s, 2s, 4s)
  - Create custom exception classes (ServiceTimeoutError, ServiceRateLimitError, ServiceError, ServiceClientError)
  - Implement connection pooling configuration
  - Add request/response logging at DEBUG level
- **Validation**: Unit tests for retry logic, error handling, logging

### 1.2. Create service adapters
**Priority**: High | **Estimated Time**: 1 day
- **Files**: `backend/services/search_service.py`, `backend/services/llm_service.py`
- **Tasks**:
  - Create `SearchService` class with constructor accepting AIServiceClient
  - Create `LLMService` class with constructor accepting AIServiceClient
  - Add type hints and docstrings for all methods
  - Define return type schemas (use existing Pydantic models where possible)
- **Validation**: Verify imports work, classes can be instantiated

### 1.3. Configure service settings
**Priority**: High | **Estimated Time**: 0.5 days
- **File**: `backend/config.py`
- **Tasks**:
  - Add service URL settings (SEMANTIC_SCHOLAR_API_URL, LLM_API_URL, EXTERNAL_MINDMAP_API_URL)
  - Add service key settings (SEMANTIC_SCHOLAR_API_KEY, LLM_API_KEY, EXTERNAL_MINDMAP_API_KEY)
  - Add client configuration (SERVICE_TIMEOUT=30.0, SERVICE_MAX_RETRIES=3, SERVICE_MAX_CONNECTIONS=100)
  - Add boolean flag USE_EXTERNAL_MINDMAP_SERVICE (default: False)
  - Update `.env.example` with new configuration variables
- **Validation**: Settings load correctly from environment

### 1.4. Create dependency injection functions
**Priority**: High | **Estimated Time**: 0.5 days
- **File**: `backend/dependencies.py` (new file)
- **Tasks**:
  - Create `get_search_service()` function with @lru_cache()
  - Create `get_llm_service()` function with @lru_cache()
  - Initialize AIServiceClient in each function with appropriate config
  - Return configured service instances
- **Validation**: Functions return cached instances, configuration applied correctly

### 1.5. Unit tests for service layer
**Priority**: Medium | **Estimated Time**: 1 day
- **File**: `backend/tests/test_ai_service_client.py`, `backend/tests/test_search_service.py`, `backend/tests/test_llm_service.py`
- **Tasks**:
  - Test AIServiceClient retry logic with mock responses
  - Test error handling for timeout, rate limit, server error
  - Test SearchService method signatures and return types
  - Test LLMService method signatures and return types
  - Test dependency injection caching
  - Mock httpx responses using pytest-httpx or similar
- **Validation**: All tests pass, coverage >80%

## Phase 2: Search Integration (2-3 days)

### 2.1. Implement SearchService.search_papers
**Priority**: High | **Estimated Time**: 0.5 days
- **File**: `backend/services/search_service.py`
- **Tasks**:
  - Build Semantic Scholar API URL with query parameters
  - Add required fields parameter
  - Set authentication header
  - Call AIServiceClient.request() with GET method
  - Parse response JSON
  - Map papers to required format
  - Return list of PaperSearchResult objects
- **Validation**: Unit test with mock API response

### 2.2. Implement SearchService URL generation for PDFs
**Priority**: Medium | **Estimated Time**: 0.5 days
- **File**: `backend/services/search_service.py`
- **Tasks**:
  - Add helper method to construct arXiv PDF URLs
  - Extract arXiv ID from externalIds field
  - Build URL: `https://arxiv.org/pdf/{arXivId}.pdf`
  - Handle missing arXiv ID (set pdf_url to None)
  - Create author mapping logic
- **Validation**: Test with sample Semantic Scholar responses

### 2.3. Refactor papers_router search endpoint
**Priority**: High | **Estimated Time**: 0.5 days
- **File**: `backend/routers/papers_router.py`
- **Tasks**:
  - Import `get_search_service` from dependencies
  - Add `search_service: SearchService = Depends(get_search_service)` to function signature
  - Replace httpx client code with call to `search_service.search_papers()`
  - Update error handling to catch ServiceError exceptions
  - Remove old httpx import and client creation code
- **Validation**: Endpoint returns same format, manual API test with Swagger UI

### 2.4. Test search endpoint integration
**Priority**: High | **Estimated Time**: 0.5 days
- **Files**: Integration testing
- **Tasks**:
  - Start backend server
  - Test search with various queries via Swagger UI
  - Verify response format matches previous implementation
  - Test error cases (timeout, rate limit)
  - Verify connection pooling works (make 10+ concurrent requests)
- **Validation**: All tests pass, response times acceptable

### 2.5. Remove duplicated code
**Priority**: Medium | **Estimated Time**: 0.5 days
- **File**: `backend/routers/papers_router.py`
- **Tasks**:
  - Remove direct httpx import if no longer needed
  - Remove any other duplicated HTTP client patterns
  - Verify no direct external API calls remain in router
- **Validation**: Code review, search for remaining httpx usage in routers

## Phase 3: Mindmap Integration (2-3 days)

### 3.1. Implement LLMService.generate_mindmap
**Priority**: High | **Estimated Time**: 1 day
- **File**: `backend/services/llm_service.py`
- **Tasks**:
  - Implement `generate_mindmap(paper_id, title, abstract, pdf_url)` method
  - Build request payload for external mindmap service
  - Set extended timeout (120 seconds) for generation
  - Call AIServiceClient.request() with POST method
  - Parse JSON response (handle code blocks with parse_json helper)
  - Return structured mindmap data
- **Validation**: Unit test with mock external service

### 3.2. Create parse_json helper in LLMService
**Priority**: Medium | **Estimated Time**: 0.5 days
- **File**: `backend/services/llm_service.py`
- **Tasks**:
  - Move parse_json function from mindmap_router to llm_service
  - Test with various response formats (code blocks, direct JSON)
  - Handle both string and dict responses
- **Validation**: Tests for different JSON formats

### 3.3. Refactor mindmap_router parse endpoint
**Priority**: High | **Estimated Time**: 0.5 days
- **File**: `backend/routers/mindmap_router.py`
- **Tasks**:
  - Import `get_llm_service` from dependencies
  - Add `llm_service: LLMService = Depends(get_llm_service)` to function signature
  - Replace `call_external_mindmap_service()` with call to `llm_service.generate_mindmap()`
  - Update error handling to catch ServiceError exceptions
  - Remove old `call_external_mindmap_service()` function
  - Keep database operations (delete old data, save new data)
- **Validation**: Endpoint works, saves data correctly

### 3.4. Check USE_EXTERNAL_MINDMAP_SERVICE flag
**Priority**: Medium | **Estimated Time**: 0.5 days
- **File**: `backend/routers/mindmap_router.py`
- **Tasks**:
  - Add check for `settings.USE_EXTERNAL_MINDMAP_SERVICE` at start of `parse_pdf_to_mindmap`
  - If False, raise HTTPException with 503 status and message "外部思维导图服务暂未启用"
  - This ensures graceful failure when service not configured
- **Validation**: Test with flag True and False

### 3.5. Test mindmap generation integration
**Priority**: High | **Estimated Time**: 0.5 days
- **Files**: Integration testing
- **Tasks**:
  - Upload test PDF
  - Call mindmap parse endpoint
  - Verify database saves nodes, summaries, arrows
  - Check response format
  - Verify error handling works (simulate service failure)
  - Test without external service (flag disabled)
- **Validation**: Complete flow works end-to-end

### 3.6. Verify endpoint compatibility
**Priority**: Medium | **Estimated Time**: 0.5 days
- **Files**: `backend/routers/mindmap_router.py`
- **Tasks**:
  - Test GET /nodes endpoint still works
  - Test GET /summaries endpoint still works
  - Test GET /arrows endpoint still works
  - Verify no database schema changes needed
- **Validation**: All endpoints return data correctly

## Phase 4: Mock Idea Generation Implementation (1-2 days)

### 4.1. Implement mock research ideas in LLMService
**Priority**: High | **Estimated Time**: 0.5 days
- **File**: `backend/services/llm_service.py`
- **Tasks**:
  - Implement `generate_research_ideas(papers, research_interests)` method
  - Return hardcoded array of 3 mock ideas (same as current implementation)
  - Include metadata: title, description, methodology
  - Include scoring: novelty_score and feasibility_score
  - Add docstring: "Generate mock research ideas. Returns hardcoded examples for demo."
  - Add TODO comment: "Replace with actual LLM API call when external service is ready"
  - Log mock generation: "Using mock idea generation (not calling LLM API)"
- **Validation**: Method returns correct mock data structure

### 4.2. Implement input validation for idea generation
**Priority**: Medium | **Estimated Time**: 0.5 days
- **File**: `backend/routers/idea_router.py`
- **Tasks**:
  - Validate papers list is not empty
  - Validate paper IDs exist in database
  - Limit maximum papers to 10 (match current mock behavior)
  - Skip non-existent papers with INFO log
  - Return HTTP 400 if validation fails
- **Validation**: Test validation scenarios

### 4.3. Refactor idea_router generate endpoint
**Priority**: High | **Estimated Time**: 0.5 days
- **File**: `backend/routers/idea_router.py`
- **Tasks**:
  - Import `get_llm_service` from dependencies
  - Add `llm_service: LLMService = Depends(get_llm_service)` to function signature
  - Remove static mock data array from router (move to LLMService)
  - Add validation logic for papers list
  - Call `llm_service.generate_research_ideas(...)`
  - Maintain same response format with message field
  - Preserve mock message: "这是示例Idea。实际部署中，此处会调用LLM API..."
- **Validation**: Endpoint returns mock ideas through service layer

### 4.4. Refactor idea_router novelty-check endpoint
**Priority**: Medium | **Estimated Time**: 0.5 days
- **File**: `backend/routers/idea_router.py`
- **Tasks**:
  - Import `get_search_service` from dependencies
  - Add `search_service: SearchService = Depends(get_search_service)` to function signature
  - Replace direct httpx call with `search_service.search_papers(...)`
  - Maintain current novelty score calculation logic
  - Update error handling to use service layer
- **Validation**: Novelty check works correctly with SearchService

### 4.5. Define types for future real integration
**Priority**: Low | **Estimated Time**: 0.25 days
- **File**: `backend/services/llm_service.py`
- **Tasks**:
  - Define `PaperContext` type hint (paper_id: str, title: str, abstract: str)
  - Define `ResearchIdea` type hint with all fields
  - Document that types are for future LLM integration
  - Keep type hints even in mock implementation for consistency
- **Validation**: Type hints are correct and documented

### 4.6. Document mock implementation clearly
**Priority**: Low | **Estimated Time**: 0.25 days
- **Files**: `backend/services/llm_service.py`, `backend/routers/idea_router.py`
- **Tasks**:
  - Add docstring explaining mock behavior
  - Add inline comments showing where real API call will go
  - Update API schema docstrings if needed
  - Document future integration steps in code comments
- **Validation**: Documentation is clear and helpful

### 4.7. Test mock idea generation integration
**Priority**: High | **Estimated Time**: 0.5 days
- **Files**: Integration testing
- **Tasks**:
  - Create test workspace with papers
  - Select 2-3 papers in frontend
  - Call generate ideas endpoint
  - Verify response contains exactly 3 mock ideas
  - Verify ideas match current hardcoded data
  - Verify message field is present
  - Test error cases (empty paper list, invalid IDs)
- **Validation**: Mock generation works through LLMService

### 4.8. Verify API compatibility
**Priority**: Medium | **Estimated Time**: 0.5 days
- **Files**: `backend/routers/idea_router.py`
- **Tasks**:
  - Ensure request/response schemas unchanged
  - Verify all endpoints maintain same contracts
  - Check other endpoints (/cards, POST /, GET /cards, DELETE /{id})
- **Validation**: API contracts match previous implementation

## Phase 5: Testing and Validation (1-2 days)

### 5.1. Integration testing
**Priority**: High | **Estimated Time**: 0.5 days
- **Tasks**:
  - Test all three features end-to-end
  - Verify search returns results (real Semantic Scholar API)
  - Verify mindmap generation works (external FastAPI service)
  - Verify idea generation produces mock data through LLMService
  - Test error scenarios across all features
  - Verify mock generation log messages appear
- **Validation**: All features work correctly with unified service layer

### 5.2. Performance testing
**Priority**: Medium | **Estimated Time**: 0.5 days
- **Tasks**:
  - Make 10 concurrent search requests, measure response times
  - Compare response times with old implementation (should be within 10%)
  - Check connection pooling effectiveness
  - Monitor for memory leaks
  - Verify mock data generation has minimal overhead
- **Validation**: Performance acceptable, no regressions

### 5.3. Code review and cleanup
**Priority**: Medium | **Estimated Time**: 0.5 days
- **Tasks**:
  - Review code for style consistency
  - Remove any unused imports
  - Add comments where needed
  - Verify TODO comments for future LLM integration
  - Check docstrings explain mock behavior
- **Validation**: Code quality meets project standards

### 5.4. Documentation updates
**Priority**: Low | **Estimated Time**: 0.5 days
- **Files**: `CLAUDE.md`, code comments
- **Tasks**:
  - Document new service layer architecture
  - Update backend architecture section
  - Document mock implementation approach
  - Add instructions for future real API integration
  - Explain how to swap mock for real implementation
- **Validation**: Documentation accurate and helpful

## Success Metrics

- ✅ All three features (search, mindmap, idea generation) use unified service layer
- ✅ Idea generation maintains current mock data behavior
- ✅ Code duplication reduced by >60% (measured by lines of removed duplicated HTTP client code)
- ✅ Response times within 10% of current implementation
- ✅ Zero breaking changes to existing API contracts
- ✅ Clean abstraction layer ready for future real FastAPI integration
- ✅ >80% unit test coverage for new service layer
- ✅ Integration tests pass for all features
- ✅ Clear documentation on how to enable real API integration in the future

## Dependencies and Prerequisites

### External Dependencies
- Access to Semantic Scholar API (already configured)
- Access to external mindmap service (if USE_EXTERNAL_MINDMAP_SERVICE=True)
- **No LLM API required** (idea generation uses mock data)

### Internal Dependencies
- Backend must be running and accessible
- Database must be initialized with required tables
- .env file configured with API keys for Semantic Scholar

### Parallelizable Work
- Tasks 1.1, 1.2, 1.3 (client, adapters, config) can be done in parallel
- Tasks 2.1 and 3.1 (search and mindmap implementation) can be done in parallel
- Tasks 4.1 and 4.2 (mock implementation and validation) can be done in parallel

### Sequential Dependencies
- Task 1.1 must complete before 1.2
- Tasks 1.1-1.4 must complete before Phase 2
- Task 2.1 must complete before 2.3
- Task 3.1 must complete before 3.3
- Mock LLMService (4.1) must complete before router refactoring (4.3)
