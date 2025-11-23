# Source Mapping Specification

## Context

Phase 2 requires building a source_map dictionary enabling bidirectional traceability between SourceIDs (`[Px.By]`) and original PDF content. The source_map MUST provide O(1) lookup of text, page, bounding box, and block type for any SourceID referenced in mindmap nodes.

## ADDED Requirements

### Requirement: Source Map Structure

The system SHALL build a dictionary mapping SourceID strings to metadata dictionaries.

#### Scenario: Source map schema

GIVEN a Root dataclass with fixed block indexes
WHEN building source_map
THEN it SHALL be a dict with string keys in format `"Px.By"`
AND each value SHALL be a dict with fields:
  - `text: str` - full block text or placeholder
  - `page: int` - 1-indexed page number for display
  - `bbox: List[int]` - bounding box [x0, y0, x1, y1]
  - `type: str` - block type (text, image, table, interline_equation)

#### Scenario: SourceID key format

GIVEN page index 0, block index 2
WHEN generating SourceID key
THEN the key SHALL be formatted as `"P1.B2"`
AND page SHALL be 1-indexed (page_idx + 1)
AND block SHALL use the fixed sequential index

#### Scenario: Complete coverage

GIVEN a Root dataclass with N pages and M total blocks
WHEN building source_map
THEN it SHALL contain exactly M entries
AND every para_block SHALL have a corresponding entry
AND no blocks SHALL be missing from the map

---

### Requirement: Source Map Build Function

The system SHALL provide a function to build source_map from Root dataclass.

#### Scenario: Build source map

GIVEN a Root dataclass with fixed block indexes
WHEN calling `build_source_map(root)`
THEN it SHALL return a dict[str, dict]
AND all blocks SHALL be mapped
AND the dict SHALL be JSON-serializable

#### Scenario: Text extraction for map

GIVEN a text para_block
WHEN building source_map entry
THEN the `text` field SHALL contain the full block text
AND the text SHALL match what appears in STTF

#### Scenario: Placeholder for non-text blocks

GIVEN an image para_block
WHEN building source_map entry
THEN the `text` field SHALL contain `"<image>"`
AND the type field SHALL be `"image"`

#### Scenario: Bounding box preservation

GIVEN a para_block with bbox [100, 200, 500, 300]
WHEN building source_map entry
THEN the `bbox` field SHALL preserve exact coordinates
AND the bbox SHALL enable PDF location highlighting

#### Scenario: Page number normalization

GIVEN a para_block on page_idx 0
WHEN building source_map entry
THEN the `page` field SHALL be 1 (1-indexed for display)
AND page numbering SHALL match STTF marker format

---

### Requirement: Source ID Retrieval

The system SHALL provide utility functions for retrieving content by SourceID.

#### Scenario: Get text by SourceID

GIVEN a source_map dictionary
AND a valid SourceID `"P1.B2"`
WHEN calling `get_text_by_source_id(source_map, "P1.B2")`
THEN it SHALL return the text field from the entry
AND it SHALL raise KeyError if SourceID not found

#### Scenario: Get metadata by SourceID

GIVEN a source_map dictionary
AND a valid SourceID
WHEN retrieving the entry by key
THEN all metadata fields SHALL be accessible
AND the entry SHALL be a regular dict (not custom class)

#### Scenario: Invalid SourceID handling

GIVEN a source_map dictionary
AND an invalid SourceID `"P99.B99"`
WHEN calling `get_text_by_source_id(source_map, "P99.B99")`
THEN it SHALL raise KeyError
AND the error message SHALL indicate the invalid SourceID

---

### Requirement: Mindmap Enrichment

The system SHALL provide utilities for attaching source text to mindmap nodes.

#### Scenario: Attach original text to node

GIVEN a mindmap tree node with `sourceId: ["P1.B1", "P1.B2"]`
AND a source_map dictionary
WHEN calling `attach_original_text(tree, source_map)`
THEN the node SHALL gain a `sourceText` field
AND the field SHALL contain concatenated text from all SourceIDs
AND child nodes SHALL be processed recursively

#### Scenario: Recursive tree traversal

GIVEN a mindmap tree with nested children
WHEN calling `attach_original_text(tree, source_map)`
THEN all nodes SHALL be enriched with sourceText
AND the tree structure SHALL be preserved
AND no nodes SHALL be skipped

#### Scenario: Missing SourceID handling

GIVEN a mindmap node with SourceID not in source_map
WHEN calling `attach_original_text(tree, source_map)`
THEN it SHALL log a warning
AND the node SHALL have sourceText `"[Source not found]"`
AND processing SHALL continue for other nodes

---

### Requirement: Performance

The system SHALL provide fast SourceID lookup.

#### Scenario: O(1) lookup complexity

GIVEN a source_map with 2500 entries
WHEN accessing any SourceID by key
THEN lookup SHALL complete in O(1) time
AND no linear search SHALL be required

#### Scenario: Memory efficiency

GIVEN a 50-page PDF with 2500 blocks
WHEN building source_map
THEN memory usage SHALL be approximately 500KB
AND the dict SHALL use Python's native dict implementation

---

### Requirement: Serialization

The system SHALL ensure source_map is JSON-serializable for Phase 5 output.

#### Scenario: JSON serialization

GIVEN a source_map dictionary
WHEN calling `json.dumps(source_map)`
THEN it SHALL serialize without errors
AND all values SHALL be JSON-compatible types
AND no custom classes SHALL prevent serialization

#### Scenario: Deserialization

GIVEN a JSON string from serialized source_map
WHEN calling `json.loads(json_string)`
THEN it SHALL deserialize to equivalent dict
AND all SourceID keys SHALL be preserved
AND all metadata SHALL be intact

---

### Requirement: Integration

The system SHALL integrate with Phase 3+ workflows.

#### Scenario: State dictionary integration

GIVEN a MindmapAgent with Root dataclass
WHEN building source_map
THEN it SHALL be stored in `state["source_map"]`
AND it SHALL be accessible to downstream phases
AND Phase 4 SHALL use it for mindmap validation

#### Scenario: CLI output integration

GIVEN a completed mindmap workflow
WHEN Phase 5 CLI outputs results
THEN source_map SHALL be written to JSON file
AND users SHALL be able to query SourceID mappings
AND PDF viewer integration SHALL use bbox coordinates

---

### Requirement: Robustness

The system SHALL handle edge cases in source mapping.

#### Scenario: Empty blocks

GIVEN a para_block with no lines
WHEN building source_map entry
THEN the `text` field SHALL be empty string
AND the entry SHALL still be created
AND no errors SHALL occur

#### Scenario: Duplicate SourceIDs

GIVEN a Root dataclass after index fixing
WHEN building source_map
THEN no SourceID SHALL appear twice as a key
AND the last occurrence SHALL not overwrite earlier ones (shouldn't happen with fixed indexes)

#### Scenario: Unicode in source text

GIVEN para_blocks with unicode content
WHEN building source_map
THEN all unicode SHALL be preserved in text field
AND JSON serialization SHALL handle UTF-8 correctly
