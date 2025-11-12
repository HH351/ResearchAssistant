# Design: Unified AI Service Layer

## Architectural Goals

1. **Single Responsibility**: Service communication logic isolated from business logic
2. **Interface Segregation**: Clear contracts for different service types (search vs generation)
3. **Dependency Inversion**: Business logic depends on abstractions, not concrete implementations
4. **Open/Closed**: Easy to extend with new services without modifying existing code

## Proposed Architecture

### Layer Structure

```
┌─────────────────────────────────────────────────────────────┐
│                    API Router Layer                          │
│  (papers_router.py, mindmap_router.py, idea_router.py)      │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                  Service Layer (NEW)                         │
│  - AIServiceClient (base client)                            │
│  - SearchServiceAdapter                                     │
│  - LLMServiceAdapter                                        │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              External Services (Existing)                    │
│  - Semantic Scholar API                                     │
│  - 阿里云通义千问 (Qwen)                                     │
│  - External Mindmap FastAPI Service                         │
└─────────────────────────────────────────────────────────────┘
```

### Core Components

#### 1. AIServiceClient (Base Client)

```python
# backend/services/ai_service_client.py

class AIServiceClient:
    """Base client for all external AI service communications"""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout: float = 30.0,
        max_retries: int = 3
    ):
        self.base_url = base_url
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            limits=httpx.Limits(max_connections=100)
        )

    async def request(
        self,
        method: str,
        endpoint: str,
        **kwargs
    ) -> Dict[str, Any]:
        """Unified request method with error handling and retries"""
        # Implementation with:
        # - Automatic retry logic with exponential backoff
        # - Consistent error handling
        # - Request/response logging
        # - Metrics collection
        pass

    async def close(self):
        """Cleanup resources"""
        await self.client.aclose()
```

#### 3.1. Mock vs Real Implementation Strategy

The architecture is designed to support both mock data (current) and real API calls (future):

**Current Implementation (Mock Data):**
- **Search**: Real Semantic Scholar API calls (uses actual external service)
- **Mindmap**: Conditional - real external FastAPI service if `USE_EXTERNAL_MINDMAP_SERVICE=True`
- **Brainstorming/Ideas**: Mock data - returns hardcoded examples, not calling LLM API

**Future Integration Path:**
To enable real LLM API integration, simply update `LLMService.generate_research_ideas()`:

```python
# Current (mock)
def generate_research_ideas(...) -> List[ResearchIdea]:
    # Return hardcoded mock data
    return [
        {
            "title": "Example idea 1",
            "description": "...",
            "methodology": "...",
            "novelty_score": 4,
            "feasibility_score": 3
        },
        # ... more mock ideas
    ]

# Future (real API)
def generate_research_ideas(...) -> List[ResearchIdea]:
    # Build prompt with papers context
    prompt = build_prompt(papers, research_interests)

    # Call real LLM API
    response = await self.client.request(
        method="POST",
        endpoint="/generate",
        json={"prompt": prompt, "max_tokens": 2000}
    )

    # Parse response and return ideas
    return parse_ideas(response)
```

This approach provides:
- ✅ Immediate functionality with mock data
- ✅ Clean interface ready for real integration
- ✅ Zero breaking changes when swapping mock → real
- ✅ Easy to test both paths

#### 2. Service Adapters

```python
# backend/services/search_service.py

class SearchService:
    """Adapter for Semantic Scholar and other search services"""

    def __init__(self, client: AIServiceClient):
        self.client = client

    async def search_papers(
        self,
        query: str,
        limit: int = 10,
        offset: int = 0
    ) -> List[PaperSearchResult]:
        """Search academic papers"""
        # Uses AIServiceClient for consistent error handling
        pass

    async def get_paper_details(self, paper_id: str) -> PaperDetails:
        """Get detailed paper information"""
        pass

# backend/services/llm_service.py

class LLMService:
    """Adapter for LLM-based generation services"""

    def __init__(self, client: AIServiceClient):
        self.client = client

    async def generate_mindmap(
        self,
        paper_id: str,
        title: str,
        abstract: str,
        pdf_url: Optional[str] = None
    ) -> MindmapData:
        """Generate mindmap from paper content"""
        pass

    async def generate_research_ideas(
        self,
        papers: List[PaperContext],
        research_interests: str
    ) -> List[ResearchIdea]:
        """Generate research ideas based on papers"""
        pass
```

#### 3. Configuration Management

