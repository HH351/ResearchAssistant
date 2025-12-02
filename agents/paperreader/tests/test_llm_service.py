"""Unit tests for LLM service."""
import pytest
import respx
import httpx
from unittest.mock import Mock, patch
from paperreader.services.llm import LLMService, LLMServiceError, MINDMAP_PROMPT_TEMPLATE
from paperreader.config import Settings


@pytest.fixture
def mock_llm_response():
    """Mock successful LLM response with Mermaid code block."""
    return {
        "choices": [
            {
                "message": {
                    "content": """```mermaid
mindmap
  Paper Title [P0.B1]
    Introduction [P1.B1, P1.B2]
      Background [P1.B3]
      Motivation [P1.B4]
    Methods [P2.B1]
      Approach A [P2.B2]
      Approach B [P2.B3]
```"""
                }
            }
        ]
    }


@pytest.fixture
def mock_llm_response_plain():
    """Mock LLM response with plain Mermaid (no code block)."""
    return {
        "choices": [
            {
                "message": {
                    "content": """mindmap
  Paper Title [P0.B1]
    Section 1 [P1.B1]
      Subsection [P1.B2]"""
                }
            }
        ]
    }


@pytest.fixture
def sample_sttf_text():
    """Sample STTF text for testing."""
    return """[P1.B1] Introduction to the topic.
[P1.B2] Background information.
[P2.B1] Methods section content."""


class TestLLMServiceInit:
    """Test LLMService initialization."""

    def test_init_with_defaults(self):
        """Test initialization with Settings defaults."""
        # Settings will provide default values
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )
        assert service.base_url == 'https://api.example.com'
        assert service.api_key == 'test-key'
        assert service.model == 'gpt-4'
        assert service.temperature == 0.7
        assert service.max_tokens == 4000

    def test_init_with_custom_params(self):
        """Test initialization with custom parameters."""
        service = LLMService(
            base_url="https://custom.api.com",
            api_key="custom-key",
            model="custom-model",
            temperature=0.5,
            max_tokens=2000
        )
        assert service.base_url == "https://custom.api.com"
        assert service.api_key == "custom-key"
        assert service.model == "custom-model"
        assert service.temperature == 0.5
        assert service.max_tokens == 2000

    def test_init_empty_base_url(self):
        """Test initialization fails with empty base_url from Settings."""
        # Mock Settings to return empty base_url
        with patch('paperreader.services.llm.Settings') as mock_settings:
            mock_settings.return_value.llm_base_url = ""
            mock_settings.return_value.llm_api_key = "key"
            mock_settings.return_value.llm_model = "model"
            mock_settings.return_value.request_timeout = 30

            with pytest.raises(ValueError, match="base_url cannot be empty"):
                LLMService()

    def test_init_empty_api_key(self):
        """Test initialization fails with empty api_key from Settings."""
        # Mock Settings to return empty api_key
        with patch('paperreader.services.llm.Settings') as mock_settings:
            mock_settings.return_value.llm_base_url = "https://api.com"
            mock_settings.return_value.llm_api_key = ""
            mock_settings.return_value.llm_model = "model"
            mock_settings.return_value.request_timeout = 30

            with pytest.raises(ValueError, match="api_key cannot be empty"):
                LLMService()

    def test_init_empty_model(self):
        """Test initialization fails with empty model from Settings."""
        # Mock Settings to return empty model
        with patch('paperreader.services.llm.Settings') as mock_settings:
            mock_settings.return_value.llm_base_url = "https://api.com"
            mock_settings.return_value.llm_api_key = "key"
            mock_settings.return_value.llm_model = ""
            mock_settings.return_value.request_timeout = 30

            with pytest.raises(ValueError, match="model cannot be empty"):
                LLMService()

    def test_init_invalid_temperature(self):
        """Test initialization fails with invalid temperature."""
        with pytest.raises(ValueError, match="temperature must be between 0.0 and 2.0"):
            LLMService(
                base_url="https://api.com",
                api_key="key",
                model="model",
                temperature=3.0
            )

    def test_init_invalid_max_tokens(self):
        """Test initialization fails with negative max_tokens."""
        with pytest.raises(ValueError, match="max_tokens must be positive"):
            LLMService(
                base_url="https://api.com",
                api_key="key",
                model="model",
                max_tokens=-1
            )


