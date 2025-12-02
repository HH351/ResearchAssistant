# Phase 4: LLM JSON Mindmap Generation Implementation Guide

## 1. Objective

- Design and implement LLM prompts for generating JSON mindmaps directly.
- Use JSON schema validation to ensure output structure correctness.
- Auto-enrich JSON with derived fields (level, original_text) for traceability.
- Eliminate Mermaid as intermediate format to reduce error-prone conversions.

## 2. Prerequisites

- Phase 3 completed: `MindmapAgent` can output complete STTF text (`sttf_full_text`) and `source_map`.
- LLM provider configured (OpenAI, Azure, DeepSeek, etc.) with API Key and Base URL in `.env`.
- Dependencies installed: `openai>=1.0.0`, `jsonschema>=4.0.0`, `rich>=13.0.0`.

## 3. Architecture Change: From Mermaid to JSON

### 3.1 Previous Approach (Problematic)
```
STTF → LLM → Mermaid → Validation → Parsing → JSON
```
**Issues**: Mermaid syntax errors (brackets, special chars, indentation), LLM hallucination of syntax.

### 3.2 New Approach (Current)
```
STTF → LLM → Minimal JSON → Validation → Auto-Enrichment → Final JSON
```
**Benefits**:
- JSON is structured format, easier for LLM to generate correctly
- OpenAI JSON mode (`response_format={"type": "json_object"}`) ensures valid JSON
- Simpler validation using jsonschema library
- Direct use of JSON in frontend/CLI without conversion

## 4. JSON Schema Design

### 4.1 Minimal Schema (LLM Output)
LLM generates **only 3 required fields** to minimize burden and reduce errors:

```json
{
  "title": "Paper Title or Section Name",
  "source_id": "P1.B1",
  "children": [
    {
      "title": "Introduction",
      "source_id": "P1.B2",
      "children": []
    }
  ]
}
```

**Field Definitions**:
- `title` (string, 1-200 chars): Section name or topic description
- `source_id` (string, pattern `P\d+\.B\d+`): SourceID from STTF text
- `children` (array): Nested child nodes (recursive structure)

### 4.2 Enriched Schema (Final Output)
Auto-enrichment adds **2 derived fields** after LLM generation:

```json
{
  "title": "Introduction",
  "source_id": "P1.B2",
  "level": 1,
  "original_text": "This paper presents a novel approach...",
  "children": []
}
```

**Enriched Fields**:
- `level` (integer): Depth in tree (root=0, sections=1, subsections=2, etc.)
- `original_text` (string): Full text content from source_map[source_id]

## 5. LLM Prompt Design

### 5.1 Enhanced Prompt Structure (5 Sections)

**Location**: `paperreader/agents/mindmap_agent.py:_call_llm_for_json_mindmap()`

**Template Structure**:
```
=== System Prompt ===
Role definition, capabilities, goal

=== Instructions ===
Step-by-step execution instructions

=== Constraints ===
Output format rules, validation requirements

=== Example ===
Input STTF text → Expected JSON output

=== Begin ===
Actual STTF text input
```

### 5.2 Key Prompt Requirements

1. **Input**: Complete STTF text (no truncation) with [Px.By] markers
2. **Output**: Pure JSON (no markdown, no code blocks, no explanations)
3. **Structure**: Hierarchical tree (max depth 5: root → sections → subsections → details)
4. **Accuracy**: Every source_id must exist in provided STTF text
5. **Simplicity**: Only 3 fields per node (title, source_id, children)

### 5.3 LLM Configuration

**Model Settings**:
- `temperature`: 0.3 (balance between creativity and precision)
- `response_format`: `{"type": "json_object"}` (OpenAI JSON mode)
- `model`: `gpt-4o-mini` or compatible (from config)

**No Truncation Policy**: Pass complete STTF text to LLM, relying on [Px.By] markers for compression rather than content omission.

## 6. Implementation Components

### 6.1 MindmapAgent Step 5 Workflow

**File**: `paperreader/agents/mindmap_agent.py`

**Three-Step Process**:
```python
def _step5_generate_mindmap(self, state: MindmapState) -> MindmapState:
    # 5.1: LLM generates minimal JSON
    mindmap_json_minimal = self._call_llm_for_json_mindmap(state.sttf_full_text)

    # 5.2: Validate JSON schema
    self._validate_mindmap_json(mindmap_json_minimal)

    # 5.3: Auto-enrichment
    mindmap_json_enriched = self._enrich_mindmap_json(
        mindmap_json_minimal,
        state.source_map
    )

    # 5.4: Save to state
    state.mindmap_json = mindmap_json_enriched
    return state
```

### 6.2 Helper Methods

