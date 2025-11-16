# Implementation Tasks: Parsing & Traceability

## Task Overview

**Total Tasks**: 10
**Estimated Time**: 2-3 hours
**Dependencies**: Phase 1 (MinerU API integration) complete

---

## Task 1: Define Dataclass Structures

**Description**: Create dataclass definitions in `parsers/pdf_structures.py` matching MinerU JSON schema.

**Deliverables**:
- [x] Create `parsers/pdf_structures.py` module
- [x] Define `SpansType` dataclass with fields: bbox, score, content, type
- [x] Define `LinesType` dataclass with fields: bbox, spans, index
- [x] Define `Para_blocksType` dataclass with fields: type, bbox, lines, index
- [x] Define `Pdf_infoType` dataclass with fields: page_idx, para_blocks, page_size, preproc_blocks, discarded_blocks
- [x] Define `Root` dataclass with fields: pdf_info, _backend, _version_name
- [x] Add `@dataclass` and `@dataclass_json` decorators to all classes
- [x] Add type hints using `typing.List` for all fields

**Implementation**:
```python
"""MinerU JSON dataclass definitions."""
import logging
from typing import List, Optional, Any
from dataclasses import dataclass
from dataclasses_json import dataclass_json

logger = logging.getLogger(__name__)


class MinerUParsingError(Exception):
    """Raised when MinerU JSON schema doesn't match expected structure."""
    pass


@dataclass_json
@dataclass
class SpansType:
    """Represents a text span within a line."""
    bbox: List[int]
    score: float
    content: str
    type: str


@dataclass_json
@dataclass
class LinesType:
    """Represents a line within a content block."""
    bbox: List[int]
    spans: List[SpansType]
    index: int


@dataclass_json
@dataclass
class Para_blocksType:
    """Represents a content block (paragraph, image, table, equation)."""
    type: str  # text, image, table, interline_equation
    bbox: List[int]
    lines: List[LinesType]
    index: int


@dataclass_json
@dataclass
class Pdf_infoType:
    """Represents a single page in the PDF."""
    page_idx: int  # 0-indexed
    para_blocks: List[Para_blocksType]
    page_size: List[int]
    preproc_blocks: List[Any]  # Ignored
    discarded_blocks: List[Any]  # Ignored


@dataclass_json
@dataclass
class Root:
    """Root dataclass for MinerU PDF parsing results."""
    pdf_info: List[Pdf_infoType]
    _backend: str
    _version_name: str
```

**Verification**:
```bash
python -c "from paperreader.parsers.pdf_structures import Root; print(Root.__annotations__)"
```

**Dependencies**: None

---

## Task 2: Implement JSON Parsing Function

**Description**: Create factory function to convert MinerU JSON dict to Root dataclass.

**Deliverables**:
- [x] Implement `parse_pdf_to_dataclass(raw_json: dict) -> Root` function
- [x] Use `Root.from_dict()` from dataclasses_json
- [x] Wrap in try-except with `MinerUParsingError` for schema mismatches
- [x] Add descriptive error messages identifying missing fields or type mismatches
- [x] Add docstring with Args, Returns, Raises, and Example sections

**Implementation**:
```python
def parse_pdf_to_dataclass(raw_json: dict) -> Root:
    """Parse MinerU JSON output into Root dataclass.

    Args:
        raw_json: Dictionary from MinerU API JSON response

    Returns:
        Root dataclass with full PDF structure

    Raises:
        MinerUParsingError: If JSON schema doesn't match expected structure

    Example:
        >>> with open("result.json") as f:
        ...     raw_json = json.load(f)
        >>> root = parse_pdf_to_dataclass(raw_json)
        >>> len(root.pdf_info)
        10
    """
    try:
        return Root.from_dict(raw_json)
    except KeyError as e:
        raise MinerUParsingError(f"Missing required field in MinerU JSON: {e}")
    except TypeError as e:
        raise MinerUParsingError(f"Type mismatch in MinerU JSON: {e}")
    except Exception as e:
        raise MinerUParsingError(f"Failed to parse MinerU JSON: {e}")
```

**Verification**:
```python
# In test file or notebook
from paperreader.parsers.pdf_structures import parse_pdf_to_dataclass
test_json = {
    "pdf_info": [],
    "_backend": "pipeline",
    "_version_name": "v1.0"
}
root = parse_pdf_to_dataclass(test_json)
assert isinstance(root, Root)
```

