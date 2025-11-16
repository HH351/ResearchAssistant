# Design Document: Agent Pipeline Integration

## Architecture Decisions

### AD-1: Pydantic State Model vs Dict-Based State

**Decision**: Use Pydantic `BaseModel` for state definition

**Rationale**:
- Type safety with IDE autocomplete and mypy validation
- Built-in validation for field types and constraints
- Clear documentation of state schema through type annotations
- LangGraph natively supports Pydantic models
- Easier to serialize/deserialize for debugging and logging
- Matches project conventions (dataclasses used in Phase 2)

**Trade-offs**:
- Slightly more verbose than plain dict
- Additional dependency (already in project: pydantic 2.0+)

**Alternatives Considered**:
- TypedDict: Less runtime validation, no built-in serialization
- Plain dict: No type safety, harder to maintain

---

### AD-2: Single Agent Orchestration vs Multi-Agent

**Decision**: Implement single `MindmapAgent` orchestrating entire workflow

**Rationale**:
- Phases 1-2 are sequential (MinerU → parsing → STTF) with no branching
- Single agent simplifies debugging and state tracking
- Reduces LangGraph complexity for Phase 3 milestone
- Easier to test with mocked dependencies
- Follows design document guidance: "avoid premature multi-agent complexity"

**Trade-offs**:
- Agent has multiple responsibilities (orchestration + integration)
- Future multi-agent patterns require refactoring

**Alternatives Considered**:
- Multi-agent (MinerUAgent, ParsingAgent, LLMAgent): Premature complexity, harder to debug
- Sub-graph patterns: Overkill for sequential workflow

**Future Extensibility**:
- Phase 4+ can introduce specialized agents (LLMAgent, ValidationAgent)
- Current design allows extracting steps into separate agents without state changes

---

### AD-3: LangGraph Integration Pattern

**Decision**: Use `StateGraph` with single node and `run(state)` pattern

**Rationale**:
- Simplest LangGraph pattern for linear workflows
- State transitions explicit and trackable
- Easy to extend with conditional edges later (Phase 4+)
- Workflow visualization via LangGraph tooling
- Checkpoint support for debugging

**Implementation**:
```python
from langgraph.graph import StateGraph

workflow = StateGraph(MindmapState)
workflow.add_node("mindmap", MindmapAgent.run)
workflow.set_entry_point("mindmap")
workflow.set_finish_point("mindmap")
graph = workflow.compile()
```

**Trade-offs**:
- Single node feels like overkill for now
- Benefits emerge when adding Phase 4 nodes (LLM, validation)

**Alternatives Considered**:
- Plain function calls: Loses state tracking and visualization
- Multi-node graph: Unnecessary for Phase 3 scope

---

### AD-4: Mock LLM Strategy for Phase 3

**Decision**: Return fixed Mermaid stub in `MindmapAgent.run()` for Phase 3

**Rationale**:
- Phase 3 goal: Integration, not LLM functionality
- Real LLM integration deferred to Phase 4
- Fixed stub enables end-to-end testing without API costs
- Validates state transitions through complete workflow

**Mock Implementation**:
```python
# Step 5: LLM placeholder (Phase 4)
state["mindmap_mermaid_raw"] = """mindmap
  root((Paper Title))
    Introduction [P1.B1]
      Background [P1.B2]
    Methods [P2.B1]
"""
```

**Transition to Phase 4**:
- Replace stub with actual LLM client call
- Add prompt construction logic
- Add retry and error handling for LLM failures

---

### AD-5: Error Handling and Retry Strategy

**Decision**: Centralized error tracking in `validation_report` state field with retry counter

**Rationale**:
- All errors stored in single field for easy inspection
- Retry counter prevents infinite loops (max 3 retries)
- Error context preserved for debugging
- Clear distinction between retryable (service errors) and non-retryable (auth errors)

**Implementation Pattern**:
```python
try:
    # Step logic
except MinerUServiceError as e:
    state["retries"] += 1
    if state["retries"] >= 3:
        state["validation_report"] = f"Max retries exceeded: {str(e)}"
        return state
    # Retry with exponential backoff
except MinerUAuthError as e:
    state["validation_report"] = f"Authentication failed: {str(e)}"
    return state  # Non-retryable
```

