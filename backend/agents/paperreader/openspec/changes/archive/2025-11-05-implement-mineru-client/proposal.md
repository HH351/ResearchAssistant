# Proposal: Implement MinerU API Client

**Change ID**: `implement-mineru-client`
**Status**: Draft
**Created**: 2025-11-05
**Phase**: Phase 1 - MinerU API Integration

## Overview

Implement a production-ready MinerU API client to enable PDF parsing capabilities for the PaperReader application. The client will support both URL-based parsing and local file upload workflows, providing structured JSON output with page-level content extraction.

## Why

The MinerU API client is the foundational service for all PDF processing features in PaperReader. Without this integration:
- Cannot parse academic PDFs to extract structured content
- Cannot proceed with Phase 2 (STTF generation and traceability)
- Cannot enable any downstream features (mindmap generation, Q&A, summarization)

This is the critical path dependency for the entire application's core functionality.

## Scope

### In Scope

1. **URL-Based Parsing Workflow**
   - Submit PDF URL to MinerU for parsing
   - Poll task status with exponential backoff
   - Download and extract result ZIP files
   - Parse extracted JSON to Python dataclasses

2. **Local File Upload Workflow**
   - Request presigned upload URLs from MinerU
   - Upload local PDF files to presigned URLs
   - Create batch extract tasks
   - Poll batch status and retrieve results

3. **Error Handling**
   - Custom exception hierarchy (MinerUAuthError, MinerUQuotaError, MinerUServiceError)
   - Proper HTTP error code mapping
   - Retry logic with exponential backoff
   - Timeout configuration

4. **Configuration Integration**
   - Use centralized Settings from config.py
   - Configurable timeouts and retry limits
   - API token authentication

5. **Testing**
   - Unit tests with mocked HTTP responses
   - Test both success and error paths
   - Validate retry and polling logic

### Out of Scope

- STTF (Source-Tagged Text Format) generation (Phase 2)
- PDF content parsing logic (handled by MinerU service)
- Mindmap generation (Phase 3)
- CLI interface for direct API testing (Phase 5)
- Async/await implementation (use synchronous httpx for simplicity)

## Success Criteria

1. **Functional Requirements**
   - ✅ Successfully parse PDF from URL and retrieve structured JSON
   - ✅ Successfully upload local PDF and retrieve structured JSON
   - ✅ Handle all documented MinerU error responses appropriately
   - ✅ Implement polling with exponential backoff (5s → 30s max interval)
   - ✅ Download and extract ZIP results to configured directory

2. **Quality Requirements**
   - ✅ All public methods have comprehensive docstrings
   - ✅ Test coverage ≥80% for services/mineru.py
   - ✅ All tests pass with pytest
   - ✅ No hardcoded credentials or URLs (use config.py)

3. **Integration Requirements**
   - ✅ Client uses Settings from paperreader.config
   - ✅ Client uses logging from paperreader.utils.logging_config
   - ✅ Dataclasses compatible with Phase 2 parsers (future work)

## Dependencies

- **Completed**: Phase 0 (Environment Setup) - config system, logging, package structure
- **External**: MinerU API service (https://mineru.net) - requires valid API token
- **Blocks**: Phase 2 (Parsing & Traceability) - requires MinerU JSON output

## Risks and Mitigation

| Risk | Impact | Mitigation |
|------|--------|-----------|
| MinerU API rate limits | High | Implement exponential backoff, respect quota limits, fail gracefully |
| Large file upload timeouts | Medium | Use configurable timeouts, chunk uploads if needed |
| ZIP extraction failures | Low | Validate ZIP integrity before extraction, handle corrupted files |
| API schema changes | Medium | Version dataclasses, add schema validation tests |

## Timeline Estimate

- **Implementation**: 4-6 hours
- **Testing**: 2-3 hours
- **Documentation**: 1 hour
- **Total**: 7-10 hours

## Open Questions

None - requirements are well-defined in phase1_mineru_api.md.
