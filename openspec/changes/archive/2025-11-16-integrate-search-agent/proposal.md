# Integrate Search Agent Service

## Summary
Replace the current Semantic Scholar-based search functionality with a more powerful external search agent service that provides multi-source academic paper search with LLM-powered query parsing, progress tracking, and better result ranking.

## Motivation
The existing search implementation has several limitations:
- **Single source dependency**: Only uses Semantic Scholar API
- **No query intelligence**: Direct string matching without understanding user intent
- **Limited metadata**: Missing important fields like PDF URLs, author H-index
- **No progress feedback**: Users can't see search progress for long-running queries
- **Basic ranking**: Simple citation-count based sorting without relevance scoring

The new search agent service addresses these issues by:
- Aggregating from multiple sources (Semantic Scholar, OpenAlex, arXiv, PubMed, etc.)
- Using LLM to parse and understand natural language queries
- Providing real-time progress tracking with detailed status updates
- Offering intelligent ranking based on relevance, citations, and author authority
- Supporting async operations for complex queries without timeouts

## Goals
1. **Integrate search agent client**: Add HTTP client for the external search service with configurable host/port
2. **Configuration management**: Add SEARCH_API_HOST, SEARCH_API_PORT, and DEFAULT_PAPER_COUNT to .env
3. **Progress tracking**: Implement async task-based search with real-time progress updates
4. **Enhanced results**: Support richer paper metadata (pdf_url, first_author_hindex, influential_citations)
5. **Backward compatibility**: Maintain existing search API contract while enhancing capabilities

## Non-Goals
- Migrating existing papers or search history (new system starts fresh)
- Implementing synchronous search endpoint (use async only as verified)
- Building custom LLM query parser (use the service's built-in parser)
- Implementing search result caching (defer to future optimization)

## Success Criteria
- Users can search papers using natural language queries with LLM parsing
- Search progress is visible in real-time during long-running queries
- Results include PDF URLs and enriched metadata from multiple sources
- Configuration is externalized to .env for easy deployment
- Search remains functional with graceful degradation if service unavailable

## Dependencies
- External search agent service must be running and accessible
- Service must support the async task API as documented in search_api.md
- Backend must have httpx library for async HTTP requests

## Risks
- **Service availability**: External dependency could become unavailable
  - Mitigation: Add health check endpoint, fallback error messaging
- **API changes**: Search service API could change breaking integration
  - Mitigation: Version pinning in documentation, change detection tests
- **Performance**: Network latency to external service
  - Mitigation: Configure reasonable timeouts, async non-blocking design
