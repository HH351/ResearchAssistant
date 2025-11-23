# Dataclass Parsing Specification

## Context

Phase 2 requires parsing MinerU JSON output into strongly-typed Python dataclasses to enable reliable access to PDF content structure. The MinerU API returns a nested JSON with pages, blocks, lines, and spans that MUST be converted to type-safe dataclasses with consistent block indexing.

## ADDED Requirements

### Requirement: Dataclass Schema Definition

The system SHALL define dataclasses matching the MinerU JSON structure as specified in `doc.md`.

#### Scenario: SpansType dataclass

GIVEN a MinerU JSON span object
WHEN parsed into SpansType dataclass
THEN it SHALL have fields:
- `bbox: List[int]` - bounding box coordinates
- `score: float` - confidence score
- `content: str` - text content
- `type: str` - span type identifier

#### Scenario: LinesType dataclass

GIVEN a MinerU JSON line object
WHEN parsed into LinesType dataclass
THEN it SHALL have fields:
- `bbox: List[int]` - line bounding box
- `spans: List[SpansType]` - list of span objects
- `index: int` - line index (may be inconsistent from MinerU)

#### Scenario: Para_blocksType dataclass

GIVEN a MinerU JSON para_block object
WHEN parsed into Para_blocksType dataclass
THEN it SHALL have fields:
- `type: str` - block type (text, image, table, interline_equation)
- `bbox: List[int]` - block bounding box
- `lines: List[LinesType]` - list of line objects
- `index: int` - block index (may be inconsistent from MinerU)

#### Scenario: Pdf_infoType dataclass

GIVEN a MinerU JSON page object
WHEN parsed into Pdf_infoType dataclass
THEN it SHALL have fields:
- `page_idx: int` - zero-based page number
- `para_blocks: List[Para_blocksType]` - list of content blocks
- `page_size: List[int]` - page dimensions
- `preproc_blocks: List[dict]` - preprocessing data (ignored)
- `discarded_blocks: List[dict]` - discarded content (ignored)

#### Scenario: Root dataclass

GIVEN a complete MinerU JSON response
WHEN parsed into Root dataclass
THEN it SHALL have fields:
- `pdf_info: List[Pdf_infoType]` - list of pages
- `_backend: str` - MinerU backend identifier
- `_version_name: str` - MinerU version string

---

### Requirement: JSON to Dataclass Conversion

The system SHALL provide a factory function to convert MinerU JSON into Root dataclass.

#### Scenario: Successful parsing

GIVEN valid MinerU JSON matching expected schema
WHEN `parse_pdf_to_dataclass(raw_json)` is called
THEN it SHALL return a Root dataclass instance
AND all nested fields SHALL be populated correctly
AND no data SHALL be lost during conversion

#### Scenario: Missing required field

GIVEN MinerU JSON missing a required field (e.g., `pdf_info`)
WHEN `parse_pdf_to_dataclass(raw_json)` is called
THEN it SHALL raise `MinerUParsingError`
AND the error message SHALL identify the missing field
AND no partial dataclass SHALL be returned

#### Scenario: Type mismatch

GIVEN MinerU JSON with incorrect field type (e.g., `page_idx` as string)
WHEN `parse_pdf_to_dataclass(raw_json)` is called
THEN it SHALL raise `MinerUParsingError`
AND the error message SHALL identify the type mismatch
AND no invalid dataclass SHALL be returned

---

### Requirement: Block Index Fixing

The system SHALL fix inconsistent block indexes from MinerU to enable sequential addressing.

#### Scenario: Sequential block numbering

GIVEN a Root dataclass with inconsistent block indexes
WHEN `fix_block_indexes(root)` is called
THEN each page's para_blocks SHALL be renumbered sequentially
AND the first block SHALL have index 1
AND subsequent blocks SHALL increment by 1
AND no gaps SHALL exist in the sequence

#### Scenario: Multi-page consistency

GIVEN a Root dataclass with 3 pages, each having 5 blocks
WHEN `fix_block_indexes(root)` is called
THEN page 0 SHALL have blocks indexed 1-5
AND page 1 SHALL have blocks indexed 1-5
AND page 2 SHALL have blocks indexed 1-5
AND each page's indexes SHALL be independent

#### Scenario: Empty page handling

GIVEN a Root dataclass with a page having zero para_blocks
WHEN `fix_block_indexes(root)` is called
THEN the empty page SHALL not cause errors
AND other pages SHALL have correct sequential indexes

---

### Requirement: Error Handling

The system SHALL provide clear error messages for parsing failures.

#### Scenario: Custom exception class

GIVEN parsing errors can occur
WHEN defining error handling strategy
THEN a `MinerUParsingError` exception class SHALL exist
AND it SHALL inherit from base `Exception`
AND it SHALL be used for all parsing-related errors

#### Scenario: Descriptive error messages

GIVEN a parsing error occurs
WHEN the exception is raised
THEN the message SHALL include context (field name, expected type, etc.)
AND the message SHALL enable quick debugging
AND stack traces SHALL preserve original error location

---

### Requirement: Type Safety

The system SHALL use type hints throughout dataclass definitions.

#### Scenario: Field type annotations

GIVEN any dataclass field definition
WHEN inspecting the field
THEN it SHALL have a type annotation
AND the annotation SHALL match the MinerU JSON schema
AND complex types SHALL use `typing` module (List, Optional, etc.)

#### Scenario: Return type annotations

GIVEN functions that return dataclasses
WHEN defining function signatures
THEN return types SHALL be annotated
AND mypy type checking SHALL pass without errors

---

### Requirement: Dataclass JSON Integration

The system SHALL use `@dataclass_json` decorator for automatic serialization.

#### Scenario: Automatic JSON deserialization

GIVEN a MinerU JSON string
WHEN using `Root.from_dict(json.loads(json_string))`
THEN the Root dataclass SHALL be constructed automatically
AND all nested dataclasses SHALL be deserialized recursively

#### Scenario: JSON serialization support

GIVEN a Root dataclass instance
WHEN calling `root.to_dict()`
THEN a dictionary matching MinerU JSON schema SHALL be returned
AND the dictionary SHALL be JSON-serializable
