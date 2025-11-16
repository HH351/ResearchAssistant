# Design: Parsing & Traceability

## Overview

Phase 2 transforms MinerU JSON output into structured, traceable data suitable for LLM-based mindmap generation. This design establishes the parsing pipeline, dataclass schema, STTF format, and source mapping strategy.

## Architecture Decisions

### AD-1: Dataclass-based Parsing

**Decision**: Use Python `@dataclass` with `@dataclass_json` for MinerU JSON parsing

**Rationale**:
- **Type Safety**: Compile-time checking prevents JSON access errors
- **Simplicity**: No additional validation framework needed
- **Consistency**: Matches Phase 0/1 patterns (`config.py` uses similar approach)
- **Performance**: No runtime overhead vs dict access

**Alternatives Rejected**:
- **Pydantic**: Adds dependency; validation overkill for known schema
- **TypedDict**: Runtime checks only; less ergonomic

**Implications**:
- Must maintain dataclass definitions matching MinerU schema
- Schema changes require code updates (acceptable tradeoff)

---

### AD-2: Index Fixing Strategy

**Decision**: Fix block indexes per-page, sequential numbering (B1, B2, B3, ...)

**Rationale**:
- **Consistency**: MinerU returns inconsistent indexes (gaps, duplicates)
- **Simplicity**: Sequential numbering matches STTF format `[Px.By]`
- **Traceability**: Enables deterministic SourceID generation

**Implementation**:
```python
def fix_block_indexes(root: Root) -> Root:
    for page in root.pdf_info:
        for i, block in enumerate(page.para_blocks, start=1):
            block.index = i
    return root
```

**Alternatives Rejected**:
- **Preserve Original**: Original indexes are unreliable for referencing
- **Global Numbering**: Complicates page-based lookups

---

### AD-3: STTF Format Specification

**Decision**: Complete STTF with `[Px.By]` markers, no truncation

**Format**:
```
[P1.B1] This is the introduction paragraph...
[P1.B2] Background section discusses prior work...
[P2.B1] Methods section describes...
[P2.B2] <image>
[P2.B3] Figure caption text...
```

**Rationale**:
- **Completeness**: LLM receives full paper context (markers compress tokens)
- **Traceability**: Every line traces to exact PDF block
- **Consistency**: Predictable format for LLM prompting

**Block Type Handling**:
| Type | STTF Representation | Rationale |
|------|---------------------|-----------|
| `text` | Full content | Primary information |
| `image` | `<image>` placeholder | LLM needs awareness but no content |
| `table` | `<table>` placeholder | Future: extract structured data |
| `interline_equation` | `<equation>` placeholder | LLM marks as technical content |

**Alternatives Rejected**:
- **Truncated STTF**: Loses context; markers already compress
- **Chunked STTF**: Complicates traceability; premature optimization
- **Skip Non-Text**: LLM unaware of figures/tables

---

### AD-4: Source Map Structure

**Decision**: Dictionary mapping SourceID → metadata

**Schema**:
```python
source_map: dict[str, dict] = {
    "P1.B1": {
        "text": "Full block text content...",
        "page": 1,              # 1-indexed for display
        "bbox": [x0, y0, x1, y1],
        "type": "text"          # text|image|table|interline_equation
    },
    "P2.B2": {
        "text": "<image>",
        "page": 2,
        "bbox": [x0, y0, x1, y1],
        "type": "image"
    }
}
```

**Rationale**:
- **Fast Lookup**: O(1) access by SourceID
- **Complete Metadata**: text, location, type for rich traceability
- **Serializable**: JSON-friendly for Phase 5 output

**Alternatives Rejected**:
- **Nested Structure**: Slower lookup (page → block)
- **List of Objects**: O(n) search time
- **Database**: Premature; in-memory sufficient

---

### AD-5: Module Organization

**Decision**: Three modules with clear responsibilities

**Structure**:
```
paperreader/
├── parsers/
│   ├── pdf_structures.py    # Dataclasses + parsing
│   └── sttf_builder.py       # STTF generation
└── utils/
    └── traceability.py       # Source map + retrieval
```

**Rationale**:
- **Separation of Concerns**: Parsing ≠ STTF generation ≠ traceability
- **Reusability**: `traceability.py` used across all future agents
- **Testability**: Each module independently testable

**Module Responsibilities**:
- `pdf_structures.py`: Dataclass definitions, JSON → dataclass conversion, index fixing
- `sttf_builder.py`: Root → STTF string transformation
- `traceability.py`: SourceID mapping, retrieval utilities

---

## Data Flow

### Parsing Pipeline

```
MinerU JSON (from Phase 1)
    ↓
parse_pdf_to_dataclass()  [pdf_structures.py]
    ↓
Root dataclass (raw indexes)
    ↓
fix_block_indexes()  [pdf_structures.py]
    ↓
Root dataclass (fixed indexes)
    ├────────────────────────┬────────────────────────┐
    ↓                        ↓                        ↓
build_sttf_full_text()  build_source_map()     (future: other analyzers)
[sttf_builder.py]       [traceability.py]
    ↓                        ↓
STTF string            source_map dict
    └────────────────────────┴────────────────────────┘
                            ↓
                   Phase 3: MindmapAgent
```

### Type Flow

```python
# Input: MinerU JSON
raw_json: dict = mineru_client.get_extract_json(task_data)

# Step 1: Parse to dataclass
root: Root = parse_pdf_to_dataclass(raw_json)

# Step 2: Fix indexes
root = fix_block_indexes(root)

# Step 3a: Generate STTF
sttf_text: str = build_sttf_full_text(root)

# Step 3b: Build source map
source_map: dict[str, dict] = build_source_map(root)

# Phase 3 usage
state["root"] = root
state["sttf_full_text"] = sttf_text
state["source_map"] = source_map
```

