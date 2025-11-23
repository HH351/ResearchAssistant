# mindmap-parsing Specification

## Purpose
Mermaid-to-JSON conversion service that parses validated Mermaid mindmap syntax into hierarchical JSON structure with SourceID validation and original text attachment.

## ADDED Requirements

### Requirement: MindmapNode Data Structure

The system SHALL define type-safe data structure for mindmap nodes.

#### Scenario: MindmapNode fields

GIVEN need for structured mindmap representation
WHEN defining MindmapNode dataclass
THEN it SHALL have field `label: str` for node text
AND it SHALL have field `sourceId: List[str]` for SourceID markers
AND it SHALL have field `children: List[MindmapNode]` for child nodes
AND it SHALL have field `depth: int` for indentation level
AND it SHALL have field `sourceText: Optional[str]` for original content

#### Scenario: Default values

GIVEN MindmapNode initialization
WHEN creating leaf node
THEN `children` SHALL default to empty list `[]`
AND `sourceId` SHALL default to empty list `[]`
AND `sourceText` SHALL default to None
AND `depth` SHALL be required parameter

#### Scenario: JSON serialization support

GIVEN MindmapNode instance with populated fields
WHEN converting to dictionary
THEN it SHALL use `dataclasses.asdict()` for conversion
AND nested children SHALL be recursively serialized
AND Optional fields SHALL serialize to null when None
AND result SHALL be valid JSON

---

### Requirement: Mermaid-to-JSON Conversion

The system SHALL parse Mermaid mindmap text into hierarchical tree structure.

#### Scenario: Basic parsing workflow

GIVEN valid Mermaid mindmap text
WHEN calling `parse_mermaid_to_tree(mermaid_text)`
THEN it SHALL skip first line with mindmap keyword
AND it SHALL parse each remaining line for structure
AND it SHALL extract indentation, label, and SourceIDs
AND it SHALL build parent-child relationships
AND it SHALL return root MindmapNode with complete tree

#### Scenario: Line parsing regex

GIVEN line with format `{indent}{label} [{sourceIds}]`
WHEN parsing individual line
THEN it SHALL use regex `^(\s*)(.+?)(?:\s*\[(P\d+\.B\d+(?:,\s*P\d+\.B\d+)*)\])?\s*$`
AND it SHALL capture leading whitespace group
AND it SHALL capture label text group (non-greedy)
AND it SHALL capture optional SourceID list group
AND it SHALL handle lines without SourceIDs

#### Scenario: Empty or whitespace-only lines

GIVEN Mermaid text with blank lines
WHEN parsing
THEN it SHALL skip empty lines
AND it SHALL skip lines with only whitespace
AND it SHALL continue with next valid line

---

### Requirement: SourceID Extraction and Parsing

The system SHALL extract and parse SourceID markers from node labels.

#### Scenario: Single SourceID extraction

GIVEN node label `"Introduction [P1.B1]"`
WHEN extracting SourceIDs
THEN it SHALL find marker `[P1.B1]`
AND it SHALL extract `P1.B1` as string
AND it SHALL add to sourceId list as `["P1.B1"]`
AND it SHALL remove marker from label, leaving `"Introduction"`

#### Scenario: Multiple SourceIDs extraction

GIVEN node label `"Methods [P3.B1, P3.B2, P4.B5]"`
WHEN extracting SourceIDs
THEN it SHALL split by comma
AND it SHALL strip whitespace from each
AND it SHALL create list `["P3.B1", "P3.B2", "P4.B5"]`
AND it SHALL remove entire marker from label

#### Scenario: Node without SourceIDs

GIVEN node label without SourceID markers
WHEN extracting SourceIDs
THEN sourceId list SHALL be empty `[]`
AND label SHALL remain unchanged
AND parsing SHALL continue without error

---

### Requirement: Hierarchy Building from Indentation

The system SHALL build parent-child relationships based on indentation levels.

#### Scenario: Root node identification

GIVEN first content line with zero indentation
WHEN building hierarchy
THEN it SHALL be created as root node
AND depth SHALL be 0
AND it SHALL have no parent

#### Scenario: Direct child relationship

GIVEN previous node at depth 0
AND current line indented by 2 spaces
WHEN building hierarchy
THEN current node SHALL have depth 1
AND it SHALL be added to root node's children
AND parent stack SHALL track root as current context

#### Scenario: Sibling relationship

GIVEN previous node at depth 1
AND current line also indented by 2 spaces
WHEN building hierarchy
THEN current node SHALL have depth 1
AND it SHALL be added to same parent's children
AND both nodes SHALL be siblings

#### Scenario: Back-traversal to ancestor