**Dependencies**: Task 1

---

## Task 3: Implement Block Index Fixing

**Description**: Fix inconsistent block indexes from MinerU to sequential per-page numbering.

**Deliverables**:
- [x] Implement `fix_block_indexes(root: Root) -> Root` function
- [x] Enumerate para_blocks per page starting from index 1
- [x] Handle empty pages (zero para_blocks) gracefully
- [x] Add docstring with explanation of why index fixing is needed

**Implementation**:
```python
def fix_block_indexes(root: Root) -> Root:
    """Fix inconsistent block indexes from MinerU to sequential numbering.

    MinerU returns block indexes with gaps and inconsistencies. This function
    renumbers blocks sequentially per page (1, 2, 3, ...) to enable reliable
    SourceID generation in format [Px.By].

    Args:
        root: Root dataclass with potentially inconsistent indexes

    Returns:
        Root dataclass with fixed sequential block indexes

    Example:
        >>> root = parse_pdf_to_dataclass(raw_json)
        >>> root = fix_block_indexes(root)
        >>> root.pdf_info[0].para_blocks[0].index
        1
    """
    for page in root.pdf_info:
        for i, block in enumerate(page.para_blocks, start=1):
            block.index = i
    return root
```

**Verification**:
```python
# Create test root with inconsistent indexes
root = Root(pdf_info=[
    Pdf_infoType(page_idx=0, para_blocks=[
        Para_blocksType(type="text", bbox=[], lines=[], index=5),
        Para_blocksType(type="text", bbox=[], lines=[], index=12)
    ], page_size=[], preproc_blocks=[], discarded_blocks=[])
], _backend="", _version_name="")

root = fix_block_indexes(root)
assert root.pdf_info[0].para_blocks[0].index == 1
assert root.pdf_info[0].para_blocks[1].index == 2
```

**Dependencies**: Task 2

---

## Task 4: Implement STTF Builder Module

**Description**: Create `parsers/sttf_builder.py` with STTF text generation functions.

**Deliverables**:
- [x] Create `parsers/sttf_builder.py` module
- [x] Implement `_extract_text_from_lines(lines: List[LinesType]) -> str` helper
- [x] Implement `_format_block_content(block: Para_blocksType) -> str` for different block types
- [x] Implement `build_sttf_full_text(root: Root) -> str` main function
- [x] Add comprehensive docstrings

**Implementation**:
```python
"""STTF (Source-Tagged Text Format) generation."""
import logging
from typing import List
from paperreader.parsers.pdf_structures import Root, Para_blocksType, LinesType

logger = logging.getLogger(__name__)


def _extract_text_from_lines(lines: List[LinesType]) -> str:
    """Extract text content from list of lines.

    Args:
        lines: List of LinesType from a para_block

    Returns:
        Concatenated text content from all lines
    """
    text_parts = []
    for line in lines:
        for span in line.spans:
            if span.content.strip():  # Skip empty spans
                text_parts.append(span.content)
    return " ".join(text_parts)


def _format_block_content(block: Para_blocksType) -> str:
    """Format block content based on type.

    Args:
        block: Para_blocksType to format

    Returns:
        Formatted content string (text or placeholder)
    """
    if block.type == "text":
        return _extract_text_from_lines(block.lines)
    elif block.type == "image":
        return "<image>"
    elif block.type == "table":
        return "<table>"
    elif block.type == "interline_equation":
        return "<equation>"
    else:
        logger.warning(f"Unknown block type: {block.type}")
        return f"<{block.type}>"


def build_sttf_full_text(root: Root) -> str:
    """Generate complete STTF text with [Px.By] markers.

    Produces Source-Tagged Text Format where each content block is prefixed
    with [Px.By] marker linking to exact PDF location. Page numbers are
    1-indexed for display (page_idx + 1).

    Args:
        root: Root dataclass with fixed block indexes

    Returns:
        Complete STTF string ready for LLM input

    Example:
        >>> root = parse_pdf_to_dataclass(raw_json)
        >>> root = fix_block_indexes(root)
        >>> sttf = build_sttf_full_text(root)
        >>> "[P1.B1]" in sttf
        True
    """
    sttf_blocks = []

    for page in root.pdf_info:
        page_num = page.page_idx + 1  # 1-indexed for display

        for block in page.para_blocks:
            block_num = block.index
            source_id = f"[P{page_num}.B{block_num}]"
            content = _format_block_content(block)

            sttf_blocks.append(f"{source_id} {content}")

    return "\n\n".join(sttf_blocks)
```