```python
# backend/config.py (extend existing)

class Settings(BaseSettings):
    # Existing settings...

    # Service URLs
    SEMANTIC_SCHOLAR_API_URL: str = "https://api.semanticscholar.org/graph/v1"
    SEMANTIC_SCHOLAR_API_KEY: str

    LLM_API_URL: str
    LLM_API_KEY: str
    LLM_MODEL: str = "qwen-max"

    EXTERNAL_MINDMAP_API_URL: Optional[str] = None
    EXTERNAL_MINDMAP_API_KEY: Optional[str] = None

    # Client configuration
    SERVICE_TIMEOUT: float = 30.0
    SERVICE_MAX_RETRIES: int = 3
    SERVICE_MAX_CONNECTIONS: int = 100
```

### Dependency Injection

```python
# backend/dependencies.py (new file)

from functools import lru_cache
from services.ai_service_client import AIServiceClient
from services.search_service import SearchService
from services.llm_service import LLMService
from config import settings

@lru_cache()
def get_search_service() -> SearchService:
    client = AIServiceClient(
        base_url=settings.SEMANTIC_SCHOLAR_API_URL,
        api_key=settings.SEMANTIC_SCHOLAR_API_KEY,
        timeout=settings.SERVICE_TIMEOUT,
        max_retries=settings.SERVICE_MAX_RETRIES
    )
    return SearchService(client)

@lru_cache()
def get_llm_service() -> LLMService:
    client = AIServiceClient(
        base_url=settings.LLM_API_URL,
        api_key=settings.LLM_API_KEY,
        timeout=settings.SERVICE_TIMEOUT,
        max_retries=settings.SERVICE_MAX_RETRIES
    )
    return LLMService(client)
```

### Router Refactoring Pattern

```python
# backend/routers/papers_router.py (refactored)

from dependencies import get_search_service

@router.post("/search")
async def search_papers(
    search_data: PaperSearch,
    search_service: SearchService = Depends(get_search_service),
    current_user: User = Depends(get_current_user)
):
    """Search papers using unified service layer"""
    try:
        papers = await search_service.search_papers(
            query=search_data.query,
            limit=search_data.limit,
            offset=search_data.offset
        )
        return {'data': {'papers': papers, 'total': len(papers)}}
    except ServiceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail)
```

### 3.1. SearchService Implementation

```python
# backend/services/search_service.py

class SearchService:
    """Adapter for Semantic Scholar API (uses real external service)"""

    def __init__(self, client: AIServiceClient):
        self.client = client

    async def search_papers(
        self,
        query: str,
        limit: int = 10,
        offset: int = 0
    ) -> List[PaperSearchResult]:
        """Search academic papers using Semantic Scholar API"""
        # Real API call
        response = await self.client.request(
            method="GET",
            endpoint=f"/paper/search?query={query}&limit={limit}&offset={offset}"
        )
        return self._format_results(response)
```

### 3.2. LLMService Implementation (Mock)

```python
# backend/services/llm_service.py

class LLMService:
    """Adapter for LLM-based generation (currently mock, future: real API)"""

    def __init__(self, client: AIServiceClient):
        self.client = client  # Client ready for future use

    async def generate_research_ideas(
        self,
        papers: List[PaperContext],
        research_interests: str
    ) -> List[ResearchIdea]:
        """
        Generate mock research ideas.

        TODO: Replace with actual LLM API call for real integration.
        """
        # Current: Return mock data
        logger.info("Using mock idea generation (not calling LLM API)")

        return [
            {
                "title": "基于多模态学习的论文理解系统",
                "description": "结合视觉和文本信息，使用多模态Transformer架构...",
                "methodology": "1. 使用LayoutLM提取文档结构\n2. 融合图像编码器...",
                "novelty_score": 4,
                "feasibility_score": 3
            },
            # ... 2 more mock ideas
        ]

    async def generate_mindmap(...) -> MindmapData:
        """Generate mindmap (calls external FastAPI service if enabled)"""
        if not settings.USE_EXTERNAL_MINDMAP_SERVICE:
            raise HTTPException(status_code=503, detail="外部思维导图服务暂未启用")

        # Real external service call
        return await self.client.request(
            method="POST",
            endpoint="/generate",
            json={"paper_id": paper_id, "title": title, ...}
        )
```

## Key Design Decisions

### 1. Adapter Pattern Over Direct Client Usage

**Decision**: Create service-specific adapters (`SearchService`, `LLMService`) rather than using `AIServiceClient` directly in routers.

**Rationale**:
- Encapsulates service-specific logic (e.g., parsing Semantic Scholar responses)
- Makes it easy to swap service providers
- Provides clean API for business logic
- Easier to mock in tests

### 2. httpx.AsyncClient with Connection Pooling