class TestGenerateMindmap:
    """Test mindmap generation workflow."""

    @respx.mock
    def test_generate_mindmap_success(self, mock_llm_response, sample_sttf_text):
        """Test successful mindmap generation."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        # Mock successful API response
        respx.post("https://api.example.com/chat/completions").mock(
            return_value=httpx.Response(200, json=mock_llm_response)
        )

        result = service.generate_mindmap(sample_sttf_text)

        assert "mindmap" in result
        assert "Paper Title [P0.B1]" in result
        assert "Introduction [P1.B1, P1.B2]" in result

    @respx.mock
    def test_generate_mindmap_plain_response(self, mock_llm_response_plain, sample_sttf_text):
        """Test mindmap generation with plain text response (no code block)."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        respx.post("https://api.example.com/chat/completions").mock(
            return_value=httpx.Response(200, json=mock_llm_response_plain)
        )

        result = service.generate_mindmap(sample_sttf_text)

        assert "mindmap" in result
        assert "Paper Title [P0.B1]" in result

    def test_generate_mindmap_empty_sttf(self):
        """Test mindmap generation fails with empty STTF text."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        with pytest.raises(LLMServiceError, match="STTF text cannot be empty"):
            service.generate_mindmap("")

    @respx.mock
    def test_generate_mindmap_prompt_injection(self, sample_sttf_text):
        """Test that STTF text is correctly injected into prompt template."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        # Capture the request
        route = respx.post("https://api.example.com/chat/completions").mock(
            return_value=httpx.Response(200, json={
                "choices": [{"message": {"content": "mindmap\n  Root"}}]
            })
        )

        service.generate_mindmap(sample_sttf_text)

        # Verify request payload contains STTF text
        request = route.calls[0].request
        request_body = request.content.decode()

        # Check that STTF text is in the request
        assert "[P1.B1]" in request_body
        assert "[P1.B2]" in request_body
        assert "[P2.B1]" in request_body
        assert "Introduction to the topic" in request_body


class TestRetryLogic:
    """Test retry logic for transient failures."""

    @respx.mock
    def test_retry_on_500_error(self, mock_llm_response, sample_sttf_text):
        """Test retry on server error (500)."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        # First call fails with 500, second succeeds
        route = respx.post("https://api.example.com/chat/completions")
        route.side_effect = [
            httpx.Response(500, json={"error": {"message": "Server error"}}),
            httpx.Response(200, json=mock_llm_response)
        ]

        result = service.generate_mindmap(sample_sttf_text)
        assert "mindmap" in result
        assert route.call_count == 2

    @respx.mock
    def test_retry_on_429_rate_limit(self, mock_llm_response, sample_sttf_text):
        """Test retry on rate limit (429)."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        route = respx.post("https://api.example.com/chat/completions")
        route.side_effect = [
            httpx.Response(429, json={"error": {"message": "Rate limit exceeded"}}),
            httpx.Response(200, json=mock_llm_response)
        ]

        with patch('time.sleep'):  # Speed up test
            result = service.generate_mindmap(sample_sttf_text)

        assert "mindmap" in result
        assert route.call_count == 2

    @respx.mock
    def test_retry_on_network_error(self, mock_llm_response, sample_sttf_text):
        """Test retry on network timeout."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        route = respx.post("https://api.example.com/chat/completions")
        route.side_effect = [
            httpx.TimeoutException("Connection timeout"),
            httpx.Response(200, json=mock_llm_response)
        ]

        with patch('time.sleep'):
            result = service.generate_mindmap(sample_sttf_text)

        assert "mindmap" in result
        assert route.call_count == 2

    @respx.mock
    def test_max_retries_exceeded(self, sample_sttf_text):
        """Test max retries exceeded with persistent failure."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        # All retries fail with 500
        route = respx.post("https://api.example.com/chat/completions")
        route.mock(return_value=httpx.Response(500, json={"error": {"message": "Server error"}}))

        with patch('time.sleep'):
            with pytest.raises(LLMServiceError, match="Max retries exceeded"):
                service.generate_mindmap(sample_sttf_text, max_retries=3)

        # Should attempt 4 times (initial + 3 retries)
        assert route.call_count == 4


