"""LLM service for generating Mermaid mindmaps from STTF text.

This module provides an OpenAI-compatible LLM client that converts STTF
(Source-Tagged Text Format) into Mermaid mindmap syntax with SourceID preservation.
"""

import logging
import time
import re
from typing import Optional
from openai import OpenAI, APIError, APITimeoutError, RateLimitError, AuthenticationError

from paperreader.config import Settings

logger = logging.getLogger(__name__)

# Prompt template for STTF-to-Mermaid conversion
MINDMAP_PROMPT_TEMPLATE = """You are an expert at creating hierarchical mindmaps from academic papers.

Given the complete paper text below with SourceID markers [Px.By], generate a Mermaid mindmap that:

1. Uses "mindmap" syntax with proper indentation
2. Each node includes relevant SourceID markers (e.g., "Introduction [P1.B1, P1.B2]")
3. Follows paper structure: Title → Sections → Subsections → Key Points
4. Keeps node labels concise but informative
5. Ensures all content is covered by at least one node

IMPORTANT:
- Output ONLY the Mermaid code block, no explanations
- All SourceIDs must match the [Px.By] format in the input
- Use 2-space indentation for hierarchy
- Root node should be the paper title

Paper text with SourceIDs:

{sttf_full_text}

Generate the mindmap now:
"""


class LLMServiceError(Exception):
    """Exception raised for LLM service failures.

    Attributes:
        message: Error description
        status_code: HTTP status code (if applicable)
        response_body: API response body excerpt
    """

    def __init__(self, message: str, status_code: Optional[int] = None, response_body: Optional[str] = None):
        self.message = message
        self.status_code = status_code
        self.response_body = response_body
        super().__init__(self.format_message())

    def format_message(self) -> str:
        """Format error message with context."""
        parts = [self.message]
        if self.status_code:
            parts.append(f"Status code: {self.status_code}")
        if self.response_body:
            # Limit response body to 200 chars
            body_excerpt = self.response_body[:200] if len(self.response_body) > 200 else self.response_body
            parts.append(f"Response: {body_excerpt}")
        return " | ".join(parts)


