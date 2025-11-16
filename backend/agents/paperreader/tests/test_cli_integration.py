"""Integration tests for CLI end-to-end workflows."""
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List
from unittest.mock import Mock, PropertyMock, patch

import pytest

from paperreader.agents.state import MindmapState

# Add project root to sys.path to import demo
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import demo


# Mock PDF structures for testing (avoiding import from pdf_structures)
@dataclass
class MockSpan:
    """Mock Span for testing."""
    content: str
    type: str = "text"
    bbox: List[float] = None


@dataclass
class MockLine:
    """Mock Line for testing."""
    spans: List[MockSpan]
    bbox: List[float] = None


@dataclass
class MockParaBlock:
    """Mock ParaBlock for testing."""
    type: str
    lines: List[MockLine]
    bbox: List[float] = None


@dataclass
class MockPdfPage:
    """Mock PdfPage for testing."""
    para_blocks: List[MockParaBlock]
    page_info: dict = None
    page_idx: int = 0


@dataclass
class MockRoot:
    """Mock Root for testing."""
    pdf_info: List[MockPdfPage]


@pytest.fixture
def mock_settings():
    """Mock settings with valid configuration."""
    with patch("demo.settings") as mock:
        mock.mineru_token = "test_mineru_token"
        mock.llm_api_key = "test_llm_key"
        mock.llm_base_url = "https://api.example.com"
        mock.llm_model = "gpt-4o-mini"
        # Use PropertyMock to ensure log_level returns a real string
        type(mock).log_level = PropertyMock(return_value="INFO")
        mock.ensure_directories = Mock()
        yield mock


@pytest.fixture
def mock_successful_pipeline():
    """Mock run_pipeline that returns successful state."""
    def create_mock_state(pdf_source):
        state = MindmapState(pdf_source=pdf_source)
        state.task_id = "test_task_123"
        state.batch_id = "test_batch_456"

        # Mock successful pipeline result
        state.mindmap_json = {
            "label": "Paper",
            "sourceId": ["P0.B1", "P0.B2"],
            "children": [
                {
                    "label": "Introduction",
                    "sourceId": ["P1.B1", "P1.B3"],
                    "children": []
                }
            ]
        }
        state.source_map = {
            "P0.B1": {"page": 0, "block": 1, "bbox": [100, 200, 300, 400]},
            "P1.B1": {"page": 1, "block": 1, "bbox": [100, 200, 300, 400]},
        }

        # Mock PDF structure for title extraction
        span = MockSpan(content="Test Paper Title", type="text", bbox=[0, 0, 100, 20])
        line = MockLine(spans=[span], bbox=[0, 0, 100, 20])
        block = MockParaBlock(
            bbox=[0, 0, 100, 20],
            type="text",
            lines=[line],
        )
        page = MockPdfPage(
            page_info={},
            para_blocks=[block],
            page_idx=0,
        )
        state.root = MockRoot(pdf_info=[page])

        return state

    return create_mock_state


@pytest.fixture
def mock_failed_pipeline():
    """Mock run_pipeline that returns failed state."""
    def create_mock_state(pdf_source):
        state = MindmapState(pdf_source=pdf_source)
        state.task_id = "test_task_123"
        state.batch_id = "test_batch_456"

        # Mock failed pipeline with validation report
        state.validation_report = {
            "error_type": "MinerUAuthError",
            "message": "Invalid API token",
            "timestamp": "2025-11-06T10:30:45Z",
            "step_failed": "pdf_parsing",
            "retry_count": 3,
        }

        return state

    return create_mock_state


def test_cli_dry_run_success(tmp_path, mock_settings):
    """Test CLI dry-run mode with valid PDF file."""
    # Create test PDF file
    test_pdf = tmp_path / "test.pdf"
    test_pdf.write_bytes(b"%PDF-1.4\n%test")

    with patch("sys.argv", [
        "demo.py",
        "--pdf", str(test_pdf),
        "--dry-run",
    ]):
        exit_code = demo.main()

    assert exit_code == 0


def test_cli_dry_run_file_not_found(mock_settings, capsys):
    """Test CLI dry-run mode with non-existent file."""
    with patch("sys.argv", [
        "demo.py",
        "--pdf", "/nonexistent/file.pdf",
        "--dry-run",
    ]):
        exit_code = demo.main()

    assert exit_code == 2
    captured = capsys.readouterr()
    assert "File not found" in captured.out


def test_cli_dry_run_missing_config(capsys):
    """Test CLI dry-run detects missing configuration."""
    with patch("demo.settings") as mock_settings:
        mock_settings.mineru_token = None
        mock_settings.llm_api_key = "test_key"
        # Set log_level with PropertyMock to ensure it returns a real string
        type(mock_settings).log_level = PropertyMock(return_value="INFO")
        mock_settings.ensure_directories = Mock()

        with patch("sys.argv", [
            "demo.py",
            "--pdf", "https://example.com/paper.pdf",
            "--dry-run",
        ]):
            exit_code = demo.main()

    assert exit_code == 2
    captured = capsys.readouterr()
    assert "MINERU_TOKEN not configured" in captured.out


def test_cli_pipeline_success(tmp_path, mock_settings, mock_successful_pipeline, capsys):
    """Test CLI executes pipeline successfully and generates output."""
    with patch("demo.run_pipeline", side_effect=mock_successful_pipeline):
        with patch("sys.argv", [
            "demo.py",
            "--pdf", "https://example.com/paper.pdf",
            "--output-dir", str(tmp_path),
        ]):
            exit_code = demo.main()

    # Check exit code
    assert exit_code == 0

    # Check console output
    captured = capsys.readouterr()
    assert "✅ PDF processing complete" in captured.out
    assert "Test Paper Title" in captured.out  # Extracted title
    assert "Nodes: 2" in captured.out  # Root + 1 child

    # Check output files were created
    assert (tmp_path / "mindmap.json").exists()
    assert (tmp_path / "source_map.json").exists()
    assert (tmp_path / "metadata.json").exists()

    # Verify file contents
    json_content = json.loads((tmp_path / "mindmap.json").read_text())
    assert json_content["label"] == "Paper"

    metadata = json.loads((tmp_path / "metadata.json").read_text())
    assert metadata["success"] is True
    assert metadata["node_count"] == 2


