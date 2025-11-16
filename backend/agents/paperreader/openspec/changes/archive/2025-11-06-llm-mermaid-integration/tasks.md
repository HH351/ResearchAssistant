# Tasks: LLM & Mermaid Integration (Phase 4)

## Overview
Ordered implementation tasks for replacing the LLM placeholder with real mindmap generation, Mermaid validation, and SourceID verification.

## Task List

### 1. Implement LLMService Core
**File**: `paperreader/services/llm.py`
**Estimate**: 60 minutes
**Dependencies**: None
**Parallelizable**: Yes (with task 3)

- [ ] Create `LLMService` class with constructor accepting base_url, api_key, model
- [ ] Implement `generate_mindmap(sttf_text: str) -> str` method
- [ ] Define `MINDMAP_PROMPT_TEMPLATE` constant with STTF injection point
- [ ] Configure httpx client with timeouts from Settings
- [ ] Parse OpenAI-compatible response to extract Mermaid text
- [ ] Define custom exception: `LLMServiceError(message, status_code, response_body)`

**Validation**: Unit test with mocked HTTP responses

---

### 2. Add LLM Retry Logic
**File**: `paperreader/services/llm.py`
**Estimate**: 30 minutes
**Dependencies**: Task 1
**Parallelizable**: No (extends task 1)

- [ ] Implement exponential backoff decorator for network failures (max 3 retries)
- [ ] Handle rate limiting (429) with retry-after header
- [ ] Handle token limit exceeded (400) without retry
- [ ] Handle authentication errors (401) without retry
- [ ] Log retry attempts with context

**Validation**: Unit test with retryable/non-retryable error scenarios

---

### 3. Implement MermaidValidator
**File**: `paperreader/services/mermaid.py`
**Estimate**: 45 minutes
**Dependencies**: None
**Parallelizable**: Yes (with task 1, 4)

- [ ] Create `MermaidValidator` class
- [ ] Implement `validate_syntax(mermaid_text: str) -> bool` method
- [ ] Check for `mindmap` keyword at start
- [ ] Validate indentation structure (2-space increments)
- [ ] Validate SourceID markers format `[Px.By]` using regex
- [ ] Define custom exception: `MermaidValidationError(message, line_number, invalid_text)`
- [ ] Add optional `mmdc` CLI integration for strict validation (if available)

**Validation**: Unit test with valid/invalid Mermaid samples

---

### 4. Implement Mindmap Parser Core
**File**: `paperreader/parsers/mindmap_parser.py`
**Estimate**: 60 minutes
**Dependencies**: None
**Parallelizable**: Yes (with task 1, 3)

- [ ] Define `MindmapNode` dataclass with fields: label, sourceId, children, depth
- [ ] Implement `parse_mermaid_to_tree(mermaid_text: str) -> MindmapNode` function
- [ ] Parse indentation levels to determine hierarchy
- [ ] Extract labels and SourceID lists using regex `\[(P\d+\.B\d+(?:,\s*P\d+\.B\d+)*)\]`
- [ ] Build recursive tree structure from flat lines
- [ ] Define custom exception: `MermaidParsingError(message, line_number)`

**Validation**: Unit test with sample Mermaid → JSON tree conversion

---

### 5. Add SourceID Validation Logic
**File**: `paperreader/parsers/mindmap_parser.py`
**Estimate**: 30 minutes
**Dependencies**: Task 4
**Parallelizable**: No (extends task 4)

- [ ] Implement `validate_source_ids(tree: MindmapNode, source_map: Dict) -> List[str]` function
- [ ] Recursively check all nodes' sourceId lists against source_map keys
- [ ] Collect missing SourceIDs and return as error list
- [ ] Add integration with Phase 2's `attach_original_text` utility
- [ ] Handle empty sourceId lists (validation warning, not error)

**Validation**: Unit test with Phase 2 fixtures (sample_mineru.json)

---

### 6. Update MindmapAgent Step 5
**File**: `paperreader/agents/mindmap_agent.py`
**Estimate**: 45 minutes
**Dependencies**: Tasks 1, 2, 3, 4, 5
**Parallelizable**: No (integration task)

- [ ] Inject `LLMService` and `MermaidValidator` via constructor
- [ ] Replace `_step5_llm_placeholder` with `_step5_generate_mindmap`
- [ ] Step 5A: Call `llm_service.generate_mindmap(state.sttf_full_text)`
- [ ] Step 5B: Call `mermaid_validator.validate_syntax(mermaid_raw)`
- [ ] Step 5C: Call `parse_mermaid_to_tree(mermaid_valid)`
- [ ] Step 5D: Call `validate_source_ids(tree, state.source_map)`
- [ ] Step 5E: Call `attach_original_text(tree, state.source_map)`
- [ ] Update state fields: `mindmap_mermaid_raw`, `mindmap_mermaid_valid`, `mindmap_json`
- [ ] Add retry logic for LLM failures (max 3 attempts with different prompts)
- [ ] Enhanced error reporting in `validation_report` with step context

**Validation**: Integration test with mocked dependencies

---

### 7. Write LLM Service Tests
**File**: `tests/test_llm_service.py`
**Estimate**: 30 minutes
**Dependencies**: Tasks 1, 2
**Parallelizable**: Yes (with tasks 8, 9)