class LLMService:
    """OpenAI-compatible LLM client for mindmap generation.

    Supports any LLM provider with OpenAI-compatible chat completions API
    (OpenRouter, OpenAI, local models, etc.).

    Attributes:
        base_url: API endpoint base URL
        api_key: Authentication API key
        model: Model name to use
        temperature: Sampling temperature (0.0-2.0)
        max_tokens: Maximum output tokens
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4000
    ):
        """Initialize LLM service with configuration.

        Args:
            base_url: API endpoint (defaults to Settings.llm_base_url)
            api_key: API key (defaults to Settings.llm_api_key)
            model: Model name (defaults to Settings.llm_model)
            temperature: Sampling temperature (default 0.7)
            max_tokens: Max output tokens (default 4000)

        Raises:
            ValueError: If required parameters are empty
        """
        settings = Settings()

        self.base_url = base_url or settings.llm_base_url
        self.api_key = api_key or settings.llm_api_key
        self.model = model or settings.llm_model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = settings.request_timeout

        # Validate required parameters
        if not self.base_url:
            raise ValueError("base_url cannot be empty")
        if not self.api_key:
            raise ValueError("api_key cannot be empty (check LLM_API_KEY in .env)")
        if not self.model:
            raise ValueError("model cannot be empty")

        # Validate ranges
        if not (0.0 <= self.temperature <= 2.0):
            raise ValueError(f"temperature must be between 0.0 and 2.0, got {self.temperature}")
        if self.max_tokens <= 0:
            raise ValueError(f"max_tokens must be positive, got {self.max_tokens}")

        # Create OpenAI client (compatible with any OpenAI-format API)
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=self.timeout
        )

        logger.info(f"LLMService initialized: model={self.model}, base_url={self.base_url}")

    def generate_mindmap(self, sttf_text: str, max_retries: int = 3) -> str:
        """Generate Mermaid mindmap from STTF text with retry logic.

        Args:
            sttf_text: Complete STTF text with [Px.By] markers
            max_retries: Maximum retry attempts for transient failures

        Returns:
            Raw Mermaid mindmap string

        Raises:
            LLMServiceError: On API failures or invalid responses after retries
        """
        retry_count = 0
        last_error = None

        while retry_count <= max_retries:
            try:
                return self._call_llm_api(sttf_text, retry_count)
            except LLMServiceError as e:
                last_error = e

                # Check if error is retryable
                if self._is_retryable_error(e):
                    retry_count += 1
                    if retry_count <= max_retries:
                        # Exponential backoff: 1s, 2s, 4s
                        delay = 2 ** (retry_count - 1)

                        # Special handling for rate limiting
                        if e.status_code == 429:
                            # Try to extract retry-after header (if available in response_body)
                            delay = max(delay, 2)  # At least 2s for rate limits

                        logger.warning(f"Retryable error (attempt {retry_count}/{max_retries}): {e.message}. Retrying in {delay}s...")
                        time.sleep(delay)
                        continue
                    else:
                        logger.error(f"Max retries ({max_retries}) exceeded")
                        raise LLMServiceError(
                            f"Max retries exceeded: {e.message}",
                            status_code=e.status_code,
                            response_body=e.response_body
                        )
                else:
                    # Non-retryable error, raise immediately
                    logger.error(f"Non-retryable error: {e.message}")
                    raise

        # Should not reach here, but just in case
        raise last_error

    def _is_retryable_error(self, error: LLMServiceError) -> bool:
        """Check if error is retryable.

        Args:
            error: LLMServiceError to check

        Returns:
            True if error is transient and should be retried
        """
        # Network errors (no status code) are retryable
        if error.status_code is None:
            return True

        # Server errors are retryable
        if error.status_code >= 500:
            return True

        # Rate limiting is retryable
        if error.status_code == 429:
            return True

        # All other errors are non-retryable (auth, quota, token limit, bad request)
        return False

    def _call_llm_api(self, sttf_text: str, retry_count: int = 0) -> str:
        """Call LLM API without retry logic (internal method).

        Args:
            sttf_text: Complete STTF text with [Px.By] markers
            retry_count: Current retry attempt (for logging)

        Returns:
            Raw Mermaid mindmap string

        Raises:
            LLMServiceError: On API failures or invalid responses
        """
        if not sttf_text.strip():
            raise LLMServiceError("STTF text cannot be empty")

        # Inject STTF into prompt template
        prompt = MINDMAP_PROMPT_TEMPLATE.format(sttf_full_text=sttf_text)

        logger.info(f"Calling LLM API (attempt {retry_count + 1}): model={self.model}, input_size={len(sttf_text)} chars")

        try:
            start_time = time.time()
            
            # Use OpenAI client for chat completion
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            latency = time.time() - start_time
            logger.info(f"LLM API response: latency={latency:.2f}s")

            # Extract content from response
            try:
                # Debug: log response type and first 200 chars
                logger.debug(f"Response type: {type(response)}")
                logger.debug(f"Response preview: {str(response)[:200]}")
                
                content = response.choices[0].message.content
                if not content or not content.strip():
                    raise LLMServiceError(
                        "Empty response from LLM",
                        response_body=str(response)
                    )
                
                mermaid_text = self._extract_mermaid_from_content(content)
                logger.info(f"Generated mindmap: size={len(mermaid_text)} chars")
                return mermaid_text

            except (IndexError, AttributeError) as e:
                # If response is a string (HTML error page), raise immediately
                if isinstance(response, str):
                    raise LLMServiceError(
                        "API returned HTML error page instead of JSON",
                        response_body=response[:500]
                    )
                raise LLMServiceError(
                    f"Failed to parse API response: {e}",
                    response_body=str(response)[:500]
                )

        except APITimeoutError as e:
            raise LLMServiceError(
                f"Request timeout after {self.timeout}s",
                response_body=str(e)
            )

        except RateLimitError as e:
            raise LLMServiceError(
                f"Rate limit exceeded: {e}",
                status_code=429,
                response_body=str(e)
            )

        except AuthenticationError as e:
            raise LLMServiceError(
                "Authentication failed. Check your LLM_API_KEY in .env",
                status_code=401,
                response_body=str(e)
            )

        except APIError as e:
            # Generic API error - extract status code if available
            status_code = getattr(e, 'status_code', None)
            error_body = str(e)
            
            # Check if error body contains HTML (proxy returning error page)
            if '<html' in error_body.lower() or '<!doctype' in error_body.lower():
                raise LLMServiceError(
                    "API proxy returned HTML error page. Check proxy configuration and API endpoint",
                    status_code=status_code,
                    response_body=error_body[:500]
                )
            
            raise LLMServiceError(
                f"API error: {e}",
                status_code=status_code,
                response_body=error_body[:500]
            )

        except (ValueError, KeyError) as e:
            # JSON parsing errors - likely HTML response
            raise LLMServiceError(
                "Invalid JSON response from API. Proxy may be misconfigured or returning error page",
                response_body=str(e)[:500]
            )

        except Exception as e:
            # Catch any other unexpected errors
            error_msg = str(e)
            # Check if it's an HTML response
            if '<html' in error_msg.lower() or '<!doctype' in error_msg.lower():
                raise LLMServiceError(
                    "API returned HTML instead of JSON. Check LLM_BASE_URL and proxy configuration",
                    response_body=error_msg[:500]
                )
            raise LLMServiceError(
                f"Unexpected error: {e}",
                response_body=error_msg[:500]
            )


    def _extract_mermaid_from_content(self, content: str) -> str:
        """Extract Mermaid code from LLM response content.

        Args:
            content: Text content from LLM response

        Returns:
            Extracted Mermaid text

        Raises:
            LLMServiceError: If content is empty or invalid
        """
        if not content or not content.strip():
            raise LLMServiceError("Empty response from LLM")

        # Extract Mermaid from code block if present
        # Pattern: ```mermaid\n...\n``` or ```\n...\n```
        code_block_match = re.search(r'```(?:mermaid)?\s*\n(.*?)\n```', content, re.DOTALL)
        if code_block_match:
            return code_block_match.group(1).strip()

        # No code block, assume entire content is Mermaid
        return content.strip()



    def __del__(self):
        """Cleanup OpenAI client on deletion."""
        if hasattr(self, 'client'):
            self.client.close()