#### `_call_llm_for_json_mindmap(sttf_text: str) -> Dict`
- Builds 5-section prompt with STTF text
- Calls OpenAI API with JSON mode
- Cleans markdown artifacts (e.g., ```json blocks)
- Returns parsed JSON dict

#### `_validate_mindmap_json(mindmap_json: Dict) -> None`
- Uses jsonschema library for validation
- Checks required fields: title, source_id, children
- Validates source_id pattern: `^P\d+\.B\d+$`
- Validates title length: 1-200 chars
- Recursive validation for children array
- Raises `ValueError` on validation failure

#### `_enrich_mindmap_json(mindmap_json: Dict, source_map: Dict) -> Dict`
- Recursive depth-first traversal
- Adds `level` field based on tree depth (root=0)
- Adds `original_text` from source_map lookup
- Logs warnings for missing SourceIDs
- Returns enriched tree

### 6.3 State Management

**Updated Fields** (`paperreader/agents/state.py`):
```python
class MindmapState(BaseModel):
    # ... Phase 1-2 fields ...

    # Phase 4: LLM output (final)
    mindmap_json: Optional[dict] = Field(
        default=None,
        description="Phase 4: JSON mindmap (final output). "
                    "LLM generates minimal JSON (title, source_id, children), "
                    "then auto-enriched with level and original_text fields."
    )

    # Error tracking
    retries: int = Field(default=0, description="Retry counter (max 3)")
```

**Removed Fields**:
- `mindmap_mermaid_raw` (no longer needed)
- `mindmap_mermaid_valid` (no longer needed)
- `validation_report` (replaced with exceptions)

### 6.4 Error Handling

**Exception-Based Approach**:
- Non-retryable errors raised immediately (auth, quota, parsing)
- Retryable errors (network, rate limit) trigger retry with backoff
- All errors propagate up to pipeline level for handling
- No validation_report field - use Python exceptions

**Error Types**:
- `MinerUAuthError`, `MinerUQuotaError`: Non-retryable
- `MinerUServiceError`: Retryable (max 3 retries)
- `MinerUParsingError`: Non-retryable
- `ValueError`: JSON validation failures
- `KeyError`: Missing SourceID in source_map

## 7. CLI Output with Rich

### 7.1 Rich Tree Visualization

**File**: `demo.py`

**Tree Builder Function**:
```python
from rich.console import Console
from rich.tree import Tree

def build_rich_tree(mindmap_json: dict, parent_tree: Tree = None) -> Tree:
    """Recursively build rich Tree from JSON mindmap."""
    title = mindmap_json.get("title", "Untitled")
    source_id = mindmap_json.get("source_id", "")

    # Create label with source_id annotation
    label = f"[bold]{title}[/bold] [dim]({source_id})[/dim]"

    # Create or add to tree
    tree = Tree(label) if parent_tree is None else parent_tree.add(label)

    # Recursively add children
    for child in mindmap_json.get("children", []):
        build_rich_tree(child, tree)

    return tree
```

**Display in CLI**:
```python
console = Console()
console.print("\n📊 [bold cyan]Mindmap Structure:[/bold cyan]\n")
tree = build_rich_tree(state.mindmap_json)
console.print(tree)
```

### 7.2 Output Files

**Generated Files** (in `artifacts/<timestamp>/`):
- `mindmap.json`: Complete enriched JSON mindmap
- `source_map.json`: SourceID to original text mapping
- `metadata.json`: Execution metadata (duration, model, node count, etc.)

**Removed Files**:
- `mindmap.mmd`: No longer generated (Mermaid removed)

## 8. Implementation Steps

1. ✅ Update `agents/state.py`: Remove mermaid/validation_report fields
2. ✅ Update `agents/mindmap_agent.py`: Add llm_client parameter, implement 3 helper methods
3. ✅ Rewrite `_step5_generate_mindmap`: LLM → Validate → Enrich workflow
4. ✅ Clean validation_report references from step1-4 methods
5. ✅ Delete `attach_original_text` from `utils/traceability.py`
6. ✅ Update `pyproject.toml`: Add jsonschema and rich dependencies
7. ✅ Update `pipelines/pdf_to_mindmap.py`: Update docstrings
8. ✅ Update `demo.py`: Remove mermaid output, add rich tree visualization
9. ✅ Update Phase 4 documentation (this file)

## 9. Testing Strategy

### 9.1 Unit Tests (Recommended)

**Test Coverage Areas**:
- `_call_llm_for_json_mindmap`: Mock OpenAI responses, test JSON parsing
- `_validate_mindmap_json`: Test schema validation with valid/invalid inputs
- `_enrich_mindmap_json`: Test level calculation and text attachment
- Error handling: Test retry logic, exception propagation

**Mock LLM Responses**:
```python
@pytest.fixture
def mock_llm_client():
    mock = Mock(spec=OpenAI)
    mock.chat.completions.create.return_value = Mock(
        choices=[Mock(message=Mock(content='{"title": "Test", "source_id": "P1.B1", "children": []}'))]
    )
    return mock
```

### 9.2 Integration Tests

**Pipeline Testing**:
- Use fixture STTF text and source_map
- Mock LLM service for reproducibility
- Verify complete workflow: STTF → JSON → Enrichment
- Check output JSON structure and field presence

### 9.3 Manual Acceptance Testing

**Test Scenarios**:
1. Process sample PDF from URL
2. Verify JSON output has correct structure
3. Check rich tree visualization in CLI
4. Validate SourceID traceability (random spot checks)
5. Test error handling (invalid PDF, network failure, etc.)

## 10. Verification Checklist

- [x] State model updated (no mermaid/validation_report)
- [x] MindmapAgent implements 3-step workflow
- [x] Enhanced LLM prompt with 5 sections
- [x] JSON schema validation using jsonschema
- [x] Auto-enrichment adds level and original_text
- [x] Exception-based error handling
- [x] Rich tree visualization in demo.py
- [x] Pipeline docstrings updated
- [x] Dependencies added to pyproject.toml
- [ ] Unit tests written (recommended but not blocking)
- [ ] Manual acceptance testing with real PDFs
- [ ] Performance optimization if needed

## 11. Configuration

**Environment Variables** (`.env`):
```ini
# MinerU API
MINERU_TOKEN=your-mineru-token

# LLM Configuration
LLM_BASE_URL=https://api.openai.com/v1  # Or OpenRouter, Azure, etc.
LLM_API_KEY=your-api-key
LLM_MODEL=gpt-4o-mini  # Or any compatible model

# Optional
REQUEST_TIMEOUT=300  # 5 minutes for large papers
LOG_LEVEL=INFO
```

**Settings Class** (`paperreader/config.py`):
- Reads from environment with `pydantic-settings`
- Validates configuration on startup
- Provides sensible defaults

## 12. Known Limitations & Future Work

### 12.1 Current Limitations

1. **No DRY_RUN mode**: Cannot test without real LLM API calls (use mocks in tests)
2. **Context limits**: Very long papers (>100 pages) may exceed LLM context window
3. **No cost control**: No token counting or budget limits implemented
4. **Single-pass generation**: No iterative refinement or human-in-the-loop validation

### 12.2 Future Enhancements

1. **Chunking strategy**: For papers exceeding context limits, process in chunks
2. **Progressive refinement**: Multi-pass LLM calls for quality improvement
3. **Cost tracking**: Log token usage and estimated costs
4. **Alternative outputs**: Optional Mermaid conversion for visualization tools
5. **Quality metrics**: Automated scoring of mindmap quality

## 13. Migration Notes

### 13.1 Breaking Changes from Mermaid Approach

**Removed Components**:
- `services/mermaid.py`: Mermaid validator (no longer needed)
- `parsers/mindmap_parser.py`: Mermaid parser (no longer needed)
- `utils/traceability.py:attach_original_text()`: Integrated into agent

**Changed Components**:
- `agents/state.py`: Removed mermaid fields, validation_report
- `agents/mindmap_agent.py`: Rewrote Step 5 with JSON workflow
- `pipelines/pdf_to_mindmap.py`: Updated docstrings
- `demo.py`: Removed mermaid output, added rich tree

### 13.2 API Changes

**State Model**:
```python
# Old
state.mindmap_mermaid_valid  # Removed
state.validation_report      # Removed

# New
state.mindmap_json          # Final output with enrichment
# Exceptions raised on errors instead of validation_report
```

**MindmapAgent**:
```python
# Old
agent = MindmapAgent(mineru_client=client)

# New
agent = MindmapAgent(
    mineru_client=client,
    llm_client=None  # Optional, auto-initialized from settings
)
```

## 14. Deliverables

- ✅ Updated `agents/state.py` with JSON-first state model
- ✅ Updated `agents/mindmap_agent.py` with 3-step JSON workflow
- ✅ Enhanced LLM prompt with 5-section structure
- ✅ JSON schema validation using jsonschema
- ✅ Auto-enrichment with level and original_text
- ✅ Rich tree visualization in demo.py
- ✅ Updated documentation (this file)
- ⏳ Unit tests (recommended)
- ⏳ Manual acceptance testing

## 15. Implementation Summary

### 15.1 Completed (2025-11-06)

**Core Workflow**:
- LLM generates minimal JSON (title, source_id, children)
- JSON schema validation ensures structure correctness
- Auto-enrichment adds level and original_text fields
- Rich library provides terminal tree visualization

**Key Benefits**:
- Eliminated Mermaid syntax errors (brackets, indentation, special chars)
- Simplified validation using standard JSON tools
- Direct JSON output usable by frontend/CLI without conversion
- Reduced LLM burden with minimal 3-field schema

**Dependencies**:
- `openai>=1.0.0`: LLM API client
- `jsonschema>=4.0.0`: JSON validation
- `rich>=13.0.0`: Terminal tree visualization

### 15.2 Next Steps

Phase 4 is **complete and ready for testing**. Next actions:
- Write unit tests for new helper methods
- Manual acceptance testing with diverse PDFs
- Performance profiling for very long papers
- Consider chunking strategy if context limits are hit
