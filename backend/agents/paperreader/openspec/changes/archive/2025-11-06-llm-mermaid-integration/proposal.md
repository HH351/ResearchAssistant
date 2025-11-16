# Proposal: LLM & Mermaid Integration (Phase 4)

## Why

Phase 3 established the workflow orchestration through MindmapAgent and LangGraph, successfully integrating MinerU parsing (Phase 1) with STTF generation and source mapping (Phase 2). However, the mindmap generation step currently uses a fixed stub placeholder, preventing the application from delivering its core value proposition: intelligent PDF-to-Mindmap conversion with source traceability.

To complete the PDF-to-Mindmap workflow, we need:

1. **LLM Integration**: Real mindmap generation from STTF text using prompt engineering
2. **Mermaid Validation**: Syntax checking and structural parsing to ensure renderable output
3. **SourceID Verification**: Validation that all mindmap nodes correctly reference source content
4. **Error Recovery**: Retry logic for LLM failures and invalid Mermaid syntax

Without this integration, the application remains incomplete and cannot generate actual mindmaps from academic papers.

## What Changes

This change introduces three new service modules and updates the MindmapAgent to replace the placeholder with real LLM-powered mindmap generation:

### 1. LLM Service (`services/llm.py`)
**NEW**: OpenAI-compatible LLM client for mindmap generation:
- `LLMService` class with configurable base URL, API key, model
- `generate_mindmap(sttf_text)` method with prompt template injection
- Retry logic with exponential backoff for network failures
- Token limit handling and error reporting
- Support for temperature and max_tokens configuration

### 2. Mermaid Validation Service (`services/mermaid.py`)
**NEW**: Mermaid syntax validation and error reporting:
- `MermaidValidator` class for syntax checking
- `validate_syntax(mermaid_text)` using regex-based validation
- Clear error messages for common syntax issues
- Optional integration with `mmdc` CLI for stricter validation
- `MermaidValidationError` exception for invalid syntax

### 3. Mindmap Parser (`parsers/mindmap_parser.py`)
**NEW**: Mermaid-to-JSON conversion with SourceID validation:
- `parse_mermaid_to_tree(mermaid_text)` for hierarchical parsing
- `validate_source_ids(tree, source_map)` for traceability verification
- `MindmapNode` dataclass for type-safe node representation
- `attach_original_text(tree, source_map)` integration (Phase 2 utility)
- `MermaidParsingError` exception for parsing failures

### 4. MindmapAgent Update (`agents/mindmap_agent.py`)
**MODIFIED**: Replace `_step5_llm_placeholder` with real LLM workflow:
- Inject `LLMService` and `MermaidValidator` via constructor
- Step 5A: Call LLM to generate Mermaid from STTF
- Step 5B: Validate Mermaid syntax
- Step 5C: Parse Mermaid to JSON tree
- Step 5D: Validate SourceIDs against source_map
- Step 5E: Attach original text to nodes
- Retry logic for LLM failures (max 3 attempts)
- Detailed error reporting in `validation_report`

### 5. Integration Tests (`tests/test_llm_mermaid.py`)
**NEW**: End-to-end LLM and Mermaid validation testing:
- Mock LLM responses (valid/invalid Mermaid)
- Mermaid syntax validation scenarios
- SourceID verification with Phase 2 fixtures
- Error recovery and retry testing
- Integration with MindmapAgent workflow

## Goals

### Primary Goals
- Implement `LLMService` with OpenAI-compatible API client
- Create `MermaidValidator` for syntax validation
- Build `mindmap_parser` for Mermaid-to-JSON conversion
- Update `MindmapAgent` to use real LLM instead of placeholder
- Validate SourceID consistency between mindmap and source_map
- Add comprehensive tests for LLM, Mermaid, and parsing logic

### Non-Goals
- Custom LLM model training or fine-tuning
- Advanced Mermaid rendering or visualization
- Multi-agent collaboration (future extensibility)
- CLI interface enhancements (Phase 5)
- Alternative mindmap formats (GraphML, XMind, etc.)

## Proposed Solution

### Architecture

```
                    ┌─────────────────────────────────────┐
                    │   MindmapAgent.run(state)           │
                    │   Step 5: LLM Integration           │
                    └──────────────┬──────────────────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              ▼                    ▼                    ▼
    ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
    │ LLMService      │  │ MermaidValidator│  │ MindmapParser   │
    │ (NEW)           │  │ (NEW)           │  │ (NEW)           │
    └─────────────────┘  └─────────────────┘  └─────────────────┘
              │                    │                    │
              ▼                    ▼                    ▼
    ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
    │ Prompt Template │  │ Syntax Regex    │  │ Tree Builder    │
    │ + STTF Input    │  │ + Error Msgs    │  │ + SourceID Check│
    └─────────────────┘  └─────────────────┘  └─────────────────┘
```

### Component Interactions

**1. LLM Service Flow**
```python
LLMService.generate_mindmap(sttf_text)
    ↓
Apply prompt template with STTF injection
    ↓
Call OpenAI-compatible API (POST /chat/completions)
    ↓
Extract Mermaid from response
    ↓
Return mermaid_text (or raise LLMServiceError)
```

**2. Mermaid Validation Flow**
```python
MermaidValidator.validate_syntax(mermaid_text)
    ↓
Check for "mindmap" keyword
    ↓
Validate indentation structure
    ↓
Check for SourceID markers [Px.By]
    ↓
Return valid (or raise MermaidValidationError)
```

