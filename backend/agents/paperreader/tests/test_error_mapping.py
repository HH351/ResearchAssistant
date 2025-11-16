"""Unit tests for error mapping and troubleshooting."""
import pytest

from paperreader.utils.error_mapping import (
    format_validation_error,
    get_diagnostic_info,
    map_error_to_message,
)


class MinerUAuthError(Exception):
    """Mock MinerU auth error."""
    pass


class LLMAuthError(Exception):
    """Mock LLM auth error."""
    pass


def test_map_error_to_message_mineru_auth():
    """Test map_error_to_message handles MinerU auth errors."""
    validation_report = {
        "error_type": "MinerUAuthError",
        "message": "Invalid API token",
    }

    message, troubleshooting = map_error_to_message(validation_report)

    assert message == "MinerU authentication failed"
    assert len(troubleshooting) > 0
    assert any("MINERU_TOKEN" in step for step in troubleshooting)
    assert any("mineru.net" in step for step in troubleshooting)


def test_map_error_to_message_llm_auth():
    """Test map_error_to_message handles LLM auth errors."""
    validation_report = {
        "error_type": "LLMAuthError",
        "message": "Invalid API key",
    }

    message, troubleshooting = map_error_to_message(validation_report)

    assert message == "LLM API authentication failed"
    assert len(troubleshooting) > 0
    assert any("LLM_API_KEY" in step for step in troubleshooting)


def test_map_error_to_message_validation_error():
    """Test map_error_to_message handles validation errors."""
    validation_report = {
        "error_type": "MermaidSyntaxError",
        "message": "Invalid Mermaid syntax",
    }

    message, troubleshooting = map_error_to_message(validation_report)

    assert message == "Generated mindmap has invalid Mermaid syntax"
    assert len(troubleshooting) > 0


def test_map_error_to_message_config_error():
    """Test map_error_to_message handles configuration errors."""
    validation_report = {
        "error_type": "MissingAPIToken",
        "message": "MINERU_TOKEN not set",
    }

    message, troubleshooting = map_error_to_message(validation_report)

    assert message == "Required API token not configured"
    assert len(troubleshooting) > 0
    assert any(".env" in step for step in troubleshooting)


def test_map_error_to_message_filesystem_error():
    """Test map_error_to_message handles filesystem errors."""
    validation_report = {
        "error_type": "FileNotFound",
        "message": "PDF not found",
    }

    message, troubleshooting = map_error_to_message(validation_report)

    assert message == "PDF file not found"
    assert len(troubleshooting) > 0
    assert any("file path" in step.lower() for step in troubleshooting)


def test_map_error_to_message_unknown_error():
    """Test map_error_to_message handles unknown errors."""
    validation_report = {
        "error_type": "UnknownError",
        "message": "Something went wrong",
    }

    message, troubleshooting = map_error_to_message(validation_report)

    # Should use default message
    assert "UnknownError" in message
    # Should provide generic troubleshooting
    assert len(troubleshooting) > 0
    assert any("--verbose" in step for step in troubleshooting)


def test_map_error_to_message_with_default():
    """Test map_error_to_message uses default message for unknown errors."""
    validation_report = {
        "error_type": "CustomError",
        "message": "Custom error occurred",
    }

    message, troubleshooting = map_error_to_message(
        validation_report,
        default_message="Custom friendly message"
    )

    assert message == "Custom friendly message"
    assert len(troubleshooting) > 0


def test_map_error_to_message_exception_object():
    """Test map_error_to_message handles Exception objects."""
    error = ValueError("Invalid value")

    message, troubleshooting = map_error_to_message(error)

    # Should use exception class name
    assert "ValueError" in message
    assert len(troubleshooting) > 0


def test_get_diagnostic_info_from_validation_report():
    """Test get_diagnostic_info extracts from validation report."""
    validation_report = {
        "error_type": "MinerUAuthError",
        "task_id": "abc123",
        "batch_id": "xyz789",
        "timestamp": "2025-11-06T10:30:45Z",
        "step_failed": "pdf_parsing",
        "retry_count": 3,
    }

    diagnostic = get_diagnostic_info(validation_report)

    assert diagnostic["task_id"] == "abc123"
    assert diagnostic["batch_id"] == "xyz789"
    assert diagnostic["timestamp"] == "2025-11-06T10:30:45Z"
    assert diagnostic["step_failed"] == "pdf_parsing"
    assert diagnostic["retry_count"] == 3


def test_get_diagnostic_info_with_state_data():
    """Test get_diagnostic_info merges state data."""
    validation_report = {
        "task_id": "abc123",
        "timestamp": "2025-11-06T10:30:45Z",
    }
    state_data = {
        "duration_seconds": 45.67,
        "pdf_source": "test.pdf",
    }

    diagnostic = get_diagnostic_info(validation_report, state_data)

    assert diagnostic["task_id"] == "abc123"
    assert diagnostic["duration_seconds"] == 45.67
    assert diagnostic["pdf_source"] == "test.pdf"


def test_get_diagnostic_info_none_report():
    """Test get_diagnostic_info handles None report."""
    diagnostic = get_diagnostic_info(None)

    assert diagnostic == {}


def test_get_diagnostic_info_empty_report():
    """Test get_diagnostic_info handles empty report."""
    diagnostic = get_diagnostic_info({})

    assert diagnostic == {}


def test_format_validation_error_basic():
    """Test format_validation_error formats error message."""
    validation_report = {
        "error_type": "MinerUAuthError",
        "message": "Invalid API token",
    }

    formatted = format_validation_error(validation_report)

    assert formatted == "MinerUAuthError: Invalid API token"


def test_format_validation_error_missing_type():
    """Test format_validation_error handles missing error_type."""
    validation_report = {
        "message": "Some error",
    }

    formatted = format_validation_error(validation_report)

    assert formatted == "UnknownError: Some error"


def test_format_validation_error_missing_message():
    """Test format_validation_error handles missing message."""
    validation_report = {
        "error_type": "TestError",
    }

    formatted = format_validation_error(validation_report)

    assert formatted == "TestError: No error message"


def test_error_mapping_has_documentation_urls():
    """Test error messages include documentation URLs."""
    validation_report = {
        "error_type": "MinerUQuotaExceeded",
        "message": "Quota exceeded",
    }

    message, troubleshooting = map_error_to_message(validation_report)

    # Check that at least one troubleshooting step has a URL
    has_url = any(
        "http" in step or "mineru.net" in step
        for step in troubleshooting
    )
    assert has_url, "Error messages should include documentation URLs"


def test_error_mapping_comprehensive_coverage():
    """Test error mapping covers all major error types."""
    error_types = [
        "MinerUAuthError",
        "MinerUQuotaExceeded",
        "LLMAuthError",
        "LLMTimeout",
        "MermaidSyntaxError",
        "SourceIDMissing",
        "MissingAPIToken",
        "FileNotFound",
    ]

    for error_type in error_types:
        validation_report = {
            "error_type": error_type,
            "message": "Test error",
        }

        message, troubleshooting = map_error_to_message(validation_report)

        assert message != f"{error_type}: Test error", \
            f"Error type {error_type} should have a user-friendly message"
        assert len(troubleshooting) >= 3, \
            f"Error type {error_type} should have multiple troubleshooting steps"
