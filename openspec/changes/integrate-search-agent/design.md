# Design: Search Agent Integration

## Architecture Overview

### Current State
```
Frontend → Backend API → SearchService → AIServiceClient → Semantic Scholar API
```

### Proposed State (Following Summary Router Pattern)
```
Frontend → search_router.py (FastAPI) → SearchAgentService → httpx AsyncClient → Search Agent Service
             ↓                             (HTTP Client)                            ├─ Semantic Scholar
          Validation                                                                ├─ OpenAlex
          Pre-processing                                                            ├─ arXiv
          History Logging                                                           ├─ PubMed
                                                                                    └─ ...
```

**Architecture Pattern**: Similar to `summary_router.py`
- **Router Layer**: New `backend/routers/search_router.py` (instead of modifying `papers_router.py`)
- **Service Layer**: `SearchAgentService` wraps HTTP calls to external search service
- **Benefits**:
  - Pre-request validation (query format, user permissions, rate limiting)
  - Search history logging for analytics
  - Post-processing (filtering, additional ranking)
  - Consistent with existing summary API pattern

## Key Design Decisions

### 1. Replace vs. Extend SearchService
**Decision**: Replace the existing SearchService with SearchAgentService

**Rationale**:
- The search agent provides a superset of functionality (includes S2)
- Maintaining two services adds complexity without clear benefit
- The new service's async-only interface is incompatible with the old sync pattern
- Clean replacement simplifies codebase and reduces maintenance burden

**Trade-offs**:
- ✅ Simpler codebase, single search implementation
- ✅ Better user experience with multi-source results
- ❌ Loss of direct Semantic Scholar fallback (acceptable given service includes S2)
- ❌ Migration effort to replace existing integration points

### 2. Async-Only API
**Decision**: Use only the async task-based API (`POST /tasks/search` + `GET /tasks/{id}`)

**Rationale**:
- User has verified this approach works
- Synchronous API not tested and may have timeout issues
- Progress tracking requires async pattern anyway
- Aligns with modern async/await backend architecture

**Implementation**:
```python
# Create task
response = await client.post("/tasks/search", json={"user_query": query})
task_id = response.json()["task_id"]

# Poll for results
while True:
    status = await client.get(f"/tasks/{task_id}")
    if status["status"] in ["completed", "failed"]:
        break
    await asyncio.sleep(poll_interval)

return status["results"]
```

### 3. Configuration Strategy
**Decision**: Add three new environment variables

```bash
# Search Agent Service Configuration
SEARCH_API_HOST=localhost
SEARCH_API_PORT=8066
DEFAULT_PAPER_COUNT=10
```

**Rationale**:
- Follows existing pattern (see MIND_API_HOST, MIND_API_PORT)
- Allows easy deployment configuration without code changes
- Default values sensible for development
- Separate paper count for flexibility (can be overridden per request)

### 4. Progress Tracking Model
**Decision**: Expose task status with progress information

**Backend Response Schema**:
```json
{
  "task_id": "uuid",
  "status": "searching|completed|failed",
  "progress": {
    "stage": "searching",
    "stage_description": "正在搜索 OpenAlex",
    "overall_percent": 58,
    "sources": {
      "s2": {"status": "completed", "fetched": 120},
      "openalex": {"status": "in_progress", "fetched": 45}
    }
  },
  "results": [...] // Only present when completed
}
```

**Frontend Polling Pattern**:
```typescript
// Adaptive polling: start at 1s, increase to 3s if no progress
const pollTaskStatus = async (taskId: string) => {
  let interval = 1000;
  while (true) {
    const status = await api.get(`/search/tasks/${taskId}`);
    if (status.status === 'completed') return status.results;
    if (status.status === 'failed') throw new Error(status.error);

    // Update UI with progress
    updateProgressUI(status.progress);

    // Adaptive interval
    interval = Math.min(interval * 1.2, 3000);
    await sleep(interval);
  }
};
```

**Rationale**:
- Provides real-time feedback for long searches
- Allows UI to show which sources are being queried
- Adaptive polling reduces server load while maintaining responsiveness
- Task ID enables resumable operations (future enhancement)

### 5. Error Handling Strategy
**Decision**: Multi-level fallback with user-facing error messages

**Levels**:
1. **Service Unavailable**: Network errors, service down
   - Return 503 with message "Search service temporarily unavailable"
   - Log error for monitoring
   - Suggest retry after delay

2. **Task Failed**: Service returned error (LLM parsing failed, no results)
   - Return 400/500 based on error type
   - Forward service error message to user
   - Include retry suggestion if transient

3. **Timeout**: Task takes too long (>120s)
   - Return 408 Request Timeout
   - Suggest simplifying query or trying again
   - Log for performance monitoring

**Implementation**:
```python
try:
    result = await search_agent.search_papers(query)
except httpx.ConnectError:
    raise HTTPException(503, "Search service unavailable")
except TaskFailedError as e:
    raise HTTPException(400, f"Search failed: {e.message}")
except asyncio.TimeoutError:
    raise HTTPException(408, "Search timed out, try simplifying query")
```

### 6. Data Model Mapping
**Decision**: Map search agent results to existing PaperSearchResult schema with extensions