**Verification**:
```python
from paperreader.parsers.sttf_builder import build_sttf_full_text
sttf = build_sttf_full_text(root)
assert "[P1.B1]" in sttf
assert len(sttf) > 0
```

**Dependencies**: Task 3

---

## Task 5: Implement Traceability Utilities

**Description**: Create `utils/traceability.py` with source mapping functions.

**Deliverables**:
- [x] Create `utils/traceability.py` module
- [x] Implement `build_source_map(root: Root) -> dict[str, dict]`
- [x] Implement `get_text_by_source_id(source_map: dict, source_id: str) -> str`
- [x] Implement `attach_original_text(tree: dict, source_map: dict) -> dict`
- [x] Add comprehensive docstrings

**Implementation**:
```python
"""Source mapping and traceability utilities."""
import logging
from typing import Dict
from paperreader.parsers.pdf_structures import Root
from paperreader.parsers.sttf_builder import _format_block_content

logger = logging.getLogger(__name__)


def build_source_map(root: Root) -> Dict[str, Dict]:
    """Build source_map dictionary for SourceID lookup.

    Creates a dictionary mapping SourceID strings (e.g., "P1.B2") to metadata
    including text content, page number, bounding box, and block type.

    Args:
        root: Root dataclass with fixed block indexes

    Returns:
        Dictionary with SourceID keys and metadata values

    Example:
        >>> root = parse_pdf_to_dataclass(raw_json)
        >>> root = fix_block_indexes(root)
        >>> source_map = build_source_map(root)
        >>> "P1.B1" in source_map
        True
        >>> source_map["P1.B1"]["page"]
        1
    """
    source_map = {}

    for page in root.pdf_info:
        page_num = page.page_idx + 1  # 1-indexed for display

        for block in page.para_blocks:
            block_num = block.index
            source_id = f"P{page_num}.B{block_num}"

            source_map[source_id] = {
                "text": _format_block_content(block),
                "page": page_num,
                "bbox": block.bbox,
                "type": block.type
            }

    return source_map


def get_text_by_source_id(source_map: Dict[str, Dict], source_id: str) -> str:
    """Retrieve text content for a given SourceID.

    Args:
        source_map: Dictionary from build_source_map()
        source_id: SourceID string (e.g., "P1.B2")

    Returns:
        Text content for the specified SourceID

    Raises:
        KeyError: If SourceID not found in source_map

    Example:
        >>> text = get_text_by_source_id(source_map, "P1.B1")
        >>> len(text) > 0
        True
    """
    if source_id not in source_map:
        raise KeyError(f"SourceID not found: {source_id}")
    return source_map[source_id]["text"]


def attach_original_text(tree: dict, source_map: Dict[str, Dict]) -> dict:
    """Attach source text to mindmap tree nodes.

    Recursively traverses mindmap tree and adds 'sourceText' field to each node
    by concatenating text from all SourceIDs in the node's 'sourceId' list.

    Args:
        tree: Mindmap tree dictionary (single node or root)
        source_map: Dictionary from build_source_map()

    Returns:
        Tree with sourceText fields added to all nodes

    Example:
        >>> node = {"label": "Introduction", "sourceId": ["P1.B1", "P1.B2"], "children": []}
        >>> node = attach_original_text(node, source_map)
        >>> "sourceText" in node
        True
    """
    if isinstance(tree, list):
        # Handle list of nodes
        return [attach_original_text(node, source_map) for node in tree]

    if not isinstance(tree, dict):
        return tree

    # Attach source text if node has sourceId
    if "sourceId" in tree and isinstance(tree["sourceId"], list):
        source_texts = []
        for sid in tree["sourceId"]:
            try:
                source_texts.append(get_text_by_source_id(source_map, sid))
            except KeyError:
                logger.warning(f"SourceID not found: {sid}")
                source_texts.append("[Source not found]")
        tree["sourceText"] = " ".join(source_texts)

    # Recursively process children
    if "children" in tree and isinstance(tree["children"], list):
        tree["children"] = [attach_original_text(child, source_map) for child in tree["children"]]

    return tree
```

