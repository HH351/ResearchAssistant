"""Unit tests for mindmap parser."""
import pytest
from paperreader.parsers.mindmap_parser import (
    MermaidParsingError,
    MindmapNode,
    parse_mermaid_to_tree,
    validate_source_ids,
    enrich_with_source_text,
    _dict_to_node,
    _calculate_max_depth
)


@pytest.fixture
def valid_mindmap():
    """Valid Mermaid mindmap with SourceIDs."""
    return """mindmap
Root [P0.B1]
  Child 1 [P1.B1]
    Grandchild 1 [P1.B2]
    Grandchild 2 [P1.B3]
  Child 2 [P2.B1, P2.B2]
    Grandchild 3 [P2.B3]"""


@pytest.fixture
def mindmap_no_sourceids():
    """Valid Mermaid mindmap without SourceIDs."""
    return """mindmap
Root
  Child 1
    Grandchild 1
  Child 2"""


@pytest.fixture
def minimal_mindmap():
    """Minimal valid mindmap (root + 1 child)."""
    return """mindmap
Root
  Child"""


@pytest.fixture
def sample_source_map():
    """Sample source map for testing."""
    return {
        "P0.B1": {"text": "Root content from source"},
        "P1.B1": {"text": "Child 1 content"},
        "P1.B2": {"text": "Grandchild 1 content"},
        "P1.B3": {"text": "Grandchild 2 content"},
        "P2.B1": {"text": "Child 2 content part 1"},
        "P2.B2": {"text": "Child 2 content part 2"},
        "P2.B3": {"text": "Grandchild 3 content"}
    }


class TestMermaidParsingError:
    """Test MermaidParsingError exception class."""

    def test_error_message_only(self):
        """Test error with message only."""
        error = MermaidParsingError("Test error")
        assert error.message == "Test error"
        assert error.line_number is None
        assert str(error) == "Test error"

    def test_error_with_line_number(self):
        """Test error with line number."""
        error = MermaidParsingError("Test error", line_number=5)
        assert error.message == "Test error"
        assert error.line_number == 5
        assert "Line 5" in str(error)

    def test_format_message(self):
        """Test error message formatting."""
        error = MermaidParsingError("Parse failed", line_number=3)
        formatted = error.format_message()
        assert "Parse failed" in formatted
        assert "Line 3" in formatted
        assert " | " in formatted


class TestMindmapNode:
    """Test MindmapNode dataclass."""

    def test_node_initialization(self):
        """Test node initialization with all fields."""
        node = MindmapNode(
            label="Test Node",
            sourceId=["P1.B1", "P1.B2"],
            depth=2,
            sourceText="Original text"
        )
        assert node.label == "Test Node"
        assert node.sourceId == ["P1.B1", "P1.B2"]
        assert node.depth == 2
        assert node.sourceText == "Original text"
        assert node.children == []

    def test_node_defaults(self):
        """Test node initialization with defaults."""
        node = MindmapNode(label="Root")
        assert node.label == "Root"
        assert node.sourceId == []
        assert node.children == []
        assert node.depth == 0
        assert node.sourceText is None

    def test_node_with_children(self):
        """Test node with child nodes."""
        child1 = MindmapNode(label="Child 1", depth=1)
        child2 = MindmapNode(label="Child 2", depth=1)
        root = MindmapNode(label="Root", children=[child1, child2])

        assert len(root.children) == 2
        assert root.children[0].label == "Child 1"
        assert root.children[1].label == "Child 2"

    def test_to_dict_conversion(self):
        """Test conversion to dictionary."""
        child = MindmapNode(label="Child", sourceId=["P1.B1"], depth=1)
        root = MindmapNode(
            label="Root",
            sourceId=["P0.B1"],
            children=[child],
            depth=0
        )

        result = root.to_dict()
        assert isinstance(result, dict)
        assert result["label"] == "Root"
        assert result["sourceId"] == ["P0.B1"]
        assert result["depth"] == 0
        assert len(result["children"]) == 1
        assert result["children"][0]["label"] == "Child"


