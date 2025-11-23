# Tasks: agent-pipeline-integration

## Overview
Implementation tasks for Phase 3: Agent Pipeline Integration.
Connects Phase 1 (MinerU) and Phase 2 (parsers) into unified LangGraph workflow.

## Task List

### Phase 1: State Definition

- [ ] **Task 1.1**: Create `agents/state.py` module
  - **Description**: Create module with imports and module docstring
  - **Dependencies**: None
  - **Acceptance**: Module exists with proper structure
  - **Estimated Time**: 5 minutes

- [ ] **Task 1.2**: Define MindmapState Pydantic model
  - **Description**: Define `MindmapState(BaseModel)` with all required fields
  - **Fields**: `pdf_source`, `task_id`, `batch_id`, `root_raw`, `root`, `sttf_full_text`, `source_map`, `mindmap_mermaid_raw`, `mindmap_mermaid_valid`, `mindmap_json`, `validation_report`, `retries`
  - **Dependencies**: Task 1.1
  - **Acceptance**: All fields have correct types and defaults
  - **Estimated Time**: 15 minutes

- [ ] **Task 1.3**: Add state field docstrings
  - **Description**: Document each field with purpose and phase usage
  - **Dependencies**: Task 1.2
  - **Acceptance**: All fields have clear docstrings
  - **Estimated Time**: 10 minutes

- [ ] **Task 1.4**: Add state serialization support
  - **Description**: Verify Pydantic `.dict()` and `.model_dump()` work correctly
  - **Dependencies**: Task 1.2
  - **Acceptance**: State can serialize/deserialize to JSON
  - **Estimated Time**: 5 minutes

### Phase 2: Agent Implementation

- [ ] **Task 2.1**: Create `agents/mindmap_agent.py` module
  - **Description**: Create module with imports and class skeleton
  - **Dependencies**: Task 1.2
  - **Acceptance**: Module exists with MindmapAgent class defined
  - **Estimated Time**: 5 minutes

- [ ] **Task 2.2**: Implement MindmapAgent constructor
  - **Description**: Add `__init__` with dependency injection for MinerUClient and Phase 2 functions
  - **Dependencies**: Task 2.1
  - **Acceptance**: Constructor accepts and stores dependencies
  - **Estimated Time**: 10 minutes

- [ ] **Task 2.3**: Implement Step 1 - PDF submission logic
  - **Description**: Add URL vs file detection and appropriate submission call
  - **Logic**: Check `pdf_source.startswith("http")` to route to `submit_pdf_url` vs `upload_and_submit_pdf`
  - **Dependencies**: Task 2.2
  - **Acceptance**: Both URL and file workflows submit correctly
  - **Estimated Time**: 15 minutes

- [ ] **Task 2.4**: Implement Step 2 - MinerU polling logic
  - **Description**: Add polling loop with exponential backoff (5s → 30s max, 5min total)
  - **Dependencies**: Task 2.3
  - **Acceptance**: Polling waits correctly and retrieves root_raw on success
  - **Estimated Time**: 20 minutes

- [ ] **Task 2.5**: Implement Step 3 - JSON parsing logic
  - **Description**: Call `parse_pdf_to_dataclass(root_raw)` and `fix_block_indexes(root)`
  - **Dependencies**: Task 2.4
  - **Acceptance**: Parsed Root dataclass stored in state
  - **Estimated Time**: 10 minutes

- [ ] **Task 2.6**: Implement Step 4 - STTF generation logic
  - **Description**: Call `build_sttf_full_text(root)` and `build_source_map(root)`
  - **Dependencies**: Task 2.5
  - **Acceptance**: STTF string and source_map stored in state
  - **Estimated Time**: 10 minutes

- [ ] **Task 2.7**: Implement Step 5 - LLM placeholder logic
  - **Description**: Add fixed Mermaid stub with SourceID markers
  - **Stub Content**:
```
mindmap
  root((Paper Title))
    Introduction [P1.B1]
      Background [P1.B2]
    Methods [P2.B1]
```
  - **Dependencies**: Task 2.6
  - **Acceptance**: mindmap_mermaid_raw populated with stub
  - **Estimated Time**: 5 minutes

- [ ] **Task 2.8**: Add error handling - retryable errors
  - **Description**: Catch MinerUServiceError, increment retries, retry if < 3
  - **Dependencies**: Task 2.4
  - **Acceptance**: Retryable errors trigger retry logic
  - **Estimated Time**: 15 minutes

- [ ] **Task 2.9**: Add error handling - non-retryable errors
  - **Description**: Catch MinerUAuthError/QuotaError/ParsingError, set validation_report, return state
  - **Dependencies**: Task 2.8
  - **Acceptance**: Non-retryable errors set validation_report and exit
  - **Estimated Time**: 10 minutes

- [ ] **Task 2.10**: Add comprehensive logging
  - **Description**: Add INFO logs for step start/completion, DEBUG logs for state, ERROR logs for exceptions
  - **Dependencies**: Task 2.9
  - **Acceptance**: All steps have appropriate logging
  - **Estimated Time**: 15 minutes

### Phase 3: Pipeline Integration

