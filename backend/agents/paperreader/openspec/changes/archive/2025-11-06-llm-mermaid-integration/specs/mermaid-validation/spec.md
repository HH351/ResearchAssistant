# mermaid-validation Specification

## Purpose
Mermaid syntax validation service for checking mindmap structure, indentation, and SourceID marker format before JSON parsing.

## ADDED Requirements

### Requirement: Syntax Validation Method

The system SHALL validate Mermaid mindmap syntax structure.

#### Scenario: Valid mindmap validation

GIVEN valid Mermaid mindmap text
WHEN calling `validate_syntax(mermaid_text)`
THEN it SHALL check for mindmap keyword on first non-empty line
AND it SHALL validate 2-space indentation consistency
AND it SHALL validate SourceID marker format `[Px.By]`
AND it SHALL validate non-empty content (at least root + one child)
AND it SHALL return True for valid mindmap

#### Scenario: Missing mindmap keyword

GIVEN text without mindmap keyword
WHEN validating syntax
THEN it SHALL raise MermaidValidationError
AND error message SHALL indicate missing keyword
AND error SHALL include line number (line 1)

#### Scenario: Invalid content structure

GIVEN mindmap with only root node, no children
WHEN validating syntax
THEN it SHALL raise MermaidValidationError
AND error message SHALL indicate insufficient content
AND error SHALL suggest adding child nodes

---

### Requirement: Indentation Validation

The system SHALL enforce strict indentation rules for hierarchy.

#### Scenario: Valid 2-space indentation

GIVEN mindmap with consistent 2-space indentation
WHEN validating indentation
THEN it SHALL accept root node at column 0
AND it SHALL accept children with 2-space increments
AND it SHALL validate each level increases by exactly 2 spaces
AND validation SHALL pass

#### Scenario: Tab characters in indentation

GIVEN mindmap using tabs instead of spaces
WHEN validating indentation
THEN it SHALL raise MermaidValidationError
AND error message SHALL indicate tab character found
AND error SHALL show line number with tab
AND error SHALL suggest using 2 spaces instead

#### Scenario: Inconsistent space count

GIVEN mindmap with 4-space indentation
WHEN validating indentation
THEN it SHALL raise MermaidValidationError
AND error message SHALL indicate wrong indentation increment
AND error SHALL show expected vs actual spaces
AND error SHALL suggest using 2-space increments

#### Scenario: Skipped indentation levels

GIVEN mindmap jumping from 0 spaces to 4 spaces
WHEN validating hierarchy
THEN it SHALL raise MermaidValidationError
AND error message SHALL indicate skipped level
AND error SHALL explain indentation must increase by 2

---

### Requirement: SourceID Marker Format Validation

The system SHALL validate SourceID marker format in node labels.

#### Scenario: Valid single SourceID

GIVEN node label with valid SourceID `[P1.B1]`
WHEN validating SourceID format
THEN it SHALL match regex pattern `\[P\d+\.B\d+\]`
AND validation SHALL pass for that marker

#### Scenario: Valid multiple SourceIDs

GIVEN node label with multiple SourceIDs `[P1.B1, P2.B3, P5.B7]`
WHEN validating SourceID format
THEN it SHALL match pattern `\[P\d+\.B\d+(,\s*P\d+\.B\d+)*\]`
AND it SHALL accept comma-separated list
AND it SHALL accept optional whitespace after commas
AND validation SHALL pass

#### Scenario: Malformed SourceID syntax

GIVEN node label with invalid SourceID `[P1B1]` (missing dot)
WHEN validating SourceID format
THEN it SHALL raise MermaidValidationError
AND error message SHALL indicate malformed marker
AND error SHALL show expected format `[Px.By]`
AND error SHALL include line number

#### Scenario: Missing brackets

GIVEN node label with SourceID without brackets `P1.B1`
WHEN validating SourceID format
THEN it SHALL raise MermaidValidationError
AND error message SHALL indicate missing brackets
AND error SHALL show correct format with brackets

#### Scenario: Nodes without SourceIDs

GIVEN some node labels without SourceID markers
WHEN validating syntax
THEN it SHALL NOT raise error (SourceIDs optional at validation stage)
AND it SHALL allow nodes without markers
AND parsing stage will handle missing SourceIDs

---

### Requirement: Error Reporting with Context

The system SHALL provide detailed error messages for validation failures.

#### Scenario: MermaidValidationError structure

GIVEN any validation failure
WHEN raising MermaidValidationError
THEN error SHALL include descriptive message
AND error SHALL include line number where error occurred
AND error SHALL include snippet of invalid text (up to 80 chars)
AND error SHALL include suggestion for how to fix

#### Scenario: Line number accuracy

GIVEN validation error on specific line
WHEN reporting error
THEN line number SHALL be 1-indexed for user readability
AND line number SHALL match actual position in input text
AND snippet SHALL show exact problematic line

#### Scenario: Helpful fix suggestions

GIVEN tab character found
WHEN formatting error message
THEN suggestion SHALL say "Use 2-space indentation, not tabs"

GIVEN 4-space indentation found
WHEN formatting error message
THEN suggestion SHALL say "Use 2-space increments, not 4"

GIVEN malformed SourceID
WHEN formatting error message
THEN suggestion SHALL show correct format example `[P1.B1]`

---

### Requirement: Optional CLI Validation

The system SHALL support optional integration with Mermaid CLI tool.

#### Scenario: CLI tool availability check

GIVEN system may or may not have mmdc installed
WHEN initializing MermaidValidator
THEN it SHALL check if `mmdc` command exists
AND it SHALL log whether CLI validation available
AND it SHALL store availability flag for later use

#### Scenario: CLI validation when available

GIVEN mmdc tool is installed
WHEN validating mindmap with CLI enabled
THEN it SHALL write mindmap to temporary file
AND it SHALL execute `mmdc --check {temp_file}`
AND it SHALL parse CLI output for errors
AND it SHALL delete temporary file after validation
AND it SHALL raise MermaidValidationError for CLI errors

#### Scenario: Fallback to regex validation

GIVEN mmdc tool is not installed
WHEN validating mindmap
THEN it SHALL use regex-based validation only
AND it SHALL log warning that CLI validation unavailable
AND it SHALL NOT raise error for missing mmdc
AND validation SHALL proceed with regex checks

#### Scenario: CLI validation performance

GIVEN CLI validation is slower than regex
WHEN mmdc available but performance matters
THEN validator SHALL support disabling CLI validation
AND it SHALL accept `use_cli` parameter (default True)
AND it SHALL allow callers to prefer fast regex-only mode

---

### Requirement: Validation Performance

The system SHALL complete validation efficiently without blocking.

#### Scenario: Regex validation performance

GIVEN typical mindmap with 50 nodes
WHEN performing regex-based validation
THEN validation SHALL complete within 100ms
AND it SHALL process line-by-line without loading full text
AND memory usage SHALL remain O(1) per line

#### Scenario: CLI validation performance

GIVEN mmdc tool available and enabled
WHEN performing CLI validation
THEN validation SHALL complete within 1 second for typical mindmap
AND it SHALL include file I/O and subprocess overhead
AND it SHALL timeout after 5 seconds to prevent hanging

#### Scenario: Large mindmap handling

GIVEN mindmap with 500+ nodes
WHEN validating syntax
THEN it SHALL process efficiently without timeouts
AND it SHALL not load entire text into memory at once
AND it SHALL maintain line-by-line processing pattern