---

## Error Handling

### Parsing Errors

**Strategy**: Fail fast with descriptive errors

```python
class MinerUParsingError(Exception):
    """Raised when MinerU JSON schema doesn't match expected structure."""
    pass

def parse_pdf_to_dataclass(raw_json: dict) -> Root:
    try:
        return Root.from_dict(raw_json)
    except KeyError as e:
        raise MinerUParsingError(f"Missing field in MinerU JSON: {e}")
    except TypeError as e:
        raise MinerUParsingError(f"Type mismatch in MinerU JSON: {e}")
```

**Rationale**:
- Schema changes should surface immediately
- Clear errors aid debugging
- No silent data corruption

---

## Testing Strategy

### Unit Test Coverage

**`tests/test_parsers.py`**:
```python
class TestPdfStructures:
    def test_parse_valid_json(self):
        """Parse complete MinerU JSON successfully."""

    def test_parse_missing_field(self):
        """Raise MinerUParsingError on missing required field."""

    def test_fix_block_indexes(self):
        """Sequential block numbering across pages."""

    def test_dataclass_field_types(self):
        """All fields have correct types."""

class TestSttfBuilder:
    def test_build_sttf_text_blocks(self):
        """Text blocks generate [Px.By] markers."""

    def test_build_sttf_image_placeholder(self):
        """Image blocks generate <image> placeholder."""

    def test_build_sttf_complete(self):
        """No content truncation in STTF."""

    def test_sttf_line_breaks(self):
        """Proper line breaks between blocks."""

class TestTraceability:
    def test_build_source_map(self):
        """source_map has entry for every block."""

    def test_get_text_by_source_id(self):
        """Retrieve correct text for given SourceID."""

    def test_source_map_bbox(self):
        """bbox coordinates preserved."""

    def test_source_map_page_numbering(self):
        """Page numbers are 1-indexed for display."""
```

### Integration Tests

**Fixture**: `tests/fixtures/sample_mineru.json` (real MinerU output)

```python
def test_end_to_end_parsing():
    """Complete pipeline: JSON → Root → STTF + source_map."""
    with open("tests/fixtures/sample_mineru.json") as f:
        raw_json = json.load(f)

    root = parse_pdf_to_dataclass(raw_json)
    root = fix_block_indexes(root)
    sttf = build_sttf_full_text(root)
    source_map = build_source_map(root)

    # Validate STTF
    assert "[P1.B1]" in sttf
    assert len(sttf) > 0

    # Validate source_map
    assert "P1.B1" in source_map
    assert source_map["P1.B1"]["page"] == 1
```

---

## Performance Considerations

### Memory Usage

**Expected**: O(n) where n = paper size in pages

- Dataclass memory: ~1KB per block × 50 blocks/page × 50 pages = ~2.5 MB
- STTF string: ~500 chars/block × 2500 blocks = ~1.25 MB
- source_map: ~200 bytes/block × 2500 blocks = ~500 KB
- **Total**: ~4-5 MB for 50-page paper (acceptable)

### Parsing Speed

**Target**: <1s for 50-page paper

- JSON → dataclass: ~100ms (dataclasses-json overhead)
- Index fixing: ~10ms (single pass)
- STTF generation: ~200ms (string concatenation)
- source_map build: ~100ms (dict construction)
- **Total**: ~400-500ms (well under target)

---

## Future Extensions

### Phase 3+ Integration Points

**MindmapAgent Usage**:
```python
class MindmapAgent:
    def run(self, state: dict) -> dict:
        # ... MinerU API call ...

        # Phase 2 integration
        root = parse_pdf_to_dataclass(raw_json)
        root = fix_block_indexes(root)

        state["sttf_full_text"] = build_sttf_full_text(root)
        state["source_map"] = build_source_map(root)

        # Phase 4: LLM uses sttf_full_text
        # Phase 5: CLI outputs source_map

        return state
```

### Extensibility

**Additional Block Types**: Easy to add new placeholders
```python
BLOCK_TYPE_FORMATS = {
    "text": lambda lines: extract_text(lines),
    "image": lambda lines: "<image>",
    "table": lambda lines: "<table>",
    "interline_equation": lambda lines: "<equation>",
    "chart": lambda lines: "<chart>",  # Future
}
```

**Alternative STTF Formats**: Configuration-driven
```python
STTF_MARKER_FORMAT = "[P{page}.B{block}]"  # Configurable
```

---

## Open Issues

### Issue 1: MinerU Schema Versioning

**Question**: How to handle MinerU API schema changes?

**Options**:
1. Schema version field in dataclass
2. Try-except with fallback parsing
3. Strict version checking with error

**Recommendation**: Option 3 initially; add fallback if schema evolves

### Issue 2: Multi-Column Layout

**Question**: Does block ordering respect reading order in multi-column papers?

**Research Needed**: Test with multi-column fixture
**Mitigation**: May need column-aware reordering in future

---

## Validation Checklist

- [ ] All dataclass fields match MinerU JSON schema
- [ ] Index fixing produces sequential numbering
- [ ] STTF contains all content (no truncation)
- [ ] source_map enables O(1) lookup by SourceID
- [ ] Tests achieve ≥95% code coverage
- [ ] Integration test passes with real fixture
- [ ] Documentation updated in README.md and CLAUDE.md