**Trade-offs**:
- Simple retry logic (no per-step counters)
- Assumes all steps are idempotent

---

### AD-6: Dependency Injection for Testability

**Decision**: Pass `MinerUClient` and Phase 2 functions as agent dependencies

**Rationale**:
- Enables mocking in tests without monkey-patching
- Clear separation of orchestration logic from implementation
- Follows SOLID principles (Dependency Inversion)

**Implementation**:
```python
class MindmapAgent:
    def __init__(self, mineru_client, sttf_builder, source_mapper):
        self.mineru_client = mineru_client
        self.sttf_builder = sttf_builder
        self.source_mapper = source_mapper

    def run(self, state):
        # Use injected dependencies
        result = self.mineru_client.submit_pdf_url(state["pdf_source"])
```

**Testing Pattern**:
```python
def test_pipeline():
    mock_client = Mock(spec=MinerUClient)
    agent = MindmapAgent(mock_client, mock_sttf_builder, mock_source_mapper)
    state = agent.run(initial_state)
```

---

## Component Interactions

### State Flow Diagram

```
Initial State
    pdf_source: str
    retries: 0
    ↓
[MindmapAgent.run]
    ↓
Step 1: PDF Submission
    task_id: str (URL workflow)
    batch_id: str (file workflow)
    ↓
Step 2: MinerU Polling (with backoff)
    root_raw: dict
    ↓
Step 3: JSON Parsing
    root: Root (dataclass)
    ↓
Step 4: STTF Generation
    sttf_full_text: str
    source_map: Dict[str, Dict]
    ↓
Step 5: LLM Placeholder (Phase 3)
    mindmap_mermaid_raw: str (stub)
    ↓
Final State
    validation_report: str (if errors)
```

### Error Propagation

**Retryable Errors**:
- MinerUServiceError (network, timeout, 5xx)
- Polling timeout (max wait time exceeded)

**Non-Retryable Errors**:
- MinerUAuthError (invalid token, 401/403)
- MinerUQuotaError (rate limit, 429)
- Parsing errors (malformed JSON, missing fields)

**Error Recording**:
All errors append to `validation_report` with timestamp and context:
```python
state["validation_report"] = f"[{datetime.now()}] Step 2 failed: {error_message}"
```

---

## Testing Strategy

### Unit Tests (per component)
- `test_mindmap_state.py`: State validation, serialization
- `test_mindmap_agent.py`: Agent logic with mocked dependencies
- `test_langgraph_pipeline.py`: Graph structure and node wiring

### Integration Tests (end-to-end)
- `test_pipeline.py`: Full workflow with all mocks
- Test both URL and file upload workflows
- Test error scenarios at each step

### Mock Strategy
```python
# Mock MinerU responses
responses.add(POST, "https://api.pdf-extract.com/submit_url", json={"task_id": "test123"})
responses.add(GET, "https://api.pdf-extract.com/get_task_state", json={"state": "success"})

# Mock Phase 2 functions
mock_parse = Mock(return_value=mock_root_dataclass)
mock_sttf = Mock(return_value="[P1.B1] Test content")
mock_source_map = Mock(return_value={"P1.B1": {"text": "Test", "page": 1}})
```

---

## Performance Considerations

**Polling Optimization**:
- Initial delay: 5 seconds
- Exponential backoff: 5s → 10s → 20s → 30s (max)
- Max total wait: 5 minutes (configurable in config.py)

**State Serialization**:
- Pydantic models serialize to JSON efficiently
- LangGraph checkpoints enable workflow resumption

**Memory Management**:
- MinerU JSON stored in `root_raw` for debugging
- Large PDFs: ~1MB JSON per 50 pages (acceptable)

---

## Security Considerations

**API Token Handling**:
- MinerU token from environment variable (config.py)
- Never log token values
- Use existing error handling from Phase 1

**File Upload Security**:
- Validate file extensions (pdf only)
- Size limits enforced by config (200MB max)
- Temporary file cleanup after submission

**State Sanitization**:
- No sensitive data in state (URLs and IDs only)
- Validation reports safe to log
