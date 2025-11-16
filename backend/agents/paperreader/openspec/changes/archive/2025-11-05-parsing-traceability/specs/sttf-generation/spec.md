# STTF Generation Specification

## Context

Phase 2 requires generating Source-Tagged Text Format (STTF) from parsed Root dataclass to enable LLM-based mindmap generation with traceability. STTF MUST tag every content block with `[Px.By]` markers linking to exact PDF locations, with complete content preservation (no truncation).

## ADDED Requirements

### Requirement: STTF Format Structure

The system SHALL generate STTF text with `[Px.By]` markers for every content block.

#### Scenario: SourceID marker format

GIVEN a content block at page P, block B
WHEN generating STTF marker
THEN the marker SHALL be formatted as `[P{page}.B{block}]`
AND page numbers SHALL be 1-indexed for display (page_idx + 1)
AND block numbers SHALL use fixed sequential indexes
AND markers SHALL appear at the start of each block's content

#### Scenario: Text block formatting

GIVEN a para_block of type "text"
WHEN generating STTF representation
THEN it SHALL start with `[Px.By]` marker
AND it SHALL be followed by the full block text
AND multiple lines SHALL be joined with spaces or preserved line breaks
AND no text content SHALL be truncated

#### Scenario: Complete STTF structure

GIVEN a multi-page PDF parsed to Root dataclass
WHEN generating full STTF text
THEN it SHALL contain markers for every para_block
AND blocks SHALL appear in page order (page 1, page 2, ...)
AND within each page, blocks SHALL appear in sequential order (B1, B2, ...)
AND the complete STTF SHALL preserve all original content

---

### Requirement: Non-Text Block Handling

The system SHALL represent non-text blocks with placeholders in STTF.

#### Scenario: Image block placeholder

GIVEN a para_block of type "image"
WHEN generating STTF representation
THEN it SHALL be formatted as `[Px.By] <image>`
AND no attempt SHALL be made to extract image content
AND the placeholder SHALL indicate block type to LLM

#### Scenario: Table block placeholder

GIVEN a para_block of type "table"
WHEN generating STTF representation
THEN it SHALL be formatted as `[Px.By] <table>`
AND future table content extraction is enabled
AND the placeholder SHALL indicate block type to LLM

#### Scenario: Equation block placeholder

GIVEN a para_block of type "interline_equation"
WHEN generating STTF representation
THEN it SHALL be formatted as `[Px.By] <equation>`
AND the placeholder SHALL indicate technical content to LLM

---

### Requirement: Text Extraction

The system SHALL extract text from block lines accurately.

#### Scenario: Single-line block

GIVEN a para_block with one line containing one span
WHEN extracting text content
THEN the span's content string SHALL be returned
AND no extra whitespace SHALL be added

#### Scenario: Multi-line block

GIVEN a para_block with multiple lines
WHEN extracting text content
THEN each line's spans SHALL be concatenated
AND lines SHALL be joined with space or newline
AND original text flow SHALL be preserved

#### Scenario: Multi-span line

GIVEN a line with multiple spans
WHEN extracting text content
THEN all span contents SHALL be concatenated
AND span order SHALL be preserved
AND no content SHALL be dropped

#### Scenario: Empty spans handling

GIVEN a line with empty span content
WHEN extracting text content
THEN empty spans SHALL be skipped
AND non-empty spans SHALL be concatenated normally

---

### Requirement: STTF Build Function

The system SHALL provide a function to build complete STTF text from Root dataclass.

#### Scenario: Build full STTF

GIVEN a Root dataclass with fixed block indexes
WHEN calling `build_sttf_full_text(root)`
THEN it SHALL return a single string
AND the string SHALL contain all blocks with markers
AND the string SHALL be ready for LLM input

#### Scenario: Block separator format

GIVEN consecutive blocks in STTF
WHEN formatting STTF text
THEN blocks SHALL be separated by double newlines (`\n\n`)
AND markers SHALL be clearly visible
AND readability SHALL be maintained

#### Scenario: No content truncation

GIVEN a large PDF with 100+ pages
WHEN building STTF text
THEN ALL pages SHALL be included
AND ALL blocks SHALL be included
AND no content SHALL be truncated due to length
AND token reduction SHALL be left to LLM (markers compress effectively)

---

### Requirement: Whitespace Handling

The system SHALL handle whitespace consistently in STTF generation.

#### Scenario: Line break preservation

GIVEN text blocks with paragraph breaks
WHEN extracting text content
THEN paragraph breaks SHALL be preserved as double newlines
AND sentence breaks SHALL use single newlines
AND excessive whitespace SHALL be normalized

#### Scenario: Leading/trailing whitespace

GIVEN span content with leading/trailing spaces
WHEN concatenating span text
THEN leading/trailing whitespace SHALL be stripped
AND internal whitespace SHALL be preserved

---

### Requirement: Robustness

The system SHALL handle edge cases in STTF generation.

#### Scenario: Empty block handling

GIVEN a para_block with zero lines
WHEN generating STTF representation
THEN it SHALL produce marker only: `[Px.By]`
AND no crash SHALL occur
AND subsequent blocks SHALL process normally

#### Scenario: Missing fields handling

GIVEN a para_block missing optional fields
WHEN generating STTF representation
THEN it SHALL use safe defaults
AND generation SHALL complete without errors

#### Scenario: Unicode content

GIVEN para_blocks with unicode characters (Chinese, equations, symbols)
WHEN generating STTF text
THEN all unicode SHALL be preserved correctly
AND encoding errors SHALL not occur
AND the output SHALL be UTF-8 compatible

---

### Requirement: Performance

The system SHALL generate STTF efficiently for typical papers.

#### Scenario: Generation speed

GIVEN a 50-page PDF with 2500 blocks
WHEN calling `build_sttf_full_text(root)`
THEN it SHALL complete in less than 1 second
AND memory usage SHALL scale linearly with content size

---

### Requirement: Integration

The system SHALL integrate with Phase 3 MindmapAgent workflow.

#### Scenario: State dictionary integration

GIVEN a MindmapAgent with Root dataclass in state
WHEN generating STTF text
THEN the STTF string SHALL be stored in `state["sttf_full_text"]`
AND the STTF SHALL be ready for LLM prompt construction
AND downstream phases SHALL access STTF without reprocessing