GIVEN previous node at depth 3
AND current line indented by 2 spaces (depth 1)
WHEN building hierarchy
THEN parent stack SHALL pop to depth 0 (root)
AND current node SHALL be added to root's children
AND hierarchy SHALL correctly represent structure

#### Scenario: Invalid depth jump

GIVEN previous node at depth 0
AND current line indented by 4 spaces
WHEN building hierarchy
THEN it SHALL raise MermaidParsingError
AND error SHALL indicate invalid indentation jump
AND error SHALL show line number

---

### Requirement: SourceID Validation Against source_map

The system SHALL validate SourceIDs exist in source_map.

#### Scenario: Valid SourceID validation

GIVEN mindmap tree with SourceIDs
AND source_map contains all referenced SourceIDs
WHEN calling `validate_source_ids(tree, source_map)`
THEN it SHALL recursively check all nodes
AND it SHALL verify each SourceID exists in source_map keys
AND it SHALL return empty list `[]` (no errors)

#### Scenario: Missing SourceID detection

GIVEN mindmap node with SourceID `"P5.B10"`
AND source_map does not contain key `"P5.B10"`
WHEN validating SourceIDs
THEN it SHALL collect `"P5.B10"` in error list
AND it SHALL continue checking other nodes
AND it SHALL return list of all missing SourceIDs

#### Scenario: Multiple missing SourceIDs

GIVEN tree with 3 nodes having invalid SourceIDs
WHEN validating SourceIDs
THEN it SHALL collect all 3 invalid IDs
AND it SHALL return complete list for reporting
AND it SHALL NOT raise exception (error reporting only)

#### Scenario: Empty SourceID list handling

GIVEN node with empty sourceId list `[]`
WHEN validating SourceIDs
THEN it SHALL NOT report as error
AND validation SHALL continue to other nodes
AND empty lists are allowed (warning, not error)

---

### Requirement: Integration with Phase 2 Utilities

The system SHALL integrate with Phase 2 traceability utilities.

#### Scenario: attach_original_text integration

GIVEN mindmap tree with validated SourceIDs
AND source_map from Phase 2
WHEN enriching tree with original text
THEN it SHALL import `attach_original_text` from utils.traceability
AND it SHALL call function with tree and source_map
AND it SHALL populate sourceText field of each node
AND it SHALL use Phase 2 text concatenation logic

#### Scenario: Multiple SourceIDs text concatenation

GIVEN node with sourceId `["P1.B1", "P1.B2"]`
AND source_map has text for both IDs
WHEN attaching original text
THEN it SHALL concatenate text from both blocks
AND it SHALL use `\n\n` separator between blocks
AND it SHALL store result in node.sourceText

#### Scenario: Missing SourceID in attach_original_text

GIVEN node with invalid SourceID
WHEN attaching original text
THEN Phase 2 utility SHALL handle gracefully
AND sourceText SHALL remain None or empty
AND no exception SHALL be raised during attachment

---

### Requirement: Error Handling for Malformed Mermaid

The system SHALL handle parsing errors with clear messages.

#### Scenario: MermaidParsingError structure

GIVEN any parsing failure
WHEN raising MermaidParsingError
THEN error SHALL include descriptive message
AND error SHALL include line number where error occurred
AND error SHALL suggest how to fix issue

#### Scenario: Orphaned node detection

GIVEN node with invalid parent relationship
WHEN determining parent from indentation
THEN it SHALL raise MermaidParsingError
AND error message SHALL indicate orphaned node
AND error SHALL show node depth and previous depth

#### Scenario: Malformed SourceID format

GIVEN SourceID that passed MermaidValidator but fails parsing
WHEN extracting SourceID components
THEN it SHALL raise MermaidParsingError
AND error SHALL indicate malformed format
AND error SHALL show expected format

#### Scenario: Empty mindmap handling

GIVEN mindmap text with no content nodes
WHEN parsing
THEN it SHALL raise MermaidParsingError
AND error message SHALL indicate empty mindmap
AND error SHALL require at least root node

---

### Requirement: Recursive Tree Traversal

The system SHALL support recursive operations on tree structure.

#### Scenario: SourceID validation traversal

GIVEN complete mindmap tree
WHEN validating SourceIDs
THEN it SHALL visit root node first
AND it SHALL recursively visit all children
AND it SHALL check SourceIDs at each node
AND it SHALL collect errors from all subtrees

#### Scenario: Text attachment traversal

GIVEN tree with nested children
WHEN attaching original text
THEN it SHALL visit nodes in depth-first order
AND it SHALL attach text at each node before children
AND it SHALL handle leaf nodes and parent nodes uniformly

#### Scenario: Tree depth calculation

GIVEN tree with 5 levels of nesting
WHEN building hierarchy
THEN each node SHALL track its depth accurately
AND depth SHALL increase by 1 for each child level
AND maximum depth SHALL be available for analysis