def test_cli_pipeline_failure(tmp_path, mock_settings, mock_failed_pipeline, capsys):
    """Test CLI handles pipeline failures with error reporting."""
    with patch("demo.run_pipeline", side_effect=mock_failed_pipeline):
        with patch("sys.argv", [
            "demo.py",
            "--pdf", "https://example.com/paper.pdf",
            "--output-dir", str(tmp_path),
        ]):
            exit_code = demo.main()

    # Check exit code
    assert exit_code == 1

    # Check console output
    captured = capsys.readouterr()
    assert "❌ Error" in captured.out
    assert "MinerU authentication failed" in captured.out
    assert "MINERU_TOKEN" in captured.out  # Troubleshooting step

    # Check validation report was written
    assert (tmp_path / "validation_report.json").exists()
    report = json.loads((tmp_path / "validation_report.json").read_text())
    assert report["error_type"] == "MinerUAuthError"

    # Check metadata was written with failure info
    assert (tmp_path / "metadata.json").exists()
    metadata = json.loads((tmp_path / "metadata.json").read_text())
    assert metadata["success"] is False
    assert metadata["node_count"] == 0


def test_cli_unexpected_exception(tmp_path, mock_settings, capsys):
    """Test CLI handles unexpected exceptions gracefully."""
    def raise_exception(pdf_source):
        raise RuntimeError("Unexpected error occurred")

    with patch("demo.run_pipeline", side_effect=raise_exception):
        with patch("sys.argv", [
            "demo.py",
            "--pdf", "https://example.com/paper.pdf",
            "--output-dir", str(tmp_path),
        ]):
            exit_code = demo.main()

    # Check exit code
    assert exit_code == 1

    # Check console output
    captured = capsys.readouterr()
    assert "❌ Error" in captured.out

    # Check validation report was written
    assert (tmp_path / "validation_report.json").exists()


def test_cli_keyboard_interrupt(tmp_path, mock_settings, capsys):
    """Test CLI handles Ctrl+C gracefully."""
    def raise_keyboard_interrupt(pdf_source):
        raise KeyboardInterrupt()

    with patch("demo.run_pipeline", side_effect=raise_keyboard_interrupt):
        with patch("sys.argv", [
            "demo.py",
            "--pdf", "https://example.com/paper.pdf",
            "--output-dir", str(tmp_path),
        ]):
            exit_code = demo.main()

    # Check exit code
    assert exit_code == 130

    # Check console output
    captured = capsys.readouterr()
    assert "Processing interrupted" in captured.out


def test_cli_config_overrides(mock_settings, mock_successful_pipeline):
    """Test CLI configuration overrides from command line."""
    with patch("demo.run_pipeline", side_effect=mock_successful_pipeline):
        with patch("sys.argv", [
            "demo.py",
            "--pdf", "https://example.com/paper.pdf",
            "--llm-base-url", "https://custom.api.com",
            "--llm-api-key", "custom_key",
            "--model", "gpt-4o",
        ]):
            # Just check it runs without error
            # In real scenario, would verify override_settings is used
            exit_code = demo.main()

    assert exit_code == 0


def test_cli_verbose_logging(tmp_path, mock_settings, mock_successful_pipeline, capsys):
    """Test CLI verbose logging mode."""
    with patch("demo.run_pipeline", side_effect=mock_successful_pipeline):
        with patch("sys.argv", [
            "demo.py",
            "--pdf", "https://example.com/paper.pdf",
            "--output-dir", str(tmp_path),
            "--verbose",
        ]):
            exit_code = demo.main()

    assert exit_code == 0
    # In verbose mode, more logging is enabled (DEBUG level)


def test_cli_quiet_logging(tmp_path, mock_settings, mock_successful_pipeline):
    """Test CLI quiet logging mode."""
    with patch("demo.run_pipeline", side_effect=mock_successful_pipeline):
        with patch("sys.argv", [
            "demo.py",
            "--pdf", "https://example.com/paper.pdf",
            "--output-dir", str(tmp_path),
            "--quiet",
        ]):
            exit_code = demo.main()

    assert exit_code == 0
    # In quiet mode, only WARNING+ is logged


def test_cli_legacy_validate_mode(mock_settings, capsys):
    """Test CLI legacy validation mode."""
    with patch("sys.argv", ["demo.py", "--validate"]):
        exit_code = demo.main()

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "✅ Environment setup complete" in captured.out
    assert "✅ Configuration loaded successfully" in captured.out


def test_cli_missing_pdf_argument(mock_settings, capsys):
    """Test CLI requires --pdf argument in pipeline mode."""
    with patch("sys.argv", ["demo.py"]):
        with pytest.raises(SystemExit) as exc_info:
            demo.main()

    # argparse calls sys.exit(2) for argument errors
    assert exc_info.value.code == 2


def test_cli_mutually_exclusive_flags(mock_settings):
    """Test CLI rejects mutually exclusive flags."""
    with patch("sys.argv", ["demo.py", "--pdf", "test.pdf", "--verbose", "--quiet"]):
        with pytest.raises(SystemExit) as exc_info:
            demo.main()

    assert exc_info.value.code == 2