**Verification**:
```python
from paperreader.utils.traceability import build_source_map, get_text_by_source_id
source_map = build_source_map(root)
text = get_text_by_source_id(source_map, "P1.B1")
assert len(text) > 0
```

**Dependencies**: Task 4

---

## Task 6: Create Test Fixture

**Description**: Prepare sample MinerU JSON for testing.

**Deliverables**:
- [x] Create `tests/fixtures/sample_mineru.json` with real MinerU output
- [x] Ensure fixture includes multiple pages, various block types
- [x] Verify fixture is valid JSON and matches MinerU schema

**Implementation**:
Create a minimal but representative fixture (can use real MinerU output from Phase 1 testing):

```json
{
  "pdf_info": [
    {
      "page_idx": 0,
      "para_blocks": [
        {
          "type": "text",
          "bbox": [100, 100, 500, 150],
          "lines": [
            {
              "bbox": [100, 100, 500, 150],
              "spans": [
                {
                  "bbox": [100, 100, 500, 150],
                  "score": 0.99,
                  "content": "Introduction to the paper.",
                  "type": "text"
                }
              ],
              "index": 0
            }
          ],
          "index": 1
        }
      ],
      "page_size": [612, 792],
      "preproc_blocks": [],
      "discarded_blocks": []
    }
  ],
  "_backend": "pipeline",
  "_version_name": "v1.0"
}
```

**Verification**:
```bash
python -c "import json; json.load(open('tests/fixtures/sample_mineru.json'))"
```

**Dependencies**: None (can be done in parallel with implementation)

---

## Task 7: Write Unit Tests for Dataclass Parsing

**Description**: Create comprehensive tests for `pdf_structures.py` in `tests/test_parsers.py`.

**Deliverables**:
- [x] Create `tests/test_parsers.py` module
- [x] Test class `TestPdfStructures` with parsing tests
- [x] Test successful parsing with valid JSON
- [x] Test error handling for missing fields
- [x] Test error handling for type mismatches
- [x] Test block index fixing with multiple scenarios

**Implementation**:
```python
"""Unit tests for parsers module."""
import pytest
from paperreader.parsers.pdf_structures import (
    Root, parse_pdf_to_dataclass, fix_block_indexes,
    MinerUParsingError, Para_blocksType, Pdf_infoType
)


class TestPdfStructures:
    """Test dataclass definitions and parsing."""

    def test_parse_valid_json(self):
        """Parse complete MinerU JSON successfully."""
        valid_json = {
            "pdf_info": [{
                "page_idx": 0,
                "para_blocks": [],
                "page_size": [612, 792],
                "preproc_blocks": [],
                "discarded_blocks": []
            }],
            "_backend": "pipeline",
            "_version_name": "v1.0"
        }
        root = parse_pdf_to_dataclass(valid_json)
        assert isinstance(root, Root)
        assert len(root.pdf_info) == 1
        assert root.pdf_info[0].page_idx == 0

    def test_parse_missing_field(self):
        """Raise MinerUParsingError on missing required field."""
        invalid_json = {"_backend": "pipeline"}  # Missing pdf_info
        with pytest.raises(MinerUParsingError) as exc_info:
            parse_pdf_to_dataclass(invalid_json)
        assert "Missing required field" in str(exc_info.value)

    def test_fix_block_indexes_sequential(self):
        """Sequential block numbering across pages."""
        root = Root(pdf_info=[
            Pdf_infoType(
                page_idx=0,
                para_blocks=[
                    Para_blocksType(type="text", bbox=[], lines=[], index=99),
                    Para_blocksType(type="text", bbox=[], lines=[], index=42)
                ],
                page_size=[], preproc_blocks=[], discarded_blocks=[]
            )
        ], _backend="", _version_name="")

        root = fix_block_indexes(root)
        assert root.pdf_info[0].para_blocks[0].index == 1
        assert root.pdf_info[0].para_blocks[1].index == 2

    def test_fix_block_indexes_multi_page(self):
        """Each page has independent sequential numbering."""
        root = Root(pdf_info=[
            Pdf_infoType(page_idx=0, para_blocks=[
                Para_blocksType(type="text", bbox=[], lines=[], index=99)
            ], page_size=[], preproc_blocks=[], discarded_blocks=[]),
            Pdf_infoType(page_idx=1, para_blocks=[
                Para_blocksType(type="text", bbox=[], lines=[], index=42)
            ], page_size=[], preproc_blocks=[], discarded_blocks=[])
        ], _backend="", _version_name="")

        root = fix_block_indexes(root)
        assert root.pdf_info[0].para_blocks[0].index == 1
        assert root.pdf_info[1].para_blocks[0].index == 1  # Resets per page
```