- [ ] Test successful mindmap generation with mocked OpenAI response
- [ ] Test prompt template injection with sample STTF text
- [ ] Test retry logic with transient failures (network timeout, 500 errors)
- [ ] Test non-retryable errors (401 auth, 400 token limit)
- [ ] Test rate limiting with retry-after header
- [ ] Test malformed API responses
- [ ] Verify httpx client configuration (timeout, headers)

**Validation**: `pytest tests/test_llm_service.py -v` - all tests pass

---

### 8. Write Mermaid Validator Tests
**File**: `tests/test_mermaid_validator.py`
**Estimate**: 30 minutes
**Dependencies**: Task 3
**Parallelizable**: Yes (with tasks 7, 9)

- [ ] Test valid Mermaid mindmap syntax
- [ ] Test missing `mindmap` keyword
- [ ] Test invalid indentation (inconsistent spaces, tabs)
- [ ] Test malformed SourceID markers (missing brackets, wrong format)
- [ ] Test empty input and edge cases
- [ ] Test optional `mmdc` CLI integration (if available on system)
- [ ] Verify clear error messages with line numbers

**Validation**: `pytest tests/test_mermaid_validator.py -v` - all tests pass

---

### 9. Write Mindmap Parser Tests
**File**: `tests/test_mindmap_parser.py`
**Estimate**: 45 minutes
**Dependencies**: Tasks 4, 5
**Parallelizable**: Yes (with tasks 7, 8)

- [ ] Test Mermaid-to-JSON tree conversion with sample mindmap
- [ ] Test SourceID extraction from node labels
- [ ] Test hierarchy building from indentation
- [ ] Test SourceID validation with Phase 2 fixtures
- [ ] Test missing SourceIDs detection
- [ ] Test `attach_original_text` integration with source_map
- [ ] Test error handling for malformed Mermaid
- [ ] Verify MindmapNode dataclass structure

**Validation**: `pytest tests/test_mindmap_parser.py -v` - all tests pass

---

### 10. Integration Tests with MindmapAgent
**File**: `tests/test_llm_mermaid_integration.py`
**Estimate**: 30 minutes
**Dependencies**: Tasks 6, 7, 8, 9
**Parallelizable**: No (requires all components)

- [ ] Test complete Step 5 workflow with mocked LLM responses
- [ ] Test valid Mermaid generation → validation → parsing → enrichment
- [ ] Test LLM retry on invalid Mermaid (max 3 attempts)
- [ ] Test SourceID validation failure scenario
- [ ] Test error propagation to `validation_report`
- [ ] Test state field updates across all Step 5 substeps
- [ ] Verify integration with Phase 2 and Phase 3 components

**Validation**: `pytest tests/test_llm_mermaid_integration.py -v` - all tests pass

---

### 11. Update Pipeline Integration
**File**: `paperreader/pipelines/pdf_to_mindmap.py`
**Estimate**: 15 minutes
**Dependencies**: Task 6
**Parallelizable**: No (requires agent update)

- [ ] Update `create_workflow()` to inject LLMService and MermaidValidator
- [ ] Read LLM configuration from Settings (llm_base_url, llm_api_key, llm_model)
- [ ] Pass configured services to MindmapAgent constructor
- [ ] Update docstrings with Phase 4 completion status
- [ ] Verify `run_pipeline()` returns enriched mindmap_json

**Validation**: `pytest tests/test_pipeline.py -v` - all 9+ tests pass

---

### 12. Documentation Updates
**Files**: `README.md`, `CLAUDE.md`, `doc/phases/phase4_llm_mermaid.md`
**Estimate**: 20 minutes
**Dependencies**: Tasks 1-11
**Parallelizable**: No (final documentation task)

- [ ] Update README.md with Phase 4 completion status
- [ ] Add LLM service API usage examples
- [ ] Update CLAUDE.md with new service modules
- [ ] Mark Phase 4 as complete in `doc/phases/phase4_llm_mermaid.md`
- [ ] Document prompt template customization
- [ ] Add troubleshooting guide for common LLM errors

**Validation**: Documentation review for accuracy and completeness

---

### 13. Manual Validation with Real LLM
**Estimate**: 30 minutes
**Dependencies**: Tasks 1-12
**Parallelizable**: No (requires complete implementation)

- [ ] Configure real LLM provider (OpenRouter, OpenAI, etc.)
- [ ] Run `demo.py` with sample PDF URL
- [ ] Verify Mermaid output quality and SourceID accuracy
- [ ] Test with different paper types (long, short, math-heavy)
- [ ] Validate mindmap hierarchy matches paper structure
- [ ] Check token usage and cost per paper
- [ ] Document any prompt template adjustments needed

**Validation**: Manual review of generated mindmaps for quality and traceability

---

## Task Grouping

**Parallel Group 1** (60-75 min): Tasks 1, 3, 4
**Parallel Group 2** (30-45 min): Tasks 7, 8, 9
**Sequential Critical Path**: Task 1 → 2 → 6 → 10 → 11 → 12 → 13

**Total Estimated Time**: 5-6 hours (with parallelization)

## Success Criteria

- All unit tests pass: `pytest tests/ -v`
- Integration tests pass: `pytest tests/test_llm_mermaid_integration.py -v`
- Pipeline tests pass: `pytest tests/test_pipeline.py -v`
- Manual validation produces quality mindmaps with correct SourceID traceability
- Code coverage ≥85% for new modules (services/llm.py, services/mermaid.py, parsers/mindmap_parser.py)
