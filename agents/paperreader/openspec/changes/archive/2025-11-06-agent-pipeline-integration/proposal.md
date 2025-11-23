# Proposal: Agent Pipeline Integration (Phase 3)

## Why

Phase 1 and Phase 2 have established the foundation: MinerU API integration provides structured PDF parsing, and parsing/traceability modules enable STTF generation with source mapping. However, these components operate in isolation without orchestration.

To enable the PDF-to-Mindmap workflow, we need:

1. **Unified Orchestration**: A single agent to coordinate MinerU parsing → STTF generation → LLM interaction (Phase 4)
2. **State Management**: LangGraph-based state tracking for workflow transparency and debugging
3. **Integration Point**: Clear interface between completed phases (1-2) and future LLM/Mermaid work (Phase 4-5)

Without this integration layer, subsequent phases cannot build on the completed foundational work, and the application remains a collection of disconnected modules.

## What Changes

This change introduces LangGraph-based workflow orchestration through three core components:

### 1. State Definition (`agents/state.py`)
**NEW**: Pydantic-based state model tracking workflow progress:
- Input: `pdf_source` (URL or file path)
- MinerU tracking: `task_id`, `batch_id`, `root_raw`, `root`
- Phase 2 outputs: `sttf_full_text`, `source_map`
- Phase 4 placeholders: `mindmap_mermaid_raw`, `mindmap_mermaid_valid`, `mindmap_json`
- Error tracking: `validation_report`, `retries`

### 2. MindmapAgent (`agents/mindmap_agent.py`)
**NEW**: Orchestration agent implementing `run(state) -> state` pattern:
- Step 1: PDF submission (URL or file upload based on `pdf_source`)
- Step 2: MinerU polling with exponential backoff
- Step 3: JSON parsing and index fixing (Phase 2)
- Step 4: STTF generation and source map building (Phase 2)
- Step 5: LLM placeholder (Phase 4 integration point)
- Error handling with retry tracking and detailed reporting

### 3. LangGraph Pipeline (`pipelines/pdf_to_mindmap.py`)
**NEW**: StateGraph workflow definition:
- Single-node graph: `mindmap` node → `MindmapAgent.run`
- Entry/exit points for clean invocation
- `run_pipeline(pdf_source)` convenience wrapper

### 4. Integration Tests (`tests/test_pipeline.py`)
**NEW**: End-to-end workflow validation:
- Mock MinerU API responses
- Mock LLM (placeholder for Phase 4)
- Validate state transitions for URL and file upload workflows
- Error scenario coverage

## Goals

### Primary Goals
- Implement `MindmapState` with all workflow fields
- Create `MindmapAgent` orchestrating Phases 1-2 functionality
- Define LangGraph `StateGraph` with single-node workflow
- Validate integration with comprehensive tests

### Non-Goals
- Real LLM integration (Phase 4)
- Mermaid parsing/validation (Phase 4)
- CLI interface (Phase 5)
- Multi-agent workflows (future extensibility)

## Proposed Solution

### Architecture

```
                    ┌─────────────────────────────────────┐
                    │   pdf_to_mindmap.py (Pipeline)      │
                    │   StateGraph with single node       │
                    └──────────────┬──────────────────────┘
                                   │
                                   ▼
                    ┌─────────────────────────────────────┐
                    │   MindmapAgent.run(state)           │
                    │   Orchestrates workflow steps        │
                    └──────────────┬──────────────────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              ▼                    ▼                    ▼
    ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
    │ Phase 1:        │  │ Phase 2:        │  │ Phase 4:        │
    │ MinerU Client   │  │ STTF + Source   │  │ LLM (stub)      │
    │ (implemented)   │  │ (implemented)   │  │ (placeholder)   │
    └─────────────────┘  └─────────────────┘  └─────────────────┘
```

### Component Interactions