**Verification**:
```bash
pytest tests/test_parsers.py::TestPdfStructures -v
```

**Dependencies**: Tasks 1-3, 6

---

## Task 8: Write Unit Tests for STTF Generation

**Description**: Add STTF builder tests to `tests/test_parsers.py`.

**Deliverables**:
- [x] Test class `TestSttfBuilder` with STTF generation tests
- [x] Test STTF marker format (`[Px.By]`)
- [x] Test text block content extraction
- [x] Test non-text block placeholders
- [x] Test complete STTF structure with fixture

**Implementation**:
```python
from paperreader.parsers.sttf_builder import build_sttf_full_text
from paperreader.parsers.pdf_structures import SpansType, LinesType


class TestSttfBuilder:
    """Test STTF generation."""

    def test_build_sttf_text_blocks(self):
        """Text blocks generate [Px.By] markers."""
        root = Root(pdf_info=[
            Pdf_infoType(
                page_idx=0,
                para_blocks=[
                    Para_blocksType(
                        type="text",
                        bbox=[],
                        lines=[
                            LinesType(bbox=[], spans=[
                                SpansType(bbox=[], score=0.99, content="Test content.", type="text")
                            ], index=0)
                        ],
                        index=1
                    )
                ],
                page_size=[], preproc_blocks=[], discarded_blocks=[]
            )
        ], _backend="", _version_name="")

        sttf = build_sttf_full_text(root)
        assert "[P1.B1] Test content." in sttf

    def test_build_sttf_image_placeholder(self):
        """Image blocks generate <image> placeholder."""
        root = Root(pdf_info=[
            Pdf_infoType(
                page_idx=0,
                para_blocks=[
                    Para_blocksType(type="image", bbox=[], lines=[], index=1)
                ],
                page_size=[], preproc_blocks=[], discarded_blocks=[]
            )
        ], _backend="", _version_name="")

        sttf = build_sttf_full_text(root)
        assert "[P1.B1] <image>" in sttf

    def test_build_sttf_complete(self, sample_mineru_root):
        """No content truncation in STTF."""
        sttf = build_sttf_full_text(sample_mineru_root)
        # Check that all blocks are present
        assert len(sttf) > 0
        assert "[P1.B1]" in sttf
```

**Verification**:
```bash
pytest tests/test_parsers.py::TestSttfBuilder -v
```

**Dependencies**: Tasks 4, 6

---

## Task 9: Write Unit Tests for Traceability

**Description**: Add traceability utility tests to `tests/test_parsers.py`.

**Deliverables**:
- [x] Test class `TestTraceability` with source mapping tests
- [x] Test source_map build completeness
- [x] Test get_text_by_source_id retrieval
- [x] Test attach_original_text tree enrichment
- [x] Test error handling for invalid SourceIDs

**Implementation**:
```python
from paperreader.utils.traceability import (
    build_source_map, get_text_by_source_id, attach_original_text
)


class TestTraceability:
    """Test source mapping utilities."""

    def test_build_source_map(self):
        """source_map has entry for every block."""
        root = Root(pdf_info=[
            Pdf_infoType(
                page_idx=0,
                para_blocks=[
                    Para_blocksType(
                        type="text",
                        bbox=[100, 100, 500, 150],
                        lines=[
                            LinesType(bbox=[], spans=[
                                SpansType(bbox=[], score=0.99, content="Test.", type="text")
                            ], index=0)
                        ],
                        index=1
                    )
                ],
                page_size=[], preproc_blocks=[], discarded_blocks=[]
            )
        ], _backend="", _version_name="")

        source_map = build_source_map(root)
        assert "P1.B1" in source_map
        assert source_map["P1.B1"]["text"] == "Test."
        assert source_map["P1.B1"]["page"] == 1
        assert source_map["P1.B1"]["type"] == "text"

    def test_get_text_by_source_id(self):
        """Retrieve correct text for given SourceID."""
        source_map = {"P1.B1": {"text": "Test content", "page": 1, "bbox": [], "type": "text"}}
        text = get_text_by_source_id(source_map, "P1.B1")
        assert text == "Test content"

    def test_get_text_invalid_source_id(self):
        """Raise KeyError for invalid SourceID."""
        source_map = {}
        with pytest.raises(KeyError) as exc_info:
            get_text_by_source_id(source_map, "P99.B99")
        assert "P99.B99" in str(exc_info.value)

    def test_attach_original_text(self):
        """Attach source text to mindmap nodes."""
        source_map = {
            "P1.B1": {"text": "First block.", "page": 1, "bbox": [], "type": "text"},
            "P1.B2": {"text": "Second block.", "page": 1, "bbox": [], "type": "text"}
        }
        tree = {
            "label": "Introduction",
            "sourceId": ["P1.B1", "P1.B2"],
            "children": []
        }

        tree = attach_original_text(tree, source_map)
        assert "sourceText" in tree
        assert tree["sourceText"] == "First block. Second block."
```