class TestParseMermaidToTree:
    """Test parse_mermaid_to_tree function."""

    def test_parse_valid_mindmap(self, valid_mindmap):
        """Test parsing valid mindmap with SourceIDs."""
        tree = parse_mermaid_to_tree(valid_mindmap)

        assert tree.label == "Root"
        assert tree.sourceId == ["P0.B1"]
        assert tree.depth == 0
        assert len(tree.children) == 2

        # Check first child
        child1 = tree.children[0]
        assert child1.label == "Child 1"
        assert child1.sourceId == ["P1.B1"]
        assert child1.depth == 1
        assert len(child1.children) == 2

        # Check grandchildren
        grandchild1 = child1.children[0]
        assert grandchild1.label == "Grandchild 1"
        assert grandchild1.sourceId == ["P1.B2"]
        assert grandchild1.depth == 2

    def test_parse_mindmap_no_sourceids(self, mindmap_no_sourceids):
        """Test parsing mindmap without SourceIDs."""
        tree = parse_mermaid_to_tree(mindmap_no_sourceids)

        assert tree.label == "Root"
        assert tree.sourceId == []
        assert len(tree.children) == 2

        child1 = tree.children[0]
        assert child1.label == "Child 1"
        assert child1.sourceId == []

    def test_parse_minimal_mindmap(self, minimal_mindmap):
        """Test parsing minimal valid mindmap."""
        tree = parse_mermaid_to_tree(minimal_mindmap)

        assert tree.label == "Root"
        assert tree.depth == 0
        assert len(tree.children) == 1
        assert tree.children[0].label == "Child"
        assert tree.children[0].depth == 1

    def test_parse_empty_text(self):
        """Test parsing fails with empty text."""
        with pytest.raises(MermaidParsingError, match="cannot be empty"):
            parse_mermaid_to_tree("")

    def test_parse_whitespace_only(self):
        """Test parsing fails with whitespace-only text."""
        with pytest.raises(MermaidParsingError, match="cannot be empty"):
            parse_mermaid_to_tree("   \n  \n  ")

    def test_parse_no_content(self):
        """Test parsing fails with only mindmap keyword."""
        text = "mindmap"
        with pytest.raises(MermaidParsingError, match="No content found"):
            parse_mermaid_to_tree(text)

    def test_parse_multiple_roots(self):
        """Test parsing fails with multiple root nodes."""
        text = """mindmap
Root 1
Root 2"""
        with pytest.raises(MermaidParsingError, match="Multiple root nodes"):
            parse_mermaid_to_tree(text)

    def test_parse_skipped_depth_allowed(self):
        """Test parser allows skipped depth (assumes pre-validation).

        Note: MermaidValidator should catch skipped indentation levels.
        The parser itself allows it for flexibility.
        """
        text = """mindmap
Root
    Skipped Depth Child"""  # Depth 2 without depth 1

        tree = parse_mermaid_to_tree(text)
        # Parser creates the tree structure even with skipped depth
        assert tree.label == "Root"
        assert tree.depth == 0
        assert len(tree.children) == 1
        assert tree.children[0].label == "Skipped Depth Child"
        assert tree.children[0].depth == 2  # Depth 2 child directly under root

    def test_parse_with_empty_lines(self):
        """Test parsing ignores empty lines."""
        text = """mindmap
Root

  Child 1

    Grandchild

  Child 2"""
        tree = parse_mermaid_to_tree(text)

        assert tree.label == "Root"
        assert len(tree.children) == 2
        assert tree.children[0].children[0].label == "Grandchild"

    def test_parse_complex_hierarchy(self):
        """Test parsing complex multi-level hierarchy."""
        text = """mindmap
Root [P0.B1]
  Level 1A [P1.B1]
    Level 2A [P1.B2]
      Level 3A [P1.B3]
    Level 2B [P1.B4]
  Level 1B [P2.B1]
    Level 2C [P2.B2]"""

        tree = parse_mermaid_to_tree(text)
        assert tree.label == "Root"
        assert len(tree.children) == 2

        # Verify depth-first traversal
        level1a = tree.children[0]
        assert level1a.label == "Level 1A"
        assert level1a.depth == 1
        assert len(level1a.children) == 2

        level2a = level1a.children[0]
        assert level2a.label == "Level 2A"
        assert level2a.depth == 2
        assert len(level2a.children) == 1

        level3a = level2a.children[0]
        assert level3a.label == "Level 3A"
        assert level3a.depth == 3

    def test_parse_multiple_sourceids(self):
        """Test parsing nodes with multiple SourceIDs."""
        text = """mindmap
Root [P0.B1, P0.B2, P0.B3]
  Child [P1.B1, P1.B2]"""

        tree = parse_mermaid_to_tree(text)
        assert tree.sourceId == ["P0.B1", "P0.B2", "P0.B3"]
        assert tree.children[0].sourceId == ["P1.B1", "P1.B2"]

    def test_parse_special_characters_in_labels(self):
        """Test parsing labels with special characters."""
        text = """mindmap
Root: Introduction & Overview [P0.B1]
  Topic (2024) [P1.B1]
    Sub-topic #1 [P1.B2]"""

        tree = parse_mermaid_to_tree(text)
        assert tree.label == "Root: Introduction & Overview"
        assert tree.children[0].label == "Topic (2024)"
        assert tree.children[0].children[0].label == "Sub-topic #1"

    def test_parse_mixed_sourceids(self):
        """Test parsing mix of nodes with and without SourceIDs."""
        text = """mindmap
Root [P0.B1]
  Child 1
    Grandchild with ID [P1.B1]
  Child 2 [P2.B1]
    Grandchild without ID"""

        tree = parse_mermaid_to_tree(text)
        assert tree.sourceId == ["P0.B1"]
        assert tree.children[0].sourceId == []
        assert tree.children[0].children[0].sourceId == ["P1.B1"]
        assert tree.children[1].sourceId == ["P2.B1"]
        assert tree.children[1].children[0].sourceId == []