**1. State Flow**
```python
Initial State
    pdf_source: "https://example.com/paper.pdf"
    ↓
After MinerU Submission
    task_id: "abc123"
    ↓
After Polling Complete
    root_raw: {...}  # MinerU JSON
    root: Root(...)  # Parsed dataclass
    ↓
After STTF Generation
    sttf_full_text: "[P1.B1] Introduction..."
    source_map: {"P1.B1": {...}}
    ↓
After LLM (Phase 4 placeholder)
    mindmap_mermaid_raw: "mindmap\n  root..."  # Stub response
```

**2. Agent Responsibilities**
- Input validation (URL vs file path detection)
- Workflow step coordination
- Error handling and retry logic
- State updates at each step
- Logging for debugging

**3. Pipeline Responsibilities**
- StateGraph initialization
- Node registration
- Workflow invocation
- Final state return

### Implementation Strategy

**Step 1: State Definition**
- Use Pydantic `BaseModel` for type safety and validation
- Optional fields for progressive workflow stages
- Explicit types referencing Phase 2 dataclasses (`Root`)

**Step 2: Agent Implementation**
- Dependency injection for testability (MinerUClient, Phase 2 functions)
- Sequential step execution with clear state updates
- Comprehensive error handling with `validation_report`
- LLM stub returning fixed Mermaid for Phase 4 integration

**Step 3: Pipeline Setup**
- Minimal LangGraph configuration (single node)
- Clear entry/exit points
- Wrapper function for external invocation

**Step 4: Testing**
- Mock all external dependencies (MinerU, LLM)
- Test both URL and file upload workflows
- Error scenarios (network failures, parsing errors)
- State validation at each step

## Impact

### Benefits
- **Integration Milestone**: Connects completed phases into working pipeline
- **Testability**: Mocked dependencies enable fast, reliable tests
- **Visibility**: State tracking provides clear workflow debugging
- **Extensibility**: Single-agent design easily extends to multi-agent (future)
- **Phase 4 Readiness**: Clean interface for LLM and Mermaid integration

### Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|-----------|
| State serialization issues | Medium | Use Pydantic models with explicit `Config` |
| LangGraph version compatibility | Low | Pin `langgraph>=0.2.0` in dependencies |
| Mock complexity | Medium | Use `responses` library patterns from Phase 1 |
| State field conflicts | Low | Clear naming convention with phase prefixes |

## Dependencies

- **Requires**: Phase 1 (MinerU client) + Phase 2 (parsers, traceability)
- **Enables**: Phase 4 (LLM + Mermaid), Phase 5 (CLI)
- **External**: LangGraph 0.2.0+, Pydantic 2.0+

## Alternatives Considered

### Alternative 1: Multiple agents for each phase
- **Pros**: Clean separation of concerns, each agent single-purpose
- **Cons**: Premature complexity, harder to debug, state passing overhead
- **Decision**: Stick with single agent per Phase 3 design document

### Alternative 2: Dict-based state instead of Pydantic
- **Pros**: Simpler, no additional validation
- **Cons**: Loses type safety, harder to maintain, runtime errors
- **Decision**: Use Pydantic for type safety and IDE support

### Alternative 3: Skip LangGraph, use plain functions
- **Pros**: Simpler for single-agent case
- **Cons**: Blocks future multi-agent expansion, loses state tracking features
- **Decision**: Use LangGraph per project architecture requirements

## Success Criteria

### Functional
- `run_pipeline("https://example.com/paper.pdf")` executes without errors (mocked)
- State progresses through all expected stages
- Both URL and file upload workflows supported
- Error scenarios handled gracefully with clear reporting

### Non-Functional
- Tests execute in <5 seconds (mocked, no real API calls)
- State serialization to/from JSON successful
- Code coverage ≥90% for agent and pipeline modules
- No new external dependencies beyond existing `langgraph`

## Timeline

**Estimated**: 6-8 tasks, ~3-4 hours

1. Define `MindmapState` (30 min)
2. Implement `MindmapAgent` core logic (60 min)
3. Add error handling and retry logic (30 min)
4. Create LangGraph pipeline (30 min)
5. Write integration tests (45 min)
6. Add logging and debugging aids (15 min)
7. Documentation updates (15 min)
8. Manual validation with mocks (15 min)