- [ ] **Task 3.1**: Create `pipelines/pdf_to_mindmap.py` module
  - **Description**: Create module with imports and module docstring
  - **Dependencies**: Task 2.10
  - **Acceptance**: Module exists with proper structure
  - **Estimated Time**: 5 minutes

- [ ] **Task 3.2**: Define StateGraph workflow
  - **Description**: Create `StateGraph(MindmapState)` and configure single node
  - **Code**: `workflow.add_node("mindmap", MindmapAgent.run)`
  - **Dependencies**: Task 3.1
  - **Acceptance**: Graph has one node registered
  - **Estimated Time**: 10 minutes

- [ ] **Task 3.3**: Set entry and exit points
  - **Description**: Call `set_entry_point("mindmap")` and `set_finish_point("mindmap")`
  - **Dependencies**: Task 3.2
  - **Acceptance**: Graph has defined entry/exit
  - **Estimated Time**: 5 minutes

- [ ] **Task 3.4**: Compile graph
  - **Description**: Call `workflow.compile()` and store result
  - **Dependencies**: Task 3.3
  - **Acceptance**: Compiled graph is executable
  - **Estimated Time**: 5 minutes

- [ ] **Task 3.5**: Implement run_pipeline wrapper function
  - **Description**: Create `run_pipeline(pdf_source: str)` that initializes state and invokes graph
  - **Dependencies**: Task 3.4
  - **Acceptance**: Function creates initial state, invokes graph, returns final state
  - **Estimated Time**: 10 minutes

### Phase 4: Testing

- [ ] **Task 4.1**: Create `tests/test_state.py` module
  - **Description**: Add unit tests for MindmapState validation and serialization
  - **Tests**: Field validation, optional handling, dict serialization/deserialization
  - **Dependencies**: Task 1.4
  - **Acceptance**: All state tests pass
  - **Estimated Time**: 20 minutes

- [ ] **Task 4.2**: Create `tests/test_mindmap_agent.py` module
  - **Description**: Add unit tests for MindmapAgent with mocked dependencies
  - **Tests**: Each workflow step, error handling, retry logic
  - **Dependencies**: Task 2.10
  - **Acceptance**: All agent tests pass with mocks
  - **Estimated Time**: 30 minutes

- [ ] **Task 4.3**: Create `tests/test_pipeline.py` module
  - **Description**: Add integration tests for full pipeline with mocked MinerU
  - **Tests**: URL workflow, file workflow, error scenarios
  - **Dependencies**: Task 3.5
  - **Acceptance**: End-to-end pipeline tests pass
  - **Estimated Time**: 30 minutes

- [ ] **Task 4.4**: Add mock fixtures for Phase 3
  - **Description**: Create mock MinerU responses and Phase 2 outputs in tests/fixtures/
  - **Dependencies**: Task 4.1
  - **Acceptance**: Fixtures support all test scenarios
  - **Estimated Time**: 15 minutes

- [ ] **Task 4.5**: Verify all tests pass
  - **Description**: Run full test suite and ensure 100% pass rate
  - **Command**: `pytest tests/`
  - **Dependencies**: Task 4.3, Task 4.4
  - **Acceptance**: All Phase 0-3 tests pass (expected: 70 + ~15 new = 85 tests)
  - **Estimated Time**: 10 minutes

### Phase 5: Documentation

- [ ] **Task 5.1**: Update README.md with Phase 3 status
  - **Description**: Mark Phase 3 as complete, update project structure
  - **Dependencies**: Task 4.5
  - **Acceptance**: README reflects Phase 3 completion
  - **Estimated Time**: 10 minutes

- [ ] **Task 5.2**: Update CLAUDE.md with Phase 3 components
  - **Description**: Add agents/state.py, agents/mindmap_agent.py, pipelines/pdf_to_mindmap.py descriptions
  - **Dependencies**: Task 4.5
  - **Acceptance**: CLAUDE.md documents new components
  - **Estimated Time**: 10 minutes

- [ ] **Task 5.3**: Update doc/phases/phase3_agent_pipeline.md
  - **Description**: Add implementation notes and lessons learned
  - **Dependencies**: Task 4.5
  - **Acceptance**: Phase 3 doc updated with completion details
  - **Estimated Time**: 10 minutes

- [ ] **Task 5.4**: Add usage examples to README
  - **Description**: Show how to invoke pipeline from code
  - **Example**:
```python
from paperreader.pipelines.pdf_to_mindmap import run_pipeline

state = run_pipeline("https://example.com/paper.pdf")
if state.validation_report:
    print(f"Error: {state.validation_report}")
else:
    print(f"Mindmap: {state.mindmap_mermaid_raw}")
```
  - **Dependencies**: Task 5.1
  - **Acceptance**: README has working code example
  - **Estimated Time**: 5 minutes

## Summary

**Total Tasks**: 30 tasks across 5 phases
**Estimated Total Time**: 3-4 hours
**Critical Path**: State → Agent → Pipeline → Tests → Docs

**Completion Criteria**:
- All 30 tasks checked off
- All tests passing (expected: ~85 tests)
- Documentation updated
- Phase 3 ready for archiving
- Phase 4 (LLM integration) ready to begin
