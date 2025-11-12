# Proposal: Unify AI Service Layer with FastAPI

**Change ID**: `unify-ai-service-layer`

## Summary

Refactor the search, mindmap generation, and brainstorming features to use a unified FastAPI service layer, eliminating code duplication and creating a consistent calling pattern across all external AI services.

## Motivation

### Current State

The current implementation has several issues:

1. **Inconsistent service integration patterns**:
   - Search: Direct Semantic Scholar API calls in `papers_router.py` (lines 57-118)
   - Mindmap: External FastAPI service calls in `mindmap_router.py` with custom timeout and error handling (lines 29-47)
   - Brainstorming: Mock implementation in `idea_router.py` (lines 29-52) with no actual LLM integration

2. **Code duplication**:
   - Each router implements its own HTTP client logic with httpx
   - Repeated error handling patterns (timeout, 500 errors, API key management)
   - Inconsistent response parsing and error messages

3. **Maintenance burden**:
   - API endpoint changes require updates in multiple locations
   - No centralized configuration for service endpoints and authentication
   - Difficult to add monitoring, logging, or circuit breakers

4. **Technical debt**:
   - Brainstorming feature has no real implementation (returns static mock data)
   - No unified approach to LLM integration across features
   - Inconsistent timeout and retry strategies

### Desired State

A unified AI service layer that:

- Provides a single, consistent interface for all external AI/ML services
- Centralizes configuration, authentication, and error handling
- **Uses mock/simulated data for all three features** (search, mindmap, brainstorming)
- Standardizes the calling pattern and response format across features
- Enables proper monitoring, logging, and retry logic (with framework in place)
- Makes it easy to swap service providers or add new AI features in the future
- **Simplifies future real FastAPI integration** by providing clean abstraction
- Reduces code duplication and improves maintainability
- Maintains 100% backward compatibility with current mock data behavior

## Scope

This proposal covers:

- Creating a centralized `AIServiceClient` class for external service communication
- Refactoring search to use the unified service layer (with mock data simulation)
- Refactoring mindmap generation to use the unified service layer
- Standardizing brainstorming/idea generation to use the unified service layer
- Standardizing error handling, timeouts, and retry logic
- **Important**: All three features maintain current behavior using mock/simulated data
- Laying groundwork for future real FastAPI integration without breaking changes
- Maintaining backward compatibility with existing API contracts

## Out of Scope

- Changes to database schemas or models
- Frontend refactoring (API contracts remain the same)
- New AI features beyond the three mentioned
- Infrastructure changes (load balancing, service mesh)

## Success Criteria

1. All three features (search, mindmap, brainstorming) use the unified service layer
2. Code duplication reduced by at least 60% (measured by lines of duplicated HTTP client code)
3. Response times remain within 10% of current implementation
4. Zero breaking changes to existing API contracts
5. **All existing functionality preserved with current mock/simulated data behavior**
6. **Clean abstraction layer ready for future real FastAPI integration** (just swap mock implementation for real API calls)
7. Clear documentation on how to enable real API integration in the future

## Related Work

- Previous migration from Supabase to FastAPI backend (commit: cb226c7)
- Recent paper upload feature addition with file handling improvements

## Risks and Mitigation

| Risk | Impact | Probability | Mitigation |
|------|--------|-------------|------------|
| Breaking existing API contracts | High | Low | Extensive testing with frontend, maintain identical response formats |
| Performance degradation | Medium | Medium | Implement connection pooling, optimized timeouts, load testing |
| External service rate limits | Medium | High | Implement request queuing, caching, exponential backoff |
| **Misunderstanding: implementing real LLM vs mock** | **High** | **Medium** | **Clear documentation: this proposal uses mock data only, designs interface for future real integration** |

## Implementation Approach

Phase 1: Create unified service layer (3-4 days)
- Design `AIServiceClient` interface
- Implement base client with error handling, retries, monitoring
- Create service-specific adapters for Semantic Scholar, LLM services

Phase 2: Refactor existing features (3-4 days)
- Migrate search functionality to use mock service layer
- Migrate mindmap generation to use unified service layer
- Migrate brainstorming to use mock service layer
- Ensure all features maintain current mock data behavior

Phase 3: Testing and validation (2-3 days)
- Unit tests for service layer
- Integration tests for all three features
- Performance benchmarking

Total estimated time: 9-12 days