**3. Mindmap Parsing Flow**
```python
parse_mermaid_to_tree(mermaid_text)
    ↓
Split lines and parse indentation levels
    ↓
Extract labels and SourceID lists
    ↓
Build hierarchical tree structure
    ↓
validate_source_ids(tree, source_map)
    ↓
attach_original_text(tree, source_map)
    ↓
Return enriched JSON tree
```

### Implementation Strategy

**Step 1: LLM Service**
- Use `httpx` for async-compatible HTTP client
- Implement prompt template with clear instructions
- Handle OpenAI-compatible error responses
- Add retry logic with exponential backoff
- Support configuration from `config.py` (base_url, api_key, model)

**Step 2: Mermaid Validator**
- Regex-based validation for quick syntax checking
- Clear error messages for common issues
- Optional `mmdc` CLI integration for stricter validation
- Custom exception types for different failure modes

**Step 3: Mindmap Parser**
- Parse indentation-based hierarchy
- Extract SourceID markers using regex
- Build MindmapNode dataclass tree
- Validate all SourceIDs exist in source_map
- Integrate with Phase 2's `attach_original_text`

**Step 4: MindmapAgent Integration**
- Replace `_step5_llm_placeholder` with `_step5_generate_mindmap`
- Add LLMService and MermaidValidator to constructor
- Implement retry logic for LLM failures
- Update state fields: `mindmap_mermaid_raw`, `mindmap_mermaid_valid`, `mindmap_json`
- Enhanced error reporting with step-specific context

**Step 5: Testing**
- Mock LLM API responses for unit tests
- Use Phase 2 fixtures for SourceID validation
- Test error scenarios (invalid syntax, missing SourceIDs)
- Integration tests with full workflow

### Prompt Template Design

```python
MINDMAP_PROMPT_TEMPLATE = """You are an expert at creating hierarchical mindmaps from academic papers.

Given the complete paper text below with SourceID markers [Px.By], generate a Mermaid mindmap that:

1. Uses "mindmap" syntax with proper indentation
2. Each node includes relevant SourceID markers (e.g., "Introduction [P1.B1, P1.B2]")
3. Follows paper structure: Title → Sections → Subsections → Key Points
4. Keeps node labels concise but informative
5. Ensures all content is covered by at least one node

IMPORTANT:
- Output ONLY the Mermaid code block, no explanations
- All SourceIDs must match the [Px.By] format in the input
- Use 2-space indentation for hierarchy
- Root node should be the paper title

Paper text with SourceIDs:

{sttf_full_text}

Generate the mindmap now:
"""
```

## Impact

### Benefits
- **Feature Complete**: Delivers core PDF-to-Mindmap functionality
- **Source Traceability**: Every mindmap node links back to PDF source
- **LLM Flexibility**: OpenAI-compatible API supports multiple providers
- **Validation Rigor**: Multi-stage validation ensures output quality
- **Error Recovery**: Retry logic handles transient failures
- **Testability**: Mocked dependencies enable fast, reliable tests

### Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|-----------|
| LLM hallucination of SourceIDs | High | Validate all SourceIDs against source_map, reject invalid |
| Mermaid syntax variations | Medium | Use regex validation + examples in prompt |
| LLM API costs | Medium | Add DRY_RUN mode, cache responses in tests |
| Token limit exceeded | High | Chunk STTF text or use higher-limit models |
| Indentation parsing errors | Low | Robust parser with clear error messages |

## Dependencies

- **Requires**: Phase 3 (MindmapAgent + LangGraph)
- **Enables**: Phase 5 (CLI interface & acceptance testing)
- **External**: `httpx` for HTTP client, optional `mmdc` CLI for strict validation

## Alternatives Considered

### Alternative 1: Use langchain's LLM abstraction
- **Pros**: Built-in retry logic, provider abstraction, structured output
- **Cons**: Heavy dependency, overkill for single LLM call, adds complexity
- **Decision**: Use direct HTTP client for simplicity and control

### Alternative 2: Parse Mermaid with formal grammar (ANTLR/PEG)
- **Pros**: More robust, handles edge cases better
- **Cons**: Overkill for simple indentation-based structure, adds dependencies
- **Decision**: Use regex + indentation parsing, sufficient for mindmap syntax

### Alternative 3: Skip Mermaid validation, trust LLM output
- **Pros**: Simpler implementation, faster execution
- **Cons**: No error recovery, poor user experience on failures
- **Decision**: Add validation for production-grade quality

## Success Criteria

### Functional
- `run_pipeline("https://example.com/paper.pdf")` generates valid Mermaid
- All SourceIDs in mindmap exist in source_map
- Mermaid passes `mmdc --check` validation (if installed)
- Invalid Mermaid triggers retry with clear error message
- JSON tree structure matches Mermaid hierarchy

### Non-Functional
- LLM call completes within 60 seconds (typical)
- Mermaid validation completes within 1 second
- Parsing to JSON completes within 5 seconds
- Tests execute in <10 seconds (mocked LLM)
- Code coverage ≥85% for new modules

## Timeline

**Estimated**: 10-12 tasks, ~5-6 hours

1. Implement `LLMService` with prompt template (60 min)
2. Add LLM retry logic and error handling (30 min)
3. Implement `MermaidValidator` (45 min)
4. Implement `mindmap_parser` core parsing (60 min)
5. Add SourceID validation logic (30 min)
6. Update `MindmapAgent` Step 5 (45 min)
7. Write LLM service tests (30 min)
8. Write Mermaid validator tests (30 min)
9. Write mindmap parser tests (45 min)
10. Integration tests with MindmapAgent (30 min)
11. Documentation updates (20 min)
12. Manual validation with real LLM (30 min)