**Mapping**:
| Search Agent Field | PaperSearchResult Field | Notes |
|-------------------|------------------------|-------|
| `title` | `title` | Direct mapping |
| `authors` (list) | `authors` | Direct mapping |
| `abstract` | `abstract` | Direct mapping |
| `year` | `publication_year` | Direct mapping |
| `journal` | `venue` | Direct mapping |
| `citations` | `citation_count` | Direct mapping |
| `pdf_url` | `pdf_url` | **NEW** - Direct PDF link |
| `first_author_hindex` | `first_author_hindex` | **NEW** - Author authority |
| `influential_citations` | `influential_citations` | **NEW** - Quality metric |
| `paperId` (S2) OR `doi` | `semantic_scholar_id` | Use S2 ID if available, else DOI |

**New Fields**:
- `pdf_url`: Enables direct PDF download without navigation
- `first_author_hindex`: Helps assess author authority
- `influential_citations`: Better quality signal than raw citation count

**Schema Extension**:
```python
class PaperSearchResult:
    # Existing fields
    semantic_scholar_id: str
    title: str
    authors: List[Dict[str, Any]]
    abstract: str
    publication_year: Optional[int]
    venue: Optional[str]
    citation_count: int

    # New fields
    pdf_url: Optional[str]  # Direct PDF download link
    first_author_hindex: Optional[int]  # Author authority metric
    influential_citations: Optional[int]  # Quality over quantity
```

### 7. Client Lifecycle Management
**Decision**: Create client instance per request (no connection pooling initially)

**Rationale**:
- Simpler implementation for initial integration
- Search requests are infrequent (not high-throughput)
- Connection pooling can be added later if performance analysis warrants it
- Follows pattern of existing AIServiceClient

**Future Optimization**:
```python
# If performance becomes an issue, add connection pooling:
# - Use httpx.AsyncClient() singleton with connection limits
# - Implement proper cleanup in FastAPI lifespan events
```

## Integration Points

### Backend Changes
1. **New file**: `backend/routers/search_router.py` - New FastAPI router following summary_router.py pattern
2. **New file**: `backend/services/search_agent_service.py` - HTTP client and service logic
3. **Modify**: `backend/config.py` - Add SEARCH_API_* environment variables
4. **Modify**: `backend/main.py` - Register search_router
5. **Add**: `backend/schemas.py` - SearchRequest, TaskStatus, ProgressInfo schemas
6. **Optional**: Add search history model if logging is needed

### Configuration Changes
1. **Modify**: `backend/.env.example` - Document new variables
2. **Update**: README or docs - Add search service setup instructions

### Frontend Changes
1. **Modify**: `src/lib/api.ts` - Add `/search/tasks/{id}` endpoint
2. **Modify**: Search UI components - Add progress tracking display
3. **New**: Progress indicator component (optional, can use existing UI elements)

## Router Layer Design (Following summary_router.py Pattern)

### Endpoint Structure
```python
# backend/routers/search_router.py
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
import httpx

router = APIRouter(prefix="/api/v1", tags=["Search"])

class SearchRequest(BaseModel):
    query: str
    limit: Optional[int] = None  # Uses DEFAULT_PAPER_COUNT if not specified
    workspace_id: Optional[str] = None  # For search history logging

@router.post("/search")
async def search_papers(
    request: SearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Search papers via external search agent service with validation"""
    # 1. Pre-request validation
    if len(request.query.strip()) < 3:
        raise HTTPException(400, "Query too short")

    # 2. Determine result limit
    limit = request.limit or settings.DEFAULT_PAPER_COUNT

    # 3. Optional: Log search history
    if request.workspace_id:
        log_search_history(current_user.user_id, request.workspace_id, request.query)

    # 4. Call search agent service
    results = await search_agent_service.search_papers(request.query, limit)

    # 5. Optional: Post-process results
    # (e.g., filter by user preferences, add custom ranking)

    return {"results": results}

@router.get("/search/tasks/{task_id}")
async def get_task_status(
    task_id: str,
    current_user: User = Depends(get_current_user)
):
    """Get progress of async search task"""
    status = await search_agent_service.get_task_status(task_id)
    return status
```

### Validation Capabilities
The router layer enables:
1. **Query validation**: Min length, max length, prohibited patterns
2. **Rate limiting**: Per-user search limits (future)
3. **Permission checks**: Access control for advanced features
4. **Search history**: Log queries for analytics
5. **Result filtering**: User-specific filtering (language, date range)
6. **A/B testing**: Route to different backends for experiments

## Open Questions

### Q1: Should we log search history?
**Proposed Answer**: Yes, add optional logging to workspace for analytics. Create simple `SearchHistory` model with fields: user_id, workspace_id, query, timestamp, result_count.

### Q2: Should we preserve search history with the old service?
**Proposed Answer**: No. Search is a transient operation, results are not persisted currently. Clean break is acceptable.

### Q2: What should poll interval be?
**Proposed Answer**: Start at 1 second, increase to 3 seconds using exponential backoff (as shown in design.md polling pattern). Balances responsiveness vs. server load.

### Q3: Should we add caching for repeated queries?
**Proposed Answer**: Defer to future optimization. The search service likely has its own caching, and academic data changes slowly so cache invalidation is non-trivial.

### Q4: How to handle partial source failures?
**Proposed Answer**: Let the search service handle it. The service design shows individual sources can fail without failing the whole task. Frontend displays whatever results are available.

## Migration Path

### Phase 1: Backend Integration (This Change)
- Add search agent client and service
- Update configuration
- Replace existing search integration
- Add progress tracking endpoints

### Phase 2: Frontend Enhancement (Future)
- Add progress UI components
- Implement adaptive polling
- Display enriched metadata (PDF links, H-index)

### Phase 3: Optimization (Future)
- Add result caching if needed
- Implement connection pooling if performance warrants
- Add search analytics/monitoring
