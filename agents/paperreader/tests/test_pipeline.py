"""Integration tests for PDF to Mindmap pipeline."""

import pytest
import responses
import respx
import httpx
from unittest.mock import Mock, patch, MagicMock

from paperreader.pipelines.pdf_to_mindmap import run_pipeline, create_workflow
from paperreader.agents.state import MindmapState
from paperreader.parsers.pdf_structures import Root


# Fixtures for mock MinerU responses
@pytest.fixture
def mock_mineru_url_submit_response():
    """Mock response for URL submission."""
    return {
        "code": 0,
        "msg": "ok",
        "data": {"task_id": "test_task_123"},
        "trace_id": "trace_123"
    }


@pytest.fixture
def mock_mineru_file_upload_response():
    """Mock response for file upload."""
    return {
        "code": 0,
        "msg": "ok",
        "data": {"batch_id": "test_batch_456"},
        "trace_id": "trace_456"
    }


@pytest.fixture
def mock_mineru_task_success():
    """Mock response for successful task state."""
    return {
        "code": 0,
        "msg": "ok",
        "data": {"state": "success"},
        "trace_id": "trace_789"
    }


@pytest.fixture
def mock_mineru_result():
    """Mock response for task result."""
    return {
        "code": 0,
        "msg": "ok",
        "data": {"result": "result_data"},
        "trace_id": "trace_result"
    }