class TestErrorHandling:
    """Test error handling for different API failures."""

    @respx.mock
    def test_401_authentication_error(self, sample_sttf_text):
        """Test non-retryable authentication error (401)."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="invalid-key",
            model="gpt-4"
        )

        respx.post("https://api.example.com/chat/completions").mock(
            return_value=httpx.Response(401, json={"error": {"message": "Invalid API key"}})
        )

        with pytest.raises(LLMServiceError, match="Authentication failed"):
            service.generate_mindmap(sample_sttf_text)

    @respx.mock
    def test_403_quota_exceeded(self, sample_sttf_text):
        """Test non-retryable quota exceeded error (403)."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        respx.post("https://api.example.com/chat/completions").mock(
            return_value=httpx.Response(403, json={"error": {"message": "Quota exceeded"}})
        )

        with pytest.raises(LLMServiceError, match="Quota exceeded"):
            service.generate_mindmap(sample_sttf_text)

    @respx.mock
    def test_400_token_limit(self, sample_sttf_text):
        """Test non-retryable token limit error (400)."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        respx.post("https://api.example.com/chat/completions").mock(
            return_value=httpx.Response(
                400,
                json={"error": {"message": "Token limit exceeded for model"}}
            )
        )

        with pytest.raises(LLMServiceError, match="Token limit exceeded"):
            service.generate_mindmap(sample_sttf_text)

    @respx.mock
    def test_400_bad_request(self, sample_sttf_text):
        """Test non-retryable bad request error (400)."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        respx.post("https://api.example.com/chat/completions").mock(
            return_value=httpx.Response(400, json={"error": {"message": "Invalid parameter"}})
        )

        with pytest.raises(LLMServiceError, match="Bad request"):
            service.generate_mindmap(sample_sttf_text)

    @respx.mock
    def test_empty_response_content(self, sample_sttf_text):
        """Test error handling for empty LLM response."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        respx.post("https://api.example.com/chat/completions").mock(
            return_value=httpx.Response(200, json={"choices": [{"message": {"content": ""}}]})
        )

        with pytest.raises(LLMServiceError, match="Empty response from LLM"):
            service.generate_mindmap(sample_sttf_text)

    @respx.mock
    def test_malformed_response_structure(self, sample_sttf_text):
        """Test error handling for malformed API response."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        respx.post("https://api.example.com/chat/completions").mock(
            return_value=httpx.Response(200, json={"invalid": "structure"})
        )

        with pytest.raises(LLMServiceError, match="Invalid response format"):
            service.generate_mindmap(sample_sttf_text)


class TestMermaidExtraction:
    """Test Mermaid code extraction from various response formats."""

    @respx.mock
    def test_extract_from_code_block_with_language(self, sample_sttf_text):
        """Test extraction from ```mermaid code block."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        response = {
            "choices": [{
                "message": {
                    "content": "Here's the mindmap:\n\n```mermaid\nmindmap\n  Root\n```\n\nHope this helps!"
                }
            }]
        }

        respx.post("https://api.example.com/chat/completions").mock(
            return_value=httpx.Response(200, json=response)
        )

        result = service.generate_mindmap(sample_sttf_text)
        assert result == "mindmap\n  Root"

    @respx.mock
    def test_extract_from_code_block_no_language(self, sample_sttf_text):
        """Test extraction from ``` code block without language."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        response = {
            "choices": [{
                "message": {
                    "content": "```\nmindmap\n  Root\n```"
                }
            }]
        }

        respx.post("https://api.example.com/chat/completions").mock(
            return_value=httpx.Response(200, json=response)
        )

        result = service.generate_mindmap(sample_sttf_text)
        assert result == "mindmap\n  Root"

    @respx.mock
    def test_extract_plain_text(self, sample_sttf_text):
        """Test extraction from plain text (no code block)."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        response = {
            "choices": [{
                "message": {
                    "content": "mindmap\n  Root\n    Child"
                }
            }]
        }

        respx.post("https://api.example.com/chat/completions").mock(
            return_value=httpx.Response(200, json=response)
        )

        result = service.generate_mindmap(sample_sttf_text)
        assert result == "mindmap\n  Root\n    Child"


class TestHTTPClientConfiguration:
    """Test HTTP client setup and configuration."""

    def test_authorization_header(self):
        """Test authorization header is set correctly."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-api-key",
            model="gpt-4"
        )

        assert "Authorization" in service.client.headers
        assert service.client.headers["Authorization"] == "Bearer test-api-key"

    def test_content_type_header(self):
        """Test content-type header is set correctly."""
        service = LLMService(
            base_url="https://api.example.com",
            api_key="test-key",
            model="gpt-4"
        )

        assert service.client.headers["Content-Type"] == "application/json"

    def test_timeout_configuration(self):
        """Test timeout is configured from Settings."""
        with patch('paperreader.services.llm.Settings') as mock_settings:
            mock_settings.return_value.llm_base_url = "https://api.com"
            mock_settings.return_value.llm_api_key = "key"
            mock_settings.return_value.llm_model = "model"
            mock_settings.return_value.request_timeout = 60

            service = LLMService()
            # httpx.Client.timeout returns a Timeout object with connect, pool, read, write
            assert service.client.timeout.read == 60
            assert service.client.timeout.connect == 60
