"""Unit tests for sourceId span expansion functionality."""
import pytest
from unittest.mock import Mock

from paperreader.agents.mindmap_agent import MindmapAgent


@pytest.fixture
def mock_agent():
    """Create MindmapAgent with mocked dependencies."""
    return MindmapAgent(
        mineru_client=Mock(),
        parse_fn=Mock(),
        fix_indexes_fn=Mock(),
        build_sttf_fn=Mock(),
        build_sourcemap_fn=Mock(),
    )


@pytest.fixture
def sample_source_map():
    """Create sample source_map for testing."""
    return {
        "P1.B1": {"text": "Title", "page": 1, "block": 1},
        "P1.B2": {"text": "Author", "page": 1, "block": 2},
        "P1.B3": {"text": "Abstract", "page": 1, "block": 3},
        "P1.B4": {"text": "Introduction", "page": 1, "block": 4},
        "P1.B5": {"text": "Methods", "page": 1, "block": 5},
        "P2.B1": {"text": "Results", "page": 2, "block": 1},
        "P2.B2": {"text": "Discussion", "page": 2, "block": 2},
        "P2.B5": {"text": "References", "page": 2, "block": 5},
    }


def test_expand_source_id_span_same_page(mock_agent, sample_source_map):
    """Test expansion within same page."""
    result = mock_agent._expand_source_id_span(
        start_marker="P1.B2",
        end_marker="P1.B4",
        source_map=sample_source_map
    )

    assert result == ["P1.B2", "P1.B3", "P1.B4"]


def test_expand_source_id_span_cross_page(mock_agent, sample_source_map):
    """Test expansion across multiple pages."""
    result = mock_agent._expand_source_id_span(
        start_marker="P1.B4",
        end_marker="P2.B2",
        source_map=sample_source_map
    )

    # Should include P1.B4, P1.B5, P2.B1, P2.B2
    # (P2.B3, P2.B4 don't exist in source_map, so excluded)
    assert result == ["P1.B4", "P1.B5", "P2.B1", "P2.B2"]


def test_expand_source_id_span_single_marker(mock_agent, sample_source_map):
    """Test expansion when start equals end."""
    result = mock_agent._expand_source_id_span(
        start_marker="P1.B3",
        end_marker="P1.B3",
        source_map=sample_source_map
    )

    assert result == ["P1.B3"]


def test_expand_source_id_span_missing_markers(mock_agent):
    """Test expansion with sparse markers (gaps in sequence)."""
    sparse_map = {
        "P1.B1": {"text": "A"},
        "P1.B5": {"text": "B"},  # Gap: B2, B3, B4 missing
        "P1.B10": {"text": "C"},
    }

    result = mock_agent._expand_source_id_span(
        start_marker="P1.B1",
        end_marker="P1.B10",
        source_map=sparse_map
    )

    # Only existing markers should be included
    assert result == ["P1.B1", "P1.B5", "P1.B10"]


def test_expand_source_id_span_invalid_markers(mock_agent, sample_source_map):
    """Test expansion with invalid marker format."""
    result = mock_agent._expand_source_id_span(
        start_marker="invalid",
        end_marker="P1.B3",
        source_map=sample_source_map
    )

    assert result == []


def test_expand_source_id_span_empty_source_map(mock_agent):
    """Test expansion with empty source_map."""
    result = mock_agent._expand_source_id_span(
        start_marker="P1.B1",
        end_marker="P1.B5",
        source_map={}
    )

    assert result == []


def test_expand_source_id_span_deduplicated(mock_agent):
    """Test that expansion returns deduplicated results."""
    # Even if called multiple times, should return same ordered list
    source_map = {
        "P1.B1": {"text": "A"},
        "P1.B2": {"text": "B"},
        "P1.B3": {"text": "C"},
    }

    result1 = mock_agent._expand_source_id_span("P1.B1", "P1.B3", source_map)
    result2 = mock_agent._expand_source_id_span("P1.B1", "P1.B3", source_map)

    assert result1 == result2
    assert len(result1) == len(set(result1))  # No duplicates


def test_enrich_adds_source_markers_field(mock_agent):
    """Test that enrichment adds sourceMarkers field."""
    mindmap_json = {
        "title": "Paper Title",
        "source_id": ["P1.B1", "P1.B3"],
        "children": []
    }

    source_map = {
        "P1.B1": {"text": "Title", "page": 1},
        "P1.B2": {"text": "Author", "page": 1},
        "P1.B3": {"text": "Abstract", "page": 1},
    }

    enriched = mock_agent._enrich_mindmap_json(mindmap_json, source_map)

    # Check required fields
    assert "label" in enriched
    assert "sourceId" in enriched
    assert "sourceMarkers" in enriched
    assert "sourceText" in enriched
    assert "level" in enriched
    assert "children" in enriched

    # Verify sourceMarkers expansion
    assert enriched["sourceMarkers"] == ["P1.B1", "P1.B2", "P1.B3"]

    # Verify other fields
    assert enriched["label"] == "Paper Title"
    assert enriched["sourceId"] == ["P1.B1", "P1.B3"]
    assert enriched["level"] == 0


def test_enrich_recursive_source_markers(mock_agent):
    """Test that enrichment adds sourceMarkers recursively to children."""
    mindmap_json = {
        "title": "Root",
        "source_id": ["P1.B1", "P1.B5"],
        "children": [
            {
                "title": "Child",
                "source_id": ["P1.B2", "P1.B4"],
                "children": []
            }
        ]
    }

    source_map = {
        "P1.B1": {"text": "A", "page": 1},
        "P1.B2": {"text": "B", "page": 1},
        "P1.B3": {"text": "C", "page": 1},
        "P1.B4": {"text": "D", "page": 1},
        "P1.B5": {"text": "E", "page": 1},
    }

    enriched = mock_agent._enrich_mindmap_json(mindmap_json, source_map)

    # Check root
    assert enriched["sourceMarkers"] == ["P1.B1", "P1.B2", "P1.B3", "P1.B4", "P1.B5"]

    # Check child
    assert len(enriched["children"]) == 1
    child = enriched["children"][0]
    assert child["sourceMarkers"] == ["P1.B2", "P1.B3", "P1.B4"]
