"""Unit tests for output file writers."""
import json
from datetime import datetime
from pathlib import Path

import pytest

from paperreader.utils.output_writers import (
    atomic_write,
    validate_mindmap_node,
    write_json_mindmap,
    write_metadata,
    write_mermaid_file,
    write_source_map,
    write_validation_report,
)


def test_atomic_write_creates_file(tmp_path):
    """Test atomic_write creates file with content."""
    file_path = tmp_path / "test.txt"
    content = "test content"

    atomic_write(file_path, content)

    assert file_path.exists()
    assert file_path.read_text(encoding="utf-8") == content


def test_atomic_write_overwrites_existing(tmp_path):
    """Test atomic_write overwrites existing file."""
    file_path = tmp_path / "test.txt"
    file_path.write_text("old content")

    atomic_write(file_path, "new content")

    assert file_path.read_text(encoding="utf-8") == "new content"


def test_atomic_write_cleans_up_on_error(tmp_path):
    """Test atomic_write cleans up temp file on error."""
    # Use a path that will fail on rename (non-existent parent directory)
    file_path = tmp_path / "nonexistent" / "test.txt"
    temp_path = file_path.with_suffix(file_path.suffix + ".tmp")

    with pytest.raises(FileNotFoundError):
        atomic_write(file_path, "content")

    # Temp file should be cleaned up
    assert not temp_path.exists()


def test_write_mermaid_file_success(tmp_path):
    """Test write_mermaid_file creates file with valid content."""
    mindmap_mermaid = "mindmap\n  root((Paper))\n    Introduction\n    Methods"

    result = write_mermaid_file(tmp_path, mindmap_mermaid)

    assert result is True
    mermaid_file = tmp_path / "mindmap.mmd"
    assert mermaid_file.exists()
    assert mermaid_file.read_text(encoding="utf-8") == mindmap_mermaid


def test_write_mermaid_file_skips_none(tmp_path):
    """Test write_mermaid_file skips None input."""
    result = write_mermaid_file(tmp_path, None)

    assert result is False
    assert not (tmp_path / "mindmap.mmd").exists()


def test_write_mermaid_file_skips_empty(tmp_path):
    """Test write_mermaid_file skips empty string."""
    result = write_mermaid_file(tmp_path, "")

    assert result is False
    assert not (tmp_path / "mindmap.mmd").exists()


def test_validate_mindmap_node_valid():
    """Test validate_mindmap_node accepts valid structure."""
    node = {
        "label": "Test Node",
        "sourceId": ["P0.B1", "P0.B2"],
        "children": [
            {
                "label": "Child Node",
                "sourceId": ["P1.B1", "P1.B3"],
                "children": []
            }
        ]
    }

    errors = validate_mindmap_node(node)

    assert errors == []


def test_validate_mindmap_node_missing_label():
    """Test validate_mindmap_node detects missing label."""
    node = {
        "sourceId": ["P0.B1", "P0.B2"],
        "children": []
    }

    errors = validate_mindmap_node(node)

    assert len(errors) == 1
    assert "Missing required field 'label'" in errors[0]


def test_validate_mindmap_node_empty_label():
    """Test validate_mindmap_node detects empty label."""
    node = {
        "label": "   ",
        "sourceId": ["P0.B1", "P0.B2"],
        "children": []
    }

    errors = validate_mindmap_node(node)

    assert len(errors) == 1
    assert "'label' must be non-empty string" in errors[0]


def test_validate_mindmap_node_missing_sourceid():
    """Test validate_mindmap_node detects missing sourceId."""
    node = {
        "label": "Test Node",
        "children": []
    }

    errors = validate_mindmap_node(node)

    assert len(errors) == 1
    assert "Missing required field 'sourceId'" in errors[0]


def test_validate_mindmap_node_invalid_sourceid_type():
    """Test validate_mindmap_node detects invalid sourceId type."""
    node = {
        "label": "Test Node",
        "sourceId": "P0.B1",  # Should be list
        "children": []
    }

    errors = validate_mindmap_node(node)

    assert len(errors) == 1
    assert "'sourceId' must be a list" in errors[0]


def test_validate_mindmap_node_empty_sourceid():
    """Test validate_mindmap_node detects empty sourceId elements."""
    node = {
        "label": "Test Node",
        "sourceId": ["P0.B1", ""],
        "children": []
    }

    errors = validate_mindmap_node(node)

    assert len(errors) == 1
    assert "must match pattern" in errors[0]