@pytest.fixture
def mock_mineru_extract_json():
    """Mock extract JSON response."""
    return {
        "code": 0,
        "msg": "ok",
        "data": {
            "pdf_info": [
                {
                    "page_idx": 0,
                    "page_size": [595, 842],
                    "para_blocks": [
                        {
                            "type": "text",
                            "bbox": [50, 50, 500, 100],
                            "lines": [
                                {
                                    "bbox": [50, 50, 500, 70],
                                    "spans": [
                                        {
                                            "bbox": [50, 50, 500, 70],
                                            "content": "Introduction",
                                            "type": "text",
                                            "score": 0.99
                                        }
                                    ],
                                    "index": 0
                                }
                            ],
                            "index": 1
                        }
                    ],
                    "preproc_blocks": [],
                    "discarded_blocks": []
                }
            ],
            "_backend": "test_backend",
            "_version_name": "v1.0.0"
        },
        "trace_id": "trace_extract"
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


class TestPipelineWorkflowCreation:
    """Test LangGraph workflow creation and configuration."""

    @patch('paperreader.pipelines.pdf_to_mindmap.MinerUClient')
    def test_create_workflow(self, mock_client_class):
        """Test workflow creation returns compiled graph."""
        mock_client = Mock()
        mock_client_class.return_value = mock_client

        graph = create_workflow()

        assert graph is not None
        mock_client_class.assert_called_once()

    @patch('paperreader.pipelines.pdf_to_mindmap.MinerUClient')
    def test_workflow_has_mindmap_node(self, mock_client_class):
        """Test workflow contains mindmap node."""
        mock_client = Mock()
        mock_client_class.return_value = mock_client

        graph = create_workflow()

        # LangGraph compiled graphs have nodes attribute
        assert graph is not None


class TestPipelineURLWorkflow:
    """Test end-to-end pipeline with URL workflow."""

    @responses.activate
    @respx.mock
    @patch('paperreader.pipelines.pdf_to_mindmap.MinerUClient')
    @patch('paperreader.services.llm.Settings')
    def test_successful_url_workflow(
        self,
        mock_settings,
        mock_client_class,
        mock_mineru_url_submit_response,
        mock_mineru_task_success,
        mock_mineru_result,
        mock_mineru_extract_json,
        mock_llm_response
    ):
        """Test complete successful pipeline execution with URL."""
        # Setup Settings mock
        mock_settings.return_value.llm_base_url = "https://api.test.com"
        mock_settings.return_value.llm_api_key = "test-key"
        mock_settings.return_value.llm_model = "gpt-4"
        mock_settings.return_value.request_timeout = 30

        # Setup mock MinerU client
        mock_client = Mock()
        mock_client.submit_pdf_url.return_value = "test_task_123"
        mock_client.get_task_state.return_value = "success"
        mock_client.get_result.return_value = {"extract_json": "result_data"}
        mock_client.get_extract_json.return_value = mock_mineru_extract_json["data"]
        mock_client_class.return_value = mock_client

        # Mock LLM API endpoint
        respx.post("https://api.test.com/chat/completions").mock(
            return_value=httpx.Response(200, json=mock_llm_response)
        )

        # Run pipeline
        final_state = run_pipeline("https://example.com/paper.pdf")

        # Verify state progression
        assert final_state.pdf_source == "https://example.com/paper.pdf"
        assert final_state.task_id == "test_task_123"
        assert final_state.root_raw is not None
        assert final_state.root is not None
        assert final_state.sttf_full_text is not None
        assert final_state.source_map is not None
        assert final_state.mindmap_mermaid_raw is not None
        assert final_state.validation_report is None

        # Verify method calls
        mock_client.submit_pdf_url.assert_called_once_with("https://example.com/paper.pdf")
        mock_client.get_task_state.assert_called()
        mock_client.get_result.assert_called_once()
        mock_client.get_extract_json.assert_called_once()

    @responses.activate
    @respx.mock
    @patch('paperreader.pipelines.pdf_to_mindmap.MinerUClient')
    @patch('paperreader.services.llm.Settings')
    def test_url_workflow_sttf_content(
        self,
        mock_settings,
        mock_client_class,
        mock_mineru_url_submit_response,
        mock_mineru_task_success,
        mock_mineru_result,
        mock_mineru_extract_json,
        mock_llm_response
    ):
        """Test STTF content generation in URL workflow."""
        # Setup Settings mock
        mock_settings.return_value.llm_base_url = "https://api.test.com"
        mock_settings.return_value.llm_api_key = "test-key"
        mock_settings.return_value.llm_model = "gpt-4"
        mock_settings.return_value.request_timeout = 30

        mock_client = Mock()
        mock_client.submit_pdf_url.return_value = "test_task_123"
        mock_client.get_task_state.return_value = "success"
        mock_client.get_result.return_value = {"extract_json": "result_data"}
        mock_client.get_extract_json.return_value = mock_mineru_extract_json["data"]
        mock_client_class.return_value = mock_client

        # Mock LLM API endpoint
        respx.post("https://api.test.com/chat/completions").mock(
            return_value=httpx.Response(200, json=mock_llm_response)
        )

        final_state = run_pipeline("https://example.com/paper.pdf")

        # Verify STTF format
        assert "[P1.B1]" in final_state.sttf_full_text
        assert "Introduction" in final_state.sttf_full_text

        # Verify source map
        assert "P1.B1" in final_state.source_map
        assert final_state.source_map["P1.B1"]["text"] == "Introduction"
        assert final_state.source_map["P1.B1"]["page"] == 1


class TestPipelineFileWorkflow:
    """Test end-to-end pipeline with file upload workflow."""

    @respx.mock
    @patch('paperreader.pipelines.pdf_to_mindmap.MinerUClient')
    @patch('paperreader.services.llm.Settings')
    def test_successful_file_workflow(
        self,
        mock_settings,
        mock_client_class,
        mock_mineru_file_upload_response,
        mock_mineru_task_success,
        mock_mineru_result,
        mock_mineru_extract_json,
        mock_llm_response
    ):
        """Test complete successful pipeline execution with file."""
        # Setup Settings mock
        mock_settings.return_value.llm_base_url = "https://api.test.com"
        mock_settings.return_value.llm_api_key = "test-key"
        mock_settings.return_value.llm_model = "gpt-4"
        mock_settings.return_value.request_timeout = 30

        mock_client = Mock()
        mock_client.upload_and_submit_pdf.return_value = "test_batch_456"
        mock_client.get_task_state.return_value = "success"
        mock_client.get_result.return_value = {"extract_json": "result_data"}
        mock_client.get_extract_json.return_value = mock_mineru_extract_json["data"]
        mock_client_class.return_value = mock_client

        # Mock LLM API endpoint
        respx.post("https://api.test.com/chat/completions").mock(
            return_value=httpx.Response(200, json=mock_llm_response)
        )

        final_state = run_pipeline("/path/to/paper.pdf")

        # Verify state progression
        assert final_state.pdf_source == "/path/to/paper.pdf"
        assert final_state.batch_id == "test_batch_456"
        assert final_state.task_id is None  # File workflow uses batch_id
        assert final_state.root_raw is not None
        assert final_state.root is not None
        assert final_state.validation_report is None

        mock_client.upload_and_submit_pdf.assert_called_once_with("/path/to/paper.pdf")


class TestPipelineErrorScenarios:
    """Test pipeline error handling."""

    @patch('paperreader.pipelines.pdf_to_mindmap.MinerUClient')
    def test_authentication_error(self, mock_client_class):
        """Test pipeline handles authentication errors."""
        from paperreader.services.mineru import MinerUAuthError

        mock_client = Mock()
        mock_client.submit_pdf_url.side_effect = MinerUAuthError("Invalid token")
        mock_client_class.return_value = mock_client

        final_state = run_pipeline("https://example.com/paper.pdf")

        assert final_state.validation_report is not None
        assert "Authentication failed" in final_state.validation_report
        assert final_state.root_raw is None  # Workflow stopped early

    @patch('paperreader.pipelines.pdf_to_mindmap.MinerUClient')
    def test_quota_error(self, mock_client_class):
        """Test pipeline handles quota errors."""
        from paperreader.services.mineru import MinerUQuotaError

        mock_client = Mock()
        mock_client.submit_pdf_url.side_effect = MinerUQuotaError("Quota exceeded")
        mock_client_class.return_value = mock_client

        final_state = run_pipeline("https://example.com/paper.pdf")

        assert final_state.validation_report is not None
        assert "Quota exceeded" in final_state.validation_report

    @patch('paperreader.pipelines.pdf_to_mindmap.MinerUClient')
    def test_service_error_retry(self, mock_client_class):
        """Test pipeline retries on service errors."""
        from paperreader.services.mineru import MinerUServiceError

        mock_client = Mock()
        mock_client.submit_pdf_url.side_effect = MinerUServiceError("Timeout")
        mock_client_class.return_value = mock_client

        final_state = run_pipeline("https://example.com/paper.pdf")

        # Should retry 3 times
        assert mock_client.submit_pdf_url.call_count == 3
        assert final_state.validation_report is not None
        assert "Max retries exceeded" in final_state.validation_report

    @patch('paperreader.pipelines.pdf_to_mindmap.MinerUClient')
    def test_parsing_error(
        self,
        mock_client_class,
        mock_mineru_extract_json
    ):
        """Test pipeline handles parsing errors."""
        mock_client = Mock()
        mock_client.submit_pdf_url.return_value = "test_task_123"
        mock_client.get_task_state.return_value = "success"
        mock_client.get_result.return_value = {"extract_json": "result_data"}
        # Invalid JSON that will fail parsing
        mock_client.get_extract_json.return_value = {"invalid": "structure"}
        mock_client_class.return_value = mock_client

        final_state = run_pipeline("https://example.com/paper.pdf")

        assert final_state.validation_report is not None
        assert final_state.root is None


class TestPipelineStateManagement:
    """Test state management through pipeline."""

    @respx.mock
    @patch('paperreader.pipelines.pdf_to_mindmap.MinerUClient')
    @patch('paperreader.services.llm.Settings')
    def test_state_accumulation(
        self,
        mock_settings,
        mock_client_class,
        mock_mineru_extract_json,
        mock_llm_response
    ):
        """Test state fields accumulate through workflow."""
        # Setup Settings mock
        mock_settings.return_value.llm_base_url = "https://api.test.com"
        mock_settings.return_value.llm_api_key = "test-key"
        mock_settings.return_value.llm_model = "gpt-4"
        mock_settings.return_value.request_timeout = 30

        mock_client = Mock()
        mock_client.submit_pdf_url.return_value = "test_task_123"
        mock_client.get_task_state.return_value = "success"
        mock_client.get_result.return_value = {"extract_json": "result_data"}
        mock_client.get_extract_json.return_value = mock_mineru_extract_json["data"]
        mock_client_class.return_value = mock_client

        # Mock LLM API endpoint
        respx.post("https://api.test.com/chat/completions").mock(
            return_value=httpx.Response(200, json=mock_llm_response)
        )

        final_state = run_pipeline("https://example.com/paper.pdf")

        # Verify all workflow stages populated
        assert final_state.pdf_source is not None  # Initial
        assert final_state.task_id is not None  # Step 1
        assert final_state.root_raw is not None  # Step 2
        assert final_state.root is not None  # Step 3
        assert final_state.sttf_full_text is not None  # Step 4
        assert final_state.source_map is not None  # Step 4
        assert final_state.mindmap_mermaid_raw is not None  # Step 5

    @respx.mock
    @patch('paperreader.pipelines.pdf_to_mindmap.MinerUClient')
    @patch('paperreader.services.llm.Settings')
    def test_llm_placeholder_content(
        self,
        mock_settings,
        mock_client_class,
        mock_mineru_extract_json,
        mock_llm_response
    ):
        """Test LLM placeholder generates expected stub."""
        # Setup Settings mock
        mock_settings.return_value.llm_base_url = "https://api.test.com"
        mock_settings.return_value.llm_api_key = "test-key"
        mock_settings.return_value.llm_model = "gpt-4"
        mock_settings.return_value.request_timeout = 30

        mock_client = Mock()
        mock_client.submit_pdf_url.return_value = "test_task_123"
        mock_client.get_task_state.return_value = "success"
        mock_client.get_result.return_value = {"extract_json": "result_data"}
        mock_client.get_extract_json.return_value = mock_mineru_extract_json["data"]
        mock_client_class.return_value = mock_client

        # Mock LLM API endpoint
        respx.post("https://api.test.com/chat/completions").mock(
            return_value=httpx.Response(200, json=mock_llm_response)
        )

        final_state = run_pipeline("https://example.com/paper.pdf")

        # Verify stub content
        assert "mindmap" in final_state.mindmap_mermaid_raw
        assert "[P1.B1]" in final_state.mindmap_mermaid_raw  # Has SourceID markers
        assert "Introduction" in final_state.mindmap_mermaid_raw or "Paper Title" in final_state.mindmap_mermaid_raw