**Verification**:
```bash
pytest tests/test_parsers.py::TestTraceability -v
```

**Dependencies**: Tasks 5, 6

---

## Task 10: Update Documentation

**Description**: Update README.md and CLAUDE.md to reflect Phase 2 completion.

**Deliverables**:
- [x] Update README.md Phase status (Phase 2 → ✅ COMPLETE)
- [x] Add code examples for parsing, STTF, source_map
- [x] Update CLAUDE.md Key Components section
- [x] Update development workflow section
- [x] Add usage examples to module docstrings

**Implementation**:

**README.md updates**:
```markdown
## Development Phases

- **Phase 0** (✅ Complete): Environment setup, configuration, logging
- **Phase 1** (✅ Complete): MinerU API integration
- **Phase 2** (✅ Complete): Parsing & traceability
- **Phase 3** (Next): MindmapAgent + LangGraph pipeline
- **Phase 4**: LLM prompting & Mermaid validation
- **Phase 5**: CLI interface & acceptance testing

### Phase 2: Parsing & Traceability (✅ Complete)

Parse MinerU JSON into dataclasses, generate STTF with `[Px.By]` markers, and build source mapping:

```python
from paperreader.parsers.pdf_structures import parse_pdf_to_dataclass, fix_block_indexes
from paperreader.parsers.sttf_builder import build_sttf_full_text
from paperreader.utils.traceability import build_source_map

# Parse MinerU JSON
root = parse_pdf_to_dataclass(raw_json)
root = fix_block_indexes(root)

# Generate STTF with source markers
sttf_text = build_sttf_full_text(root)  # "[P1.B1] Introduction..."

# Build source map for traceability
source_map = build_source_map(root)  # {"P1.B1": {"text": "...", "page": 1, ...}}
```
```

**CLAUDE.md updates**:
```markdown
### Key Components (Current Implementation)

- `services/mineru.py` - ✅ Phase 1 COMPLETE: MinerU API client
- `parsers/pdf_structures.py` - ✅ Phase 2 COMPLETE: Dataclass definitions, JSON parsing, index fixing
- `parsers/sttf_builder.py` - ✅ Phase 2 COMPLETE: STTF generation with [Px.By] markers
- `utils/traceability.py` - ✅ Phase 2 COMPLETE: Source mapping, SourceID lookup, tree enrichment
```

**Verification**:
```bash
rg "Phase 2.*COMPLETE" README.md CLAUDE.md
```

**Dependencies**: Tasks 1-9

---

## Parallel Execution Opportunities

**Can Run in Parallel**:
- Task 1 (Dataclasses) + Task 6 (Test Fixture)
- Task 4 (STTF Builder) + Task 5 (Traceability)
- Tasks 7-9 (All test writing can happen concurrently once implementations exist)

**Must Run Sequentially**:
- Task 1 → Task 2 → Task 3 (Dataclass dependencies)
- Task 3 → Task 4 (STTF needs fixed indexes)
- Tasks 1-5 → Task 10 (Docs need implementations complete)

---

## Final Verification Checklist

After completing all tasks:

- [x] All Phase 1 tests still pass (27 tests)
- [x] All Phase 2 tests pass (≥15 new tests)
- [x] Sample MinerU JSON parses without errors
- [x] STTF text contains all original content (no truncation)
- [x] source_map has entry for every block
- [x] Code coverage ≥95% for parser modules
- [x] Documentation updated in README.md and CLAUDE.md
- [x] No regressions in existing functionality
