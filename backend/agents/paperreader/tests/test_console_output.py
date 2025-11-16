"""Unit tests for console output formatters."""
from pathlib import Path

import pytest

from paperreader.utils.console_output import (
    count_mindmap_nodes,
    format_error_output,
    format_success_output,
)


def test_format_success_output_basic():
    """Test format_success_output with basic input."""
    title = "Attention Is All You Need"
    node_count = 15
    output_dir = Path("/tmp/artifacts/2025-11-06_10-30-45")
    files_written = {
        "mindmap.mmd": True,
        "mindmap.json": True,
        "source_map.json": True,
        "metadata.json": True,
    }

    output = format_success_output(title, node_count, output_dir, files_written)

    assert "✅ PDF processing complete" in output
    assert "Paper: Attention Is All You Need" in output
    assert "Nodes: 15" in output
    assert "mindmap.mmd" in output
    assert "mindmap.json" in output
    assert "source_map.json" in output
    assert "metadata.json" in output


def test_format_success_output_with_icons():
    """Test format_success_output includes file icons."""
    output = format_success_output(
        title="Test Paper",
        node_count=5,
        output_dir=Path("/tmp/output"),
        files_written={
            "mindmap.mmd": True,
            "mindmap.json": True,
        },
    )

    assert "📄" in output  # Mermaid file icon
    assert "📊" in output  # JSON file icon


def test_format_success_output_skips_false_files():
    """Test format_success_output skips files not written."""
    output = format_success_output(
        title="Test Paper",
        node_count=5,
        output_dir=Path("/tmp/output"),
        files_written={
            "mindmap.mmd": True,
            "mindmap.json": False,  # Not written
            "metadata.json": True,
        },
    )

    assert "mindmap.mmd" in output
    assert "mindmap.json" not in output  # Should be skipped
    assert "metadata.json" in output


def test_format_success_output_empty_files():
    """Test format_success_output with no files written."""
    output = format_success_output(
        title="Test Paper",
        node_count=0,
        output_dir=Path("/tmp/output"),
        files_written={},
    )

    assert "✅ PDF processing complete" in output
    assert "Nodes: 0" in output
    assert "Output files:" in output


def test_format_error_output_basic():
    """Test format_error_output with basic error message."""
    output = format_error_output("MinerU authentication failed")

    assert "❌ Error: MinerU authentication failed" in output


def test_format_error_output_with_diagnostic():
    """Test format_error_output includes diagnostic information."""
    diagnostic = {
        "task_id": "abc123",
        "timestamp": "2025-11-06T10:30:45Z",
        "step_failed": "pdf_parsing",
    }

    output = format_error_output(
        "MinerU authentication failed",
        diagnostic_info=diagnostic,
    )

    assert "Diagnostic information:" in output
    assert "task_id: abc123" in output
    assert "timestamp: 2025-11-06T10:30:45Z" in output
    assert "step_failed: pdf_parsing" in output


def test_format_error_output_with_troubleshooting():
    """Test format_error_output includes troubleshooting steps."""
    steps = [
        "Check your MINERU_TOKEN in .env file",
        "Verify token at https://mineru.net/settings",
    ]

    output = format_error_output(
        "MinerU authentication failed",
        troubleshooting=steps,
    )

    assert "Troubleshooting steps:" in output
    assert "1. Check your MINERU_TOKEN in .env file" in output
    assert "2. Verify token at https://mineru.net/settings" in output


def test_format_error_output_with_validation_report():
    """Test format_error_output includes validation report link."""
    output_dir = Path("/tmp/artifacts/2025-11-06_10-30-45")
    # Create fake validation report
    validation_report = output_dir / "validation_report.json"
    validation_report.parent.mkdir(parents=True, exist_ok=True)
    validation_report.write_text("{}")

    try:
        output = format_error_output(
            "Pipeline failed",
            output_dir=output_dir,
        )

        assert "For detailed error information:" in output
        assert "validation_report.json" in output
        assert "⚠️" in output
    finally:
        # Clean up
        validation_report.unlink()
        validation_report.parent.rmdir()


def test_format_error_output_without_validation_report():
    """Test format_error_output when validation report doesn't exist."""
    output_dir = Path("/tmp/nonexistent")

    output = format_error_output(
        "Pipeline failed",
        output_dir=output_dir,
    )

    # Should not mention validation report
    assert "validation_report.json" not in output


def test_format_error_output_complete():
    """Test format_error_output with all parameters."""
    diagnostic = {"task_id": "abc123"}
    steps = ["Step 1", "Step 2"]

    output = format_error_output(
        error_message="Test error",
        diagnostic_info=diagnostic,
        troubleshooting=steps,
    )

    assert "❌ Error: Test error" in output
    assert "Diagnostic information:" in output
    assert "Troubleshooting steps:" in output


def test_count_mindmap_nodes_none():
    """Test count_mindmap_nodes returns 0 for None."""
    assert count_mindmap_nodes(None) == 0


def test_count_mindmap_nodes_single():
    """Test count_mindmap_nodes counts single node."""
    mindmap = {
        "label": "Root",
        "sourceId": ["P0.B1"],
        "children": []
    }

    assert count_mindmap_nodes(mindmap) == 1


def test_count_mindmap_nodes_with_children():
    """Test count_mindmap_nodes counts root and children."""
    mindmap = {
        "label": "Root",
        "sourceId": ["P0.B1"],
        "children": [
            {
                "label": "Child1",
                "sourceId": ["P1.B1"],
                "children": []
            },
            {
                "label": "Child2",
                "sourceId": ["P1.B2"],
                "children": []
            }
        ]
    }

    assert count_mindmap_nodes(mindmap) == 3  # Root + 2 children


def test_count_mindmap_nodes_nested():
    """Test count_mindmap_nodes counts nested children recursively."""
    mindmap = {
        "label": "Root",
        "sourceId": ["P0.B1"],
        "children": [
            {
                "label": "Child",
                "sourceId": ["P1.B1"],
                "children": [
                    {
                        "label": "Grandchild",
                        "sourceId": ["P2.B1"],
                        "children": []
                    }
                ]
            }
        ]
    }

    assert count_mindmap_nodes(mindmap) == 3  # Root + Child + Grandchild


def test_count_mindmap_nodes_complex_tree():
    """Test count_mindmap_nodes on complex tree structure."""
    mindmap = {
        "label": "Root",
        "sourceId": ["P0.B1"],
        "children": [
            {
                "label": "Branch1",
                "sourceId": ["P1.B1"],
                "children": [
                    {"label": "Leaf1", "sourceId": ["P2.B1"], "children": []},
                    {"label": "Leaf2", "sourceId": ["P2.B2"], "children": []},
                ]
            },
            {
                "label": "Branch2",
                "sourceId": ["P1.B2"],
                "children": [
                    {"label": "Leaf3", "sourceId": ["P2.B3"], "children": []},
                ]
            }
        ]
    }

    # Root + Branch1 + Branch2 + Leaf1 + Leaf2 + Leaf3 = 6
    assert count_mindmap_nodes(mindmap) == 6


def test_count_mindmap_nodes_missing_children_key():
    """Test count_mindmap_nodes handles missing children key."""
    mindmap = {
        "label": "Root",
        "sourceId": ["P0.B1"],
    }

    assert count_mindmap_nodes(mindmap) == 1  # Just the root