class TestValidateSourceIds:
    """Test validate_source_ids function."""

    def test_all_ids_valid(self, sample_source_map):
        """Test validation passes when all IDs exist."""
        tree = MindmapNode(
            label="Root",
            sourceId=["P0.B1"],
            children=[
                MindmapNode(label="Child", sourceId=["P1.B1"])
            ]
        )

        missing = validate_source_ids(tree, sample_source_map)
        assert missing == []

    def test_missing_ids_detected(self, sample_source_map):
        """Test validation detects missing IDs."""
        tree = MindmapNode(
            label="Root",
            sourceId=["P0.B1", "P0.B99"],  # P0.B99 missing
            children=[
                MindmapNode(label="Child", sourceId=["P99.B99"])  # Missing
            ]
        )

        missing = validate_source_ids(tree, sample_source_map)
        assert len(missing) == 2
        assert "P0.B99" in missing
        assert "P99.B99" in missing

    def test_empty_source_ids(self, sample_source_map):
        """Test validation with nodes having no SourceIDs."""
        tree = MindmapNode(
            label="Root",
            sourceId=[],
            children=[
                MindmapNode(label="Child", sourceId=[])
            ]
        )

        missing = validate_source_ids(tree, sample_source_map)
        assert missing == []

    def test_recursive_validation(self, sample_source_map):
        """Test validation checks all nodes recursively."""
        tree = MindmapNode(
            label="Root",
            sourceId=["P0.B1"],
            children=[
                MindmapNode(
                    label="Child",
                    sourceId=["P1.B1"],
                    children=[
                        MindmapNode(label="Grandchild", sourceId=["P99.B99"])
                    ]
                )
            ]
        )

        missing = validate_source_ids(tree, sample_source_map)
        assert len(missing) == 1
        assert "P99.B99" in missing


