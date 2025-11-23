# Proposal: Parsing & Traceability (Phase 2)

## Summary

Implement Phase 2 of the PDF-to-Mindmap workflow: parsing MinerU JSON output into strongly-typed dataclasses, generating STTF (Source-Tagged Text Format) with `[Px.By]` markers, and building source mapping for bidirectional traceability between mindmap nodes and PDF content.

## Problem

Phase 1 completed MinerU API integration, providing raw JSON output from PDF parsing. To enable mindmap generation in Phase 3, we need:

1. **Structured Data**: Convert MinerU's JSON into strongly-typed Python dataclasses for reliable access
2. **Index Consistency**: Fix inconsistent block indexes in MinerU output for accurate referencing
3. **STTF Generation**: Transform parsed content into Source-Tagged Text Format with `[Px.By]` markers
4. **Source Mapping**: Build bidirectional lookup between SourceIDs and original PDF content (text, page, bbox)

Without these capabilities, subsequent phases cannot reliably generate traceable mindmaps.

## Goals

### Primary Goals
- Parse MinerU JSON into `Root` dataclass with complete type safety
- Fix inconsistent block indexes across pages for sequential addressing
- Generate complete STTF text with `[Px.By]` markers (no truncation)
- Build source_map dictionary enabling SourceID → original text/location lookup
- Provide utilities for attaching source text to mindmap nodes

### Non-Goals
- LLM integration (Phase 4)
- Mermaid parsing (Phase 4)
- CLI interface (Phase 5)
- Multi-agent workflows (Phase 3+)

## Proposed Solution

### Architecture

```
MinerU JSON → parse_pdf_to_dataclass() → Root dataclass
                                            ↓
                                       fix_indexes()
                                            ↓
                        ┌───────────────────┴────────────────────┐
                        ↓                                        ↓
            build_sttf_full_text()                    build_source_map()
                        ↓                                        ↓
         STTF string with [Px.By] markers          source_map dictionary
                        └────────────┬───────────────────────────┘
                                     ↓
                          Used by Phase 3+ for mindmap generation
```

### Component Breakdown

**1. `parsers/pdf_structures.py`**
- Dataclass definitions matching MinerU JSON schema
- `parse_pdf_to_dataclass(raw_json: dict) -> Root` factory function
- `fix_block_indexes(root: Root) -> Root` to reindex blocks consistently

**2. `parsers/sttf_builder.py`**
- `build_sttf_full_text(root: Root) -> str` to generate complete STTF text
- Handles multiple block types: text, image, table, interline_equation
- Preserves all content without truncation (LLM handles token reduction via markers)

**3. `utils/traceability.py`**
- `build_source_map(root: Root) -> dict[str, dict]` creates SourceID lookup
- `get_text_by_source_id(source_map: dict, source_id: str) -> str` retrieval helper
- `attach_original_text(tree: dict, source_map: dict) -> dict` for mindmap enrichment (Phase 4+)

### Data Flow

1. **Input**: MinerU JSON from Phase 1 (`services/mineru.py`)
2. **Parsing**: `parse_pdf_to_dataclass()` → `Root` dataclass
3. **Index Fixing**: `fix_block_indexes()` → consistent block numbering
4. **Parallel Generation**:
   - `build_sttf_full_text()` → `"[P1.B1] Introduction...[P1.B2] Background..."`
   - `build_source_map()` → `{"P1.B1": {"text": "...", "page": 1, "bbox": [...]}}`
5. **Output**: STTF string + source_map for Phase 3 MindmapAgent

## Impact

### Benefits
- **Type Safety**: Dataclasses prevent JSON access errors
- **Index Consistency**: Sequential block numbering eliminates referencing errors
- **Complete Traceability**: Every mindmap node can trace back to exact PDF locations
- **Testability**: Strongly-typed structures enable comprehensive unit testing

### Risks & Mitigations
- **Risk**: MinerU schema changes break parsing
  - **Mitigation**: Comprehensive tests with real fixtures; schema version checking
- **Risk**: STTF text exceeds LLM context limits
  - **Mitigation**: Markers provide compression; future chunking if needed
- **Risk**: Block index fixing introduces errors
  - **Mitigation**: Extensive testing; preserve original indexes as metadata

## Dependencies

- **Requires**: Phase 1 (MinerU API client) complete
- **Enables**: Phase 3 (MindmapAgent), Phase 4 (LLM + Mermaid), Phase 5 (CLI)

## Testing Strategy

### Unit Tests (`tests/test_parsers.py`)
- Dataclass field validation with sample JSON
- Index fixing correctness (sequential numbering)
- STTF format validation (`[Px.By]` markers present)
- Source map completeness (all blocks mapped)

### Integration Tests
- End-to-end parsing with real MinerU fixture (`tests/fixtures/sample_mineru.json`)
- Manual spot-check: first/last paragraphs match original content
- SourceID lookup validation: `get_text_by_source_id("P1.B1")` returns correct text

### Validation Criteria
- [ ] All 27 Phase 1 tests still pass
- [ ] New parser tests pass with 100% coverage
- [ ] Sample MinerU JSON parses without errors
- [ ] STTF text contains all original content (no truncation)
- [ ] source_map has entry for every block in PDF

## Alternatives Considered

### Alternative 1: Use Pydantic instead of dataclasses
- **Pros**: Built-in validation, better error messages
- **Cons**: Additional dependency; overkill for simple parsing
- **Decision**: Stick with dataclasses + dataclasses-json for simplicity

### Alternative 2: Store STTF in database
- **Pros**: Persistence across sessions
- **Cons**: Premature optimization; adds complexity
- **Decision**: In-memory first; add persistence in Phase 5 if needed

### Alternative 3: Chunk STTF for LLM token limits
- **Pros**: Handles very large papers
- **Cons**: Complicates traceability; markers already compress
- **Decision**: Generate complete STTF; add chunking only if limits hit

## Open Questions

1. **Block Type Handling**: How should non-text blocks (images, tables) appear in STTF?
   - **Proposal**: Placeholder format `[Px.By] <image>`, `[Px.By] <table>` for awareness

2. **Index Fixing Strategy**: Reindex globally or per-page?
   - **Proposal**: Per-page sequential (B1, B2, ...) matching STTF format expectations

3. **Test Fixture Source**: Use real MinerU output or synthetic?
   - **Proposal**: Real MinerU JSON for authentic schema validation

## Success Criteria

### Functional
- MinerU JSON → Root dataclass parsing with 100% success rate
- STTF text generated with correct `[Px.By]` markers
- source_map provides accurate text retrieval for all blocks
- Index fixing produces sequential numbering without gaps

### Non-Functional
- Parsing completes in <1s for typical papers (50 pages)
- Memory usage scales linearly with paper size
- Code coverage ≥95% for parser modules

## Timeline

Estimated: **8-10 tasks**, ~2-3 hours implementation + testing

1. Define dataclasses (30 min)
2. Implement parsing + index fixing (45 min)
3. Build STTF generator (30 min)
4. Create source_map utilities (30 min)
5. Write unit tests (45 min)
6. Create test fixture (15 min)
7. Integration testing (30 min)
8. Documentation updates (15 min)
