"""Tests for MindmapAgent orchestration logic."""

import pytest
import respx
import httpx
from unittest.mock import Mock, MagicMock, patch
import time

from paperreader.agents.state import MindmapState
from paperreader.agents.mindmap_agent import MindmapAgent
from paperreader.services.mineru import (
    MinerUAuthError,
    MinerUQuotaError,
    MinerUServiceError,
)
from paperreader.parsers.pdf_structures import Root, MinerUParsingError


@pytest.fixture
def mock_mineru_client():
    """Create mock MinerU client."""
    client = Mock()
    client.submit_pdf_url = Mock(return_value="task_123")
    client.upload_and_submit_pdf = Mock(return_value="batch_456")
    client.get_task_state = Mock(return_value="success")
    client.get_result = Mock(return_value={"extract_json": "result_data"})
    client.get_extract_json = Mock(return_value={"pdf_info": []})
    return client


@pytest.fixture
def mock_phase2_functions():
    """Create mock Phase 2 parsing functions."""
    mock_root = Root(pdf_info=[], _backend="test", _version_name="v1")

    parse_fn = Mock(return_value=mock_root)
    fix_indexes_fn = Mock(return_value=mock_root)
    build_sttf_fn = Mock(return_value="[P1.B1] Test content")
    build_sourcemap_fn = Mock(return_value={"P1.B1": {"text": "Test", "page": 1}})

    return {
        "parse": parse_fn,
        "fix_indexes": fix_indexes_fn,
        "build_sttf": build_sttf_fn,
        "build_sourcemap": build_sourcemap_fn,
    }