class TestEnrichWithSourceText:
    """Test enrich_with_source_text function."""

    def test_enrich_single_node(self, sample_source_map):
        """Test enriching single node with source text."""
        tree = MindmapNode(label="Root", sourceId=["P0.B1"])

        enriched = enrich_with_source_text(tree, sample_source_map)
        assert enriched.sourceText == "Root content from source"

    def test_enrich_multiple_sourceids(self, sample_source_map):
        """Test enriching node with multiple SourceIDs."""
        tree = MindmapNode(label="Child", sourceId=["P2.B1", "P2.B2"])

        enriched = enrich_with_source_text(tree, sample_source_map)
        assert "Child 2 content part 1" in enriched.sourceText
        assert "Child 2 content part 2" in enriched.sourceText

    def test_enrich_no_sourceids(self, sample_source_map):
        """Test enriching node without SourceIDs."""
        tree = MindmapNode(label="Root", sourceId=[])

        enriched = enrich_with_source_text(tree, sample_source_map)
        assert enriched.sourceText is None or enriched.sourceText == ""

    def test_enrich_recursive(self, sample_source_map):
        """Test enrichment applies recursively to all nodes."""
        tree = MindmapNode(
            label="Root",
            sourceId=["P0.B1"],
            children=[
                MindmapNode(label="Child", sourceId=["P1.B1"])
            ]
        )

        enriched = enrich_with_source_text(tree, sample_source_map)
        assert enriched.sourceText == "Root content from source"
        assert enriched.children[0].sourceText == "Child 1 content"


class TestDictToNode:
    """Test _dict_to_node function."""

    def test_dict_to_node_simple(self):
        """Test converting simple dict to node."""
        data = {
            "label": "Test",
            "sourceId": ["P1.B1"],
            "depth": 1,
            "children": []
        }

        node = _dict_to_node(data)
        assert isinstance(node, MindmapNode)
        assert node.label == "Test"
        assert node.sourceId == ["P1.B1"]
        assert node.depth == 1
        assert node.children == []

    def test_dict_to_node_with_children(self):
        """Test converting dict with nested children."""
        data = {
            "label": "Root",
            "sourceId": ["P0.B1"],
            "depth": 0,
            "children": [
                {
                    "label": "Child",
                    "sourceId": ["P1.B1"],
                    "depth": 1,
                    "children": []
                }
            ]
        }

        node = _dict_to_node(data)
        assert node.label == "Root"
        assert len(node.children) == 1
        assert node.children[0].label == "Child"
        assert isinstance(node.children[0], MindmapNode)

    def test_dict_to_node_with_source_text(self):
        """Test converting dict with sourceText field."""
        data = {
            "label": "Test",
            "sourceId": ["P1.B1"],
            "depth": 1,
            "children": [],
            "sourceText": "Original text content"
        }

        node = _dict_to_node(data)
        assert node.sourceText == "Original text content"


class TestCalculateMaxDepth:
    """Test _calculate_max_depth function."""

    def test_depth_single_node(self):
        """Test depth calculation for single node."""
        node = MindmapNode(label="Root", depth=0)
        assert _calculate_max_depth(node) == 0

    def test_depth_two_levels(self):
        """Test depth calculation for two levels."""
        root = MindmapNode(
            label="Root",
            depth=0,
            children=[
                MindmapNode(label="Child", depth=1)
            ]
        )
        assert _calculate_max_depth(root) == 1

    def test_depth_complex_tree(self):
        """Test depth calculation for complex tree."""
        root = MindmapNode(
            label="Root",
            depth=0,
            children=[
                MindmapNode(
                    label="Child 1",
                    depth=1,
                    children=[
                        MindmapNode(label="Grandchild", depth=2)
                    ]
                ),
                MindmapNode(label="Child 2", depth=1)
            ]
        )
        assert _calculate_max_depth(root) == 2

    def test_depth_unbalanced_tree(self):
        """Test depth calculation for unbalanced tree."""
        root = MindmapNode(
            label="Root",
            depth=0,
            children=[
                MindmapNode(
                    label="Branch 1",
                    depth=1,
                    children=[
                        MindmapNode(
                            label="Level 2",
                            depth=2,
                            children=[
                                MindmapNode(label="Level 3", depth=3)
                            ]
                        )
                    ]
                ),
                MindmapNode(label="Branch 2", depth=1)
            ]
        )
        assert _calculate_max_depth(root) == 3