**Decision**: Use `httpx.AsyncClient` with connection pooling instead of creating new clients per request.

**Rationale**:
- Better performance through connection reuse
- Configurable connection limits prevent resource exhaustion
- Async-compatible for FastAPI's async route handlers
- Built-in timeout and retry support

### 3. Centralized Error Handling

**Decision**: Implement consistent error handling in `AIServiceClient.request()` method.

**Rationale**:
- All external service errors handled consistently
- Automatic retry with exponential backoff
- Proper error categorization (timeout, rate limit, server error)
- Reduces boilerplate in service adapters

### 4. LRU-Cached Service Dependencies

**Decision**: Use `@lru_cache()` for service dependency functions.

**Rationale**:
- Single instance of each service client per application lifetime
- Connection pooling more effective with persistent clients
- Reduces client initialization overhead
- Thread-safe for FastAPI's concurrent request handling

### 5. Backward Compatibility Priority

**Decision**: Maintain identical API contracts with existing routers.

**Rationale**:
- Zero changes required in frontend code
- Safer refactoring with lower risk
- Can be deployed incrementally
- Easier to revert if issues arise

## Alternatives Considered

### Alternative 1: Direct Client Pattern

**Approach**: Use httpx client directly in each router without abstraction.

**Rejected because**:
- No code duplication reduction
- No centralized configuration
- Difficult to add cross-cutting concerns (logging, metrics)
- Service provider changes require updates in multiple places

### Alternative 2: Microservices Architecture

**Approach**: Extract AI services to separate microservices with gRPC/REST APIs.

**Rejected because**:
- Overkill for current scale (single developer project)
- Adds deployment complexity
- Network latency between services
- Database access would require API duplication or shared database

### Alternative 3: GraphQL Federation

**Approach**: Use GraphQL federation to combine multiple AI services.

**Rejected because**:
- Frontend doesn't need GraphQL (already using REST)
- Adds significant complexity to backend
- Over-engineering for current requirements
- Team has no GraphQL expertise

## Performance Considerations

### Connection Pooling

- Max 100 concurrent connections per service client
- Prevents resource exhaustion under load
- Configurable via settings

### Timeout Strategy

- Default 30-second timeout for most operations
- Adjustable per-service (e.g., longer for LLM generation)
- Prevents hanging requests

### Caching Opportunities

- Search results could be cached for 1 hour
- Mindmap generation results cached per paper
- Reduces external API costs and latency
- Future enhancement (not in initial implementation)

### Retry Logic

- Exponential backoff: 1s, 2s, 4s delays
- Idempotent operations safe to retry (GET, PUT)
- Non-idempotent operations (POST) retry with caution
- Circuit breaker pattern for repeated failures

## Testing Strategy

### Unit Tests

- Mock `AIServiceClient` for adapter tests
- Test error handling scenarios
- Verify retry logic
- Test timeout behavior

### Integration Tests

- Test with real (or stub) external services
- Verify end-to-end flow for each feature
- Performance benchmarking
- Concurrent request handling

### Load Testing

- Simulate 100+ concurrent users
- Measure response times vs current implementation
- Identify bottlenecks
- Verify connection pooling effectiveness

## Future Extensions

This design enables several future enhancements:

1. **Real LLM Integration**: Simply swap mock implementation in `LLMService.generate_research_ideas()` with real API call
2. **Service Mesh Integration**: Easy to add Istio/Linkerd for advanced traffic management
3. **Caching Layer**: Add Redis cache for search results and generated content
4. **Multiple LLM Providers**: Switch between OpenAI, Anthropic, Qwen based on cost/quality
5. **Request Queuing**: Add Celery/RabbitMQ for async generation tasks
6. **Advanced Monitoring**: Integrate Prometheus/Datadog for service metrics
7. **API Versioning**: Support multiple API versions for smooth migrations

## Current vs Future State

**Current State (Mock Implementation)**:
```
Search:         Real API → SearchService → AIServiceClient
Mindmap:        Mock/Real → LLMService → AIServiceClient (conditional)
Idea Gen:       Mock data → LLMService (no API call)
```

**Future State (Real API Integration)**:
```
Search:         Real API → SearchService → AIServiceClient
Mindmap:        Real API → LLMService → AIServiceClient
Idea Gen:       Real API → LLMService → AIServiceClient
```

**Migration Path**:
1. Implement unified service layer with mock data ✅
2. Validate interface design and error handling ✅
3. Add `USE_REAL_LLM_API` configuration flag
4. Implement real API call path behind flag
5. Test with real API in development/staging
6. Gradually enable for production users
