# SourceId Span Expansion Feature

## Overview

This document describes the sourceId span expansion mechanism implemented to support LLM-generated 2-element source_id spans `["Start", "End"]`.

## Problem Statement

The LLM generates mindmap nodes with `source_id` as a 2-element span array representing continuous ranges of academic markers:
- Example: `["P1.B3", "P1.B5"]` represents all markers from P1.B3 through P1.B5

The system needs to:
1. Parse these spans
2. Expand them to include all intermediate markers that actually exist in the PDF
3. Return a deduplicated set of markers
4. Handle edge cases (gaps, cross-page spans, invalid markers)

## Implementation

### Core Method: `_expand_source_id_span()`

Located in `paperreader/agents/mindmap_agent.py`:

```python
def _expand_source_id_span(
    self,
    start_marker: str,
    end_marker: str,
    source_map: Dict[str, Dict]
) -> list[str]:
    """Expand source_id span [Start, End] to full list of existing markers.

    Args:
        start_marker: Start SourceID (e.g., "P1.B3")
        end_marker: End SourceID (e.g., "P1.B5")
        source_map: SourceID → {text, page, block, bbox} mapping

    Returns:
        Ordered list of all existing markers in span (deduplicated)
    """
```

### Algorithm

1. **Parse Markers**: Extract page and block numbers using regex `P(\d+)\.B(\d+)`
2. **Iterate Range**: Loop through all pages and blocks in the span
   - Same page: `range(start_block, end_block + 1)`
   - Cross-page: All blocks on intermediate pages
3. **Filter Existing**: Only include markers that exist in source_map
4. **Deduplicate**: Use dict to maintain insertion order and deduplicate

### Integration with Enrichment

The `_enrich_mindmap_json()` method now calls `_expand_source_id_span()` during enrichment:

```python
# Expand span to full list of existing markers (deduplicated)
expanded_markers = self._expand_source_id_span(start_marker, end_marker, source_map)
enriched["sourceMarkers"] = expanded_markers
```

### Output Structure

Enriched mindmap nodes now contain:

```json
{
  "label": "Introduction",
  "sourceId": ["P1.B3", "P1.B5"],          // Original 2-element span
  "sourceMarkers": ["P1.B3", "P1.B4", "P1.B5"],  // Expanded deduplicated list
  "sourceText": "Combined text...",
  "level": 1,
  "page": 1,
  "children": []
}
```

## Edge Cases Handled

1. **Same-page spans**: `["P1.B3", "P1.B5"]` → only blocks on page 1
2. **Cross-page spans**: `["P1.B4", "P2.B2"]` → all blocks from P1.B4 through P2.B2
3. **Single marker**: `["P1.B3", "P1.B3"]` → `["P1.B3"]`
4. **Sparse markers**: Gaps in block sequence are handled (only existing markers included)
5. **Invalid markers**: Returns empty list `[]` with warning
6. **Empty source_map**: Returns empty list `[]`

## Test Coverage

Comprehensive test suite in `tests/test_source_id_expansion.py`:

- ✅ `test_expand_source_id_span_same_page` - Within single page
- ✅ `test_expand_source_id_span_cross_page` - Across multiple pages
- ✅ `test_expand_source_id_span_single_marker` - Start equals end
- ✅ `test_expand_source_id_span_missing_markers` - Gaps in sequence
- ✅ `test_expand_source_id_span_invalid_markers` - Invalid format
- ✅ `test_expand_source_id_span_empty_source_map` - Empty map
- ✅ `test_expand_source_id_span_deduplicated` - Deduplication
- ✅ `test_enrich_adds_source_markers_field` - Field addition
- ✅ `test_enrich_recursive_source_markers` - Recursive enrichment

All tests pass successfully.

## Performance Considerations

- **Time Complexity**: O(P × B) where P = page range, B = max blocks per page (typically 100)
- **Space Complexity**: O(M) where M = number of existing markers in span
- **Optimization**: Early termination when marker doesn't exist in source_map

## Usage Example

```python
agent = MindmapAgent(...)
state = MindmapState(pdf_source="paper.pdf")

# After workflow completes
mindmap_json = state.mindmap_json

# Each node now has sourceMarkers field
for node in walk_tree(mindmap_json):
    print(f"Label: {node['label']}")
    print(f"Span: {node['sourceId']}")
    print(f"Expanded: {node['sourceMarkers']}")
```

## Benefits

1. **Traceability**: Full list of source markers enables precise source tracking
2. **Validation**: Can verify all intermediate markers are valid
3. **Analysis**: Easier to analyze coverage and gaps in mindmap
4. **Debugging**: Clear view of which markers contributed to each node
5. **Deduplicated**: Guaranteed no duplicate markers in output

## Future Enhancements

Potential improvements:
- Add marker validation (ensure sequential order)
- Support custom block ranges per page
- Cache expansion results for performance
- Add metrics (coverage percentage, gap analysis)
