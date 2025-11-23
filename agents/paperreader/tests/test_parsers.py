"""Unit tests for parsers module."""
import json
import pytest
from pathlib import Path
from paperreader.parsers.pdf_structures import (
    Root, parse_pdf_to_dataclass, fix_block_indexes,
    MinerUParsingError, Para_blocksType, Pdf_infoType, LinesType, SpansType
)
from paperreader.parsers.sttf_builder import (
    build_sttf_full_text, _extract_text_from_lines, _format_block_content
)
from paperreader.utils.traceability import (
    build_source_map, get_text_by_source_id, attach_original_text
)


@pytest.fixture
def sample_mineru_json():
    """Load sample MinerU JSON fixture."""
    fixture_path = Path(__file__).parent / "fixtures" / "sample_mineru.json"
    with open(fixture_path) as f:
        return json.load(f)


@pytest.fixture
def sample_mineru_root(sample_mineru_json):
    """Parse and fix indexes for sample MinerU JSON."""
    root = parse_pdf_to_dataclass(sample_mineru_json)
    return fix_block_indexes(root)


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
        assert "Missing required field" in str(exc_info.value) or "Failed to parse" in str(exc_info.value)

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

    def test_fix_block_indexes_empty_page(self):
        """Handle pages with no blocks."""
        root = Root(pdf_info=[
            Pdf_infoType(page_idx=0, para_blocks=[], page_size=[], preproc_blocks=[], discarded_blocks=[])
        ], _backend="", _version_name="")

        root = fix_block_indexes(root)  # Should not crash
        assert len(root.pdf_info[0].para_blocks) == 0

    def test_parse_sample_fixture(self, sample_mineru_json):
        """Parse real sample fixture successfully."""
        root = parse_pdf_to_dataclass(sample_mineru_json)
        assert isinstance(root, Root)
        assert len(root.pdf_info) == 3
        assert root._backend == "pipeline"
        assert root._version_name == "v1.0.0"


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

    def test_build_sttf_table_placeholder(self):
        """Table blocks generate <table> placeholder."""
        root = Root(pdf_info=[
            Pdf_infoType(
                page_idx=0,
                para_blocks=[
                    Para_blocksType(type="table", bbox=[], lines=[], index=1)
                ],
                page_size=[], preproc_blocks=[], discarded_blocks=[]
            )
        ], _backend="", _version_name="")

        sttf = build_sttf_full_text(root)
        assert "[P1.B1] <table>" in sttf

    def test_build_sttf_equation_placeholder(self):
        """Equation blocks generate <equation> placeholder."""
        root = Root(pdf_info=[
            Pdf_infoType(
                page_idx=0,
                para_blocks=[
                    Para_blocksType(type="interline_equation", bbox=[], lines=[], index=1)
                ],
                page_size=[], preproc_blocks=[], discarded_blocks=[]
            )
        ], _backend="", _version_name="")

        sttf = build_sttf_full_text(root)
        assert "[P1.B1] <equation>" in sttf

    def test_build_sttf_multi_span_line(self):
        """Lines with multiple spans are concatenated."""
        root = Root(pdf_info=[
            Pdf_infoType(
                page_idx=0,
                para_blocks=[
                    Para_blocksType(
                        type="text",
                        bbox=[],
                        lines=[
                            LinesType(bbox=[], spans=[
                                SpansType(bbox=[], score=0.99, content="First", type="text"),
                                SpansType(bbox=[], score=0.98, content="Second", type="text")
                            ], index=0)
                        ],
                        index=1
                    )
                ],
                page_size=[], preproc_blocks=[], discarded_blocks=[]
            )
        ], _backend="", _version_name="")

        sttf = build_sttf_full_text(root)
        assert "[P1.B1] First Second" in sttf

    def test_build_sttf_complete(self, sample_mineru_root):
        """Complete STTF with sample fixture."""
        sttf = build_sttf_full_text(sample_mineru_root)

        # Check that STTF is not empty
        assert len(sttf) > 0

        # Check for expected markers from fixture
        assert "[P1.B1]" in sttf  # Page 1, Block 1
        assert "[P2.B1]" in sttf  # Page 2, Block 1
        assert "[P3.B1]" in sttf  # Page 3, Block 1

        # Check for block type representations
        assert "Introduction to Neural Networks" in sttf
        assert "<image>" in sttf
        assert "<table>" in sttf

    def test_build_sttf_empty_spans(self):
        """Empty spans are skipped."""
        root = Root(pdf_info=[
            Pdf_infoType(
                page_idx=0,
                para_blocks=[
                    Para_blocksType(
                        type="text",
                        bbox=[],
                        lines=[
                            LinesType(bbox=[], spans=[
                                SpansType(bbox=[], score=0.99, content="", type="text"),
                                SpansType(bbox=[], score=0.98, content="  ", type="text"),
                                SpansType(bbox=[], score=0.97, content="Valid", type="text")
                            ], index=0)
                        ],
                        index=1
                    )
                ],
                page_size=[], preproc_blocks=[], discarded_blocks=[]
            )
        ], _backend="", _version_name="")

        sttf = build_sttf_full_text(root)
        assert "[P1.B1] Valid" in sttf

    def test_extract_text_from_lines(self):
        """Test text extraction helper function."""
        lines = [
            LinesType(bbox=[], spans=[
                SpansType(bbox=[], score=0.99, content="Line one", type="text")
            ], index=0),
            LinesType(bbox=[], spans=[
                SpansType(bbox=[], score=0.98, content="Line two", type="text")
            ], index=1)
        ]

        text = _extract_text_from_lines(lines)
        assert text == "Line one Line two"

    def test_format_block_content(self):
        """Test block content formatting for different types."""
        text_block = Para_blocksType(
            type="text",
            bbox=[],
            lines=[LinesType(bbox=[], spans=[
                SpansType(bbox=[], score=0.99, content="Text", type="text")
            ], index=0)],
            index=1
        )
        assert _format_block_content(text_block) == "Text"

        image_block = Para_blocksType(type="image", bbox=[], lines=[], index=1)
        assert _format_block_content(image_block) == "<image>"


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
        assert source_map["P1.B1"]["bbox"] == [100, 100, 500, 150]

    def test_build_source_map_complete(self, sample_mineru_root):
        """source_map contains all blocks from fixture."""
        source_map = build_source_map(sample_mineru_root)

        # Should have 7 blocks total (3+4+1 from fixture after fixing indexes)
        assert len(source_map) == 7

        # Check specific entries
        assert "P1.B1" in source_map
        assert "P2.B1" in source_map
        assert "P3.B1" in source_map

    def test_build_source_map_page_numbering(self):
        """Page numbers are 1-indexed in source_map."""
        root = Root(pdf_info=[
            Pdf_infoType(
                page_idx=0,  # 0-indexed in dataclass
                para_blocks=[
                    Para_blocksType(type="text", bbox=[], lines=[], index=1)
                ],
                page_size=[], preproc_blocks=[], discarded_blocks=[]
            )
        ], _backend="", _version_name="")

        source_map = build_source_map(root)
        assert source_map["P1.B1"]["page"] == 1  # 1-indexed in source_map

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

    def test_attach_original_text_single_node(self):
        """Attach source text to single mindmap node."""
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

    def test_attach_original_text_recursive(self):
        """Recursively attach source text to tree."""
        source_map = {
            "P1.B1": {"text": "Parent text.", "page": 1, "bbox": [], "type": "text"},
            "P1.B2": {"text": "Child text.", "page": 1, "bbox": [], "type": "text"}
        }
        tree = {
            "label": "Root",
            "sourceId": ["P1.B1"],
            "children": [
                {
                    "label": "Child",
                    "sourceId": ["P1.B2"],
                    "children": []
                }
            ]
        }

        tree = attach_original_text(tree, source_map)
        assert tree["sourceText"] == "Parent text."
        assert tree["children"][0]["sourceText"] == "Child text."

    def test_attach_original_text_list_of_nodes(self):
        """Handle list of nodes at root level."""
        source_map = {
            "P1.B1": {"text": "First.", "page": 1, "bbox": [], "type": "text"},
            "P1.B2": {"text": "Second.", "page": 1, "bbox": [], "type": "text"}
        }
        tree_list = [
            {"label": "Node1", "sourceId": ["P1.B1"], "children": []},
            {"label": "Node2", "sourceId": ["P1.B2"], "children": []}
        ]

        result = attach_original_text(tree_list, source_map)
        assert result[0]["sourceText"] == "First."
        assert result[1]["sourceText"] == "Second."

    def test_attach_original_text_missing_source_id(self):
        """Handle missing SourceID gracefully."""
        source_map = {"P1.B1": {"text": "Exists.", "page": 1, "bbox": [], "type": "text"}}
        tree = {
            "label": "Node",
            "sourceId": ["P1.B1", "P99.B99"],  # P99.B99 doesn't exist
            "children": []
        }

        tree = attach_original_text(tree, source_map)
        assert "sourceText" in tree
        assert "Exists." in tree["sourceText"]
        assert "[Source not found]" in tree["sourceText"]

    def test_attach_original_text_no_source_id(self):
        """Nodes without sourceId are not modified."""
        source_map = {}
        tree = {"label": "Node", "children": []}

        tree = attach_original_text(tree, source_map)
        assert "sourceText" not in tree