def test_validate_mindmap_node_recursive_validation():
    """Test validate_mindmap_node validates children recursively."""
    node = {
        "label": "Root",
        "sourceId": ["P0.B1", "P0.B2"],
        "children": [
            {
                "label": "Child",
                "sourceId": ["P1.B1", "P1.B3"],
                "children": [
                    {
                        # Missing label in grandchild
                        "sourceId": ["P2.B1", "P2.B3"],
                        "children": []
                    }
                ]
            }
        ]
    }

    errors = validate_mindmap_node(node)

    assert len(errors) == 1
    assert "children[0]" in errors[0]
    assert "Missing required field 'label'" in errors[0]


def test_write_json_mindmap_success(tmp_path):
    """Test write_json_mindmap creates file with valid JSON."""
    mindmap_json = {
        "label": "Root",
        "sourceId": ["P0.B1", "P0.B2"],
        "children": []
    }

    result = write_json_mindmap(tmp_path, mindmap_json)

    assert result is True
    json_file = tmp_path / "mindmap.json"
    assert json_file.exists()

    # Verify JSON can be parsed
    loaded = json.loads(json_file.read_text(encoding="utf-8"))
    assert loaded["label"] == "Root"


def test_write_json_mindmap_skips_none(tmp_path):
    """Test write_json_mindmap skips None input."""
    result = write_json_mindmap(tmp_path, None)

    assert result is False
    assert not (tmp_path / "mindmap.json").exists()


def test_write_json_mindmap_rejects_invalid(tmp_path):
    """Test write_json_mindmap rejects invalid structure."""
    invalid_json = {
        "label": "Root",
        # Missing sourceId
        "children": []
    }

    with pytest.raises(ValueError, match="Invalid mindmap JSON structure"):
        write_json_mindmap(tmp_path, invalid_json)


def test_write_source_map_success(tmp_path):
    """Test write_source_map creates file with source map."""
    source_map = {
        "P0.B1": {
            "page": 0,
            "block": 1,
            "bbox": [100, 200, 300, 400]
        }
    }

    result = write_source_map(tmp_path, source_map)

    assert result is True
    source_file = tmp_path / "source_map.json"
    assert source_file.exists()

    loaded = json.loads(source_file.read_text(encoding="utf-8"))
    assert "P0.B1" in loaded


def test_write_source_map_skips_none(tmp_path):
    """Test write_source_map skips None input."""
    result = write_source_map(tmp_path, None)

    assert result is False
    assert not (tmp_path / "source_map.json").exists()


def test_write_metadata_success(tmp_path):
    """Test write_metadata creates file with metadata."""
    result = write_metadata(
        output_dir=tmp_path,
        pdf_source="https://example.com/paper.pdf",
        timestamp_start="2025-11-06T10:00:00Z",
        duration_seconds=45.67,
        model="gpt-4o-mini",
        llm_base_url="https://api.openai.com",
        node_count=15,
        success=True,
        task_id="abc123",
        batch_id="xyz789",
    )

    assert result is True
    metadata_file = tmp_path / "metadata.json"
    assert metadata_file.exists()

    loaded = json.loads(metadata_file.read_text(encoding="utf-8"))
    assert loaded["pdf_source"] == "https://example.com/paper.pdf"
    assert loaded["duration_seconds"] == 45.67
    assert loaded["model"] == "gpt-4o-mini"
    assert loaded["node_count"] == 15
    assert loaded["success"] is True
    assert loaded["task_id"] == "abc123"
    assert "timestamp_completed" in loaded


def test_write_metadata_with_error(tmp_path):
    """Test write_metadata handles failed runs."""
    result = write_metadata(
        output_dir=tmp_path,
        pdf_source="test.pdf",
        timestamp_start="2025-11-06T10:00:00Z",
        duration_seconds=10.0,
        model="gpt-4o-mini",
        llm_base_url="https://api.openai.com",
        node_count=0,
        success=False,
        error_summary="MinerU authentication failed",
    )

    assert result is True
    loaded = json.loads((tmp_path / "metadata.json").read_text())
    assert loaded["success"] is False
    assert loaded["error_summary"] == "MinerU authentication failed"


def test_write_validation_report_success(tmp_path):
    """Test write_validation_report creates file with error details."""
    validation_report = {
        "error_type": "MinerUAuthError",
        "message": "Invalid API token",
        "timestamp": "2025-11-06T10:30:45Z",
        "task_id": "abc123",
        "step_failed": "pdf_parsing",
    }

    result = write_validation_report(tmp_path, validation_report)

    assert result is True
    report_file = tmp_path / "validation_report.json"
    assert report_file.exists()

    loaded = json.loads(report_file.read_text(encoding="utf-8"))
    assert loaded["error_type"] == "MinerUAuthError"


def test_write_validation_report_skips_none(tmp_path):
    """Test write_validation_report skips None input."""
    result = write_validation_report(tmp_path, None)

    assert result is False
    assert not (tmp_path / "validation_report.json").exists()