@pytest.fixture
def mock_llm_response():
    """Mock LLM API response with Mermaid mindmap."""
    return {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 1234567890,
        "model": "gpt-4",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": """```mermaid
mindmap
Root [P1.B1]
  Introduction [P1.B1]
```"""
                },
                "finish_reason": "stop"
            }
        ]
    }


@pytest.fixture
def mock_llm_service(mock_llm_response):
    """Create mock LLM service."""
    service = Mock()
    service.generate_mindmap = Mock(return_value="""mindmap
Root [P1.B1]
  Introduction [P1.B1]""")
    return service


@pytest.fixture
def agent(mock_mineru_client, mock_phase2_functions, mock_llm_service):
    """Create MindmapAgent with mocked dependencies."""
    return MindmapAgent(
        mineru_client=mock_mineru_client,
        llm_service=mock_llm_service,
        parse_fn=mock_phase2_functions["parse"],
        fix_indexes_fn=mock_phase2_functions["fix_indexes"],
        build_sttf_fn=mock_phase2_functions["build_sttf"],
        build_sourcemap_fn=mock_phase2_functions["build_sourcemap"],
    )


class TestMindmapAgentConstruction:
    """Test agent initialization and dependency injection."""

    def test_agent_initialization(self, mock_mineru_client, mock_phase2_functions):
        """Test agent constructor stores dependencies."""
        agent = MindmapAgent(
            mineru_client=mock_mineru_client,
            parse_fn=mock_phase2_functions["parse"],
            fix_indexes_fn=mock_phase2_functions["fix_indexes"],
            build_sttf_fn=mock_phase2_functions["build_sttf"],
            build_sourcemap_fn=mock_phase2_functions["build_sourcemap"],
        )

        assert agent.mineru_client == mock_mineru_client
        assert agent.parse_fn == mock_phase2_functions["parse"]
        assert agent.fix_indexes_fn == mock_phase2_functions["fix_indexes"]
        assert agent.build_sttf_fn == mock_phase2_functions["build_sttf"]
        assert agent.build_sourcemap_fn == mock_phase2_functions["build_sourcemap"]


class TestStep1PdfSubmission:
    """Test Step 1: PDF submission logic."""

    def test_url_workflow(self, agent, mock_mineru_client):
        """Test URL submission workflow."""
        state = MindmapState(pdf_source="https://example.com/paper.pdf")
        result = agent._step1_submit_pdf(state)

        mock_mineru_client.submit_pdf_url.assert_called_once_with(
            "https://example.com/paper.pdf"
        )
        assert result.task_id == "task_123"
        assert result.batch_id is None
        assert result.validation_report is None

    def test_file_workflow(self, agent, mock_mineru_client):
        """Test file upload workflow."""
        state = MindmapState(pdf_source="/path/to/paper.pdf")
        result = agent._step1_submit_pdf(state)

        mock_mineru_client.upload_and_submit_pdf.assert_called_once_with(
            "/path/to/paper.pdf"
        )
        assert result.batch_id == "batch_456"
        assert result.task_id is None
        assert result.validation_report is None

    def test_auth_error_handling(self, agent, mock_mineru_client):
        """Test non-retryable authentication error."""
        mock_mineru_client.submit_pdf_url.side_effect = MinerUAuthError("Invalid token")
        state = MindmapState(pdf_source="https://example.com/paper.pdf")
        result = agent._step1_submit_pdf(state)

        assert result.validation_report is not None
        assert "Authentication failed" in result.validation_report
        assert result.retries == 0  # No retry for auth errors

    def test_quota_error_handling(self, agent, mock_mineru_client):
        """Test non-retryable quota error."""
        mock_mineru_client.submit_pdf_url.side_effect = MinerUQuotaError("Quota exceeded")
        state = MindmapState(pdf_source="https://example.com/paper.pdf")
        result = agent._step1_submit_pdf(state)

        assert result.validation_report is not None
        assert "Quota exceeded" in result.validation_report
        assert result.retries == 0

    def test_service_error_retry_logic(self, agent, mock_mineru_client):
        """Test retryable service error with max retries."""
        mock_mineru_client.submit_pdf_url.side_effect = MinerUServiceError("Timeout")
        state = MindmapState(pdf_source="https://example.com/paper.pdf")
        result = agent._step1_submit_pdf(state)

        # Should retry 3 times total
        assert mock_mineru_client.submit_pdf_url.call_count == 3
        assert result.validation_report is not None
        assert "Max retries exceeded" in result.validation_report
        assert result.retries == 3


class TestStep2MinerUPolling:
    """Test Step 2: MinerU polling logic."""

    def test_successful_polling(self, agent, mock_mineru_client):
        """Test successful polling with success state."""
        state = MindmapState(pdf_source="test.pdf", task_id="task_123")
        result = agent._step2_poll_mineru(state)

        mock_mineru_client.get_task_state.assert_called_with("task_123")
        mock_mineru_client.get_result.assert_called_once()
        mock_mineru_client.get_extract_json.assert_called_once()
        assert result.root_raw == {"pdf_info": []}
        assert result.validation_report is None

    def test_polling_with_batch_id(self, agent, mock_mineru_client):
        """Test polling with batch_id instead of task_id."""
        state = MindmapState(pdf_source="test.pdf", batch_id="batch_456")
        result = agent._step2_poll_mineru(state)

        mock_mineru_client.get_task_state.assert_called_with("batch_456")
        assert result.root_raw == {"pdf_info": []}

    def test_polling_no_task_id(self, agent):
        """Test polling without task_id or batch_id."""
        state = MindmapState(pdf_source="test.pdf")
        result = agent._step2_poll_mineru(state)

        assert result.validation_report is not None
        assert "No task_id or batch_id" in result.validation_report

    def test_polling_failed_task(self, agent, mock_mineru_client):
        """Test polling when task fails."""
        mock_mineru_client.get_task_state.return_value = "failed"
        state = MindmapState(pdf_source="test.pdf", task_id="task_123")
        result = agent._step2_poll_mineru(state)

        assert result.validation_report is not None
        assert "Task failed" in result.validation_report

    @patch("time.sleep", return_value=None)  # Speed up test
    def test_polling_timeout(self, mock_sleep, agent, mock_mineru_client):
        """Test polling timeout after max wait time."""
        mock_mineru_client.get_task_state.return_value = "processing"
        state = MindmapState(pdf_source="test.pdf", task_id="task_123")
        result = agent._step2_poll_mineru(state)

        assert result.validation_report is not None
        assert "Polling timeout" in result.validation_report


class TestStep3JsonParsing:
    """Test Step 3: JSON parsing logic."""

    def test_successful_parsing(self, agent, mock_phase2_functions):
        """Test successful JSON parsing."""
        state = MindmapState(
            pdf_source="test.pdf",
            root_raw={"pdf_info": []}
        )
        result = agent._step3_parse_json(state)

        mock_phase2_functions["parse"].assert_called_once_with({"pdf_info": []})
        mock_phase2_functions["fix_indexes"].assert_called_once()
        assert result.root is not None
        assert result.validation_report is None

    def test_parsing_no_root_raw(self, agent):
        """Test parsing without root_raw."""
        state = MindmapState(pdf_source="test.pdf")
        result = agent._step3_parse_json(state)

        assert result.validation_report is not None
        assert "No root_raw JSON found" in result.validation_report

    def test_parsing_error(self, agent, mock_phase2_functions):
        """Test parsing error handling."""
        mock_phase2_functions["parse"].side_effect = MinerUParsingError("Invalid JSON")
        state = MindmapState(pdf_source="test.pdf", root_raw={"pdf_info": []})
        result = agent._step3_parse_json(state)

        assert result.validation_report is not None
        assert "Parsing error" in result.validation_report


class TestStep4SttfGeneration:
    """Test Step 4: STTF generation logic."""

    def test_successful_sttf_generation(self, agent, mock_phase2_functions):
        """Test successful STTF and source map generation."""
        mock_root = Root(pdf_info=[], _backend="test", _version_name="v1")
        state = MindmapState(pdf_source="test.pdf", root=mock_root)
        result = agent._step4_generate_sttf(state)

        mock_phase2_functions["build_sttf"].assert_called_once_with(mock_root)
        mock_phase2_functions["build_sourcemap"].assert_called_once_with(mock_root)
        assert result.sttf_full_text == "[P1.B1] Test content"
        assert result.source_map == {"P1.B1": {"text": "Test", "page": 1}}
        assert result.validation_report is None

    def test_sttf_no_root(self, agent):
        """Test STTF generation without root dataclass."""
        state = MindmapState(pdf_source="test.pdf")
        result = agent._step4_generate_sttf(state)

        assert result.validation_report is not None
        assert "No root dataclass found" in result.validation_report


class TestWorkflowIntegration:
    """Test complete workflow execution."""

    def test_successful_url_workflow(self, agent, mock_mineru_client, mock_phase2_functions):
        """Test complete successful workflow with URL."""
        state = MindmapState(pdf_source="https://example.com/paper.pdf")
        result = agent.run(state)

        # Verify all steps executed
        mock_mineru_client.submit_pdf_url.assert_called_once()
        mock_mineru_client.get_task_state.assert_called()
        mock_phase2_functions["parse"].assert_called_once()
        mock_phase2_functions["build_sttf"].assert_called_once()

        # Verify final state
        assert result.task_id == "task_123"
        assert result.root_raw == {"pdf_info": []}
        assert result.root is not None
        assert result.sttf_full_text == "[P1.B1] Test content"
        assert result.source_map == {"P1.B1": {"text": "Test", "page": 1}}
        assert result.mindmap_mermaid_raw is not None
        assert result.validation_report is None

    def test_successful_file_workflow(self, agent, mock_mineru_client):
        """Test complete successful workflow with file."""
        state = MindmapState(pdf_source="/path/to/paper.pdf")
        result = agent.run(state)

        mock_mineru_client.upload_and_submit_pdf.assert_called_once()
        assert result.batch_id == "batch_456"
        assert result.validation_report is None

    def test_workflow_with_early_error(self, agent, mock_mineru_client):
        """Test workflow stops on Step 1 error."""
        mock_mineru_client.submit_pdf_url.side_effect = MinerUAuthError("Invalid token")
        state = MindmapState(pdf_source="https://example.com/paper.pdf")
        result = agent.run(state)

        # Should stop after Step 1
        assert result.validation_report is not None
        assert "Authentication failed" in result.validation_report
        assert result.task_id is None
        assert result.root_raw is None  # Steps 2-5 not executed
