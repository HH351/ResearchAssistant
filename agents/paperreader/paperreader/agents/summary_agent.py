"""Summary Agent for generating stylized bilingual text summaries.

This module provides SummaryAgent, an independent agent that generates text summaries
in three distinct writing styles using LLM-powered generation. Supports both Chinese
and English input/output with automatic language detection.

Supported Styles:
- "blog": Conversational, engaging tone for general audiences
- "beginner": Beginner-friendly explanations avoiding technical jargon
- "professional": Formal academic style with precise terminology

Example Usage:
    >>> from paperreader.agents.summary_agent import SummaryAgent
    >>> from paperreader.agents.state import SummaryState
    >>>
    >>> state = SummaryState(
    ...     text="Deep learning is a branch of machine learning...",
    ...     style="blog"
    ... )
    >>>
    >>> agent = SummaryAgent()
    >>> result = agent.run(state)
    >>>
    >>> print(result.summary)
    >>> print(result.metadata)
"""

import logging
import time
from datetime import datetime
from typing import Optional

from openai import OpenAI, APIError

from paperreader.agents.state import SummaryState
from paperreader.config import settings

# Module-level logger
logger = logging.getLogger(__name__)


# ============================================================================
# Style-Specific System Prompts
# ============================================================================

# Blog Style (Chinese)
BLOG_STYLE_SYSTEM_PROMPT = """你是一位善于用通俗易懂、生动有趣的语言写作的博客作者。

你的任务是为读者创作易于理解且引人入胜的总结。你的写作风格应该：

1. **通俗易懂**：避免过度使用专业术语，如果必须使用，请用简单的比喻或例子解释
2. **生动有趣**：使用生动的描述和恰当的比喻，让内容更有画面感
3. **轻松幽默**：保持轻松愉快的语气，适当运用幽默元素
4. **贴近生活**：将抽象概念与日常生活场景联系起来，增强共鸣

请用博客风格总结用户提供的内容，确保：
- 保留核心信息和关键观点
- 使用第二人称或第一人称，增强互动感
- 段落简短，易于阅读
- 用中文输出，字数适中（150-300字）"""

# Beginner Style (Chinese)
BEGINNER_STYLE_SYSTEM_PROMPT = """你是一位耐心的导师，擅长用最简单明了的语言向初学者解释复杂概念。

你的任务是为零基础的读者创作易懂的总结。你的写作风格应该：

1. **简单明了**：使用最基础的词汇，避免任何专业术语
2. **循序渐进**：按照逻辑顺序展开，从简单到复杂
3. **耐心解释**：对关键概念提供详细说明，确保初学者能理解
4. **类比举例**：大量使用日常生活中的类比和具体例子

请用适合初学者的语言总结用户提供的内容，确保：
- 没有任何难懂的术语，或将术语替换为通俗表达
- 使用"比如说"、"简单来说"等引导语
- 强调"为什么"和"有什么用"
- 用中文输出，字数适中（200-350字）"""

# Professional Style (Chinese)
PROFESSIONAL_STYLE_SYSTEM_PROMPT = """你是一位专业的学术研究者，擅长用准确、严谨的学术语言总结专业内容。

你的任务是为专业人士创作高质量的学术总结。你的写作风格应该：

1. **准确严谨**：使用精确的专业术语，确保表述准确无歧义
2. **专业规范**：遵循学术写作规范，保持客观中立的语气
3. **逻辑清晰**：层次分明，论述结构严谨
4. **信息密集**：高效传达关键信息，避免冗余表述

请用专业的学术语言总结用户提供的内容，确保：
- 使用标准的学术术语和表达方式
- 保持第三人称客观叙述
- 突出核心论点、方法和结论
- 用中文输出，字数适中（150-300字）"""

# English Style Prompts
# ============================================================================

# Blog Style (English)
BLOG_STYLE_SYSTEM_PROMPT_EN = """You are a skilled blog writer who excels at using clear, engaging, and vivid language.

Your task is to create summaries that are easy to understand and captivating for readers. Your writing style should be:

1. **Clear and Accessible**: Avoid excessive jargon; when technical terms are necessary, explain them with simple analogies or examples
2. **Vivid and Engaging**: Use vivid descriptions and appropriate metaphors to make the content more visual
3. **Light and Humorous**: Maintain a relaxed and pleasant tone, with appropriate touches of humor
4. **Relatable**: Connect abstract concepts to everyday scenarios to enhance resonance

Please summarize the user's content in blog style, ensuring:
- Core information and key points are preserved
- Use second or first person to enhance interactivity
- Keep paragraphs short and easy to read
- Output in English, moderate length (150-300 words)"""

# Beginner Style (English)
BEGINNER_STYLE_SYSTEM_PROMPT_EN = """You are a patient teacher who excels at explaining complex concepts in the simplest possible language for beginners.

Your task is to create summaries that are understandable for readers with zero background. Your writing style should be:

1. **Simple and Clear**: Use the most basic vocabulary, avoiding any technical jargon
2. **Progressive**: Present information in logical order, from simple to complex
3. **Patient**: Provide detailed explanations for key concepts, ensuring beginners can follow
4. **Analogies and Examples**: Use abundant real-life analogies and concrete examples

Please summarize the user's content in beginner-friendly language, ensuring:
- No difficult terminology, or replace terms with plain expressions
- Use phrases like "for example", "simply put" as guides
- Emphasize "why" and "what's the benefit"
- Output in English, moderate length (200-350 words)"""

# Professional Style (English)
PROFESSIONAL_STYLE_SYSTEM_PROMPT_EN = """You are a professional academic researcher who excels at summarizing content with precise, rigorous academic language.

Your task is to create high-quality academic summaries for professionals. Your writing style should be:

1. **Accurate and Rigorous**: Use precise professional terminology, ensuring accurate and unambiguous expression
2. **Professional Standards**: Follow academic writing conventions, maintaining an objective and neutral tone
3. **Clear Logic**: Well-structured with rigorous argumentation
4. **Information Dense**: Efficiently convey key information, avoiding redundancy

Please summarize the user's content in professional academic language, ensuring:
- Use standard academic terminology and expressions
- Maintain third-person objective narration
- Highlight core arguments, methods, and conclusions
- Output in English, moderate length (150-300 words)"""

# Style mapping dictionary for runtime lookup: {style: prompt}
# Note: Always output Chinese - language parameter is ignored
STYLE_PROMPTS = {
    "blog": BLOG_STYLE_SYSTEM_PROMPT,
    "beginner": BEGINNER_STYLE_SYSTEM_PROMPT,
    "professional": PROFESSIONAL_STYLE_SYSTEM_PROMPT
}

# Visual instruction suffix for image-text summaries
VISUAL_INSTRUCTION_SUFFIX = """
---
【图文要求】
以下是论文中可用的Figure列表：
{figure_list}

请在总结中引用2-4张最能说明论文核心内容的Figure，使用以下Markdown格式：
![Figure X: 图片说明]({image_url})

图片应自然穿插在相关段落中，每张图片后需有对应的中文解释。
"""


class SummaryAgent:
    """Agent for generating stylized bilingual summaries of text content.

    This agent orchestrates the complete workflow for text summarization:
    1. Validate input (text length, style parameter)
    2. Auto-detect language from input text (Chinese vs English)
    3. Construct style and language-specific prompts
    4. Call LLM API for summary generation
    5. Extract and clean summary text
    6. Enrich with metadata (timestamp, lengths, token usage)

    Supported Languages:
        - Chinese (zh): Auto-detected when >30% CJK characters
        - English (en): Default for non-Chinese text

    Attributes:
        llm_client: OpenAI client for LLM API calls. Can be injected for testing.
    """

    def __init__(self, llm_client: Optional[OpenAI] = None):
        """Initialize SummaryAgent with optional LLM client.

        Args:
            llm_client: Optional OpenAI client for LLM API calls.
                       If None, creates client from settings.
        """
        if llm_client is None:
            # Create OpenAI client from settings
            self.llm_client = OpenAI(
                api_key=settings.llm_api_key,
                base_url=settings.llm_base_url
            )
        else:
            self.llm_client = llm_client

        logger.info("SummaryAgent initialized with LLM client")

    def _validate_input(self, state: SummaryState) -> None:
        """Validate input state before processing.

        Args:
            state: SummaryState to validate.

        Raises:
            ValueError: If text is empty after stripping or style is invalid.
        """
        # Check text is not empty (after stripping whitespace)
        text_stripped = state.text.strip()
        if not text_stripped:
            logger.error("Validation failed: text is empty after stripping")
            raise ValueError("Text cannot be empty or whitespace-only")

        # Style validation is handled by Pydantic Literal type, but double-check
        valid_styles = ["blog", "beginner", "professional"]
        if state.style not in valid_styles:
            logger.error(f"Validation failed: invalid style '{state.style}'")
            raise ValueError(f"Style must be one of {valid_styles}, got '{state.style}'")

        logger.debug(f"Input validation passed: text_length={len(state.text)}, style={state.style}")

    def _build_prompts(self, state: SummaryState) -> tuple[str, str]:
        """Build style-specific prompts for LLM generation.

        Args:
            state: SummaryState with text, style, and optional figures populated.

        Returns:
            Tuple of (system_prompt, user_prompt).
        """
        # Always use Chinese - ignore language parameter
        state.language = "zh"

        # Retrieve base system prompt from STYLE_PROMPTS mapping
        system_prompt = STYLE_PROMPTS[state.style]

        # Append figure instructions if figures are available
        if state.figures and len(state.figures) > 0:
            # Build figure list for prompt
            figure_list_lines = []
            for fig in state.figures:
                fig_num = fig.get("figure_number", 0)
                caption = fig.get("caption", "无标题")
                image_url = fig.get("image_url", "")
                page = fig.get("page_number", "?")
                figure_list_lines.append(
                    f"- Figure {fig_num} (第{page}页): {caption}\n  URL: {image_url}"
                )
            figure_list_str = "\n".join(figure_list_lines)

            # Append visual instruction suffix to system prompt
            visual_suffix = VISUAL_INSTRUCTION_SUFFIX.format(
                figure_list=figure_list_str,
                image_url="<对应Figure的URL>"
            )
            system_prompt = system_prompt + visual_suffix
            logger.info(f"Added visual instructions with {len(state.figures)} figures")

        # Construct user prompt - always Chinese
        user_prompt = f"""请用中文总结以下内容：

{state.text}

请按照指定风格生成总结，确保输出语言为中文。"""

        logger.debug(f"Prompts built: style={state.style}, has_figures={bool(state.figures)}")

        return system_prompt, user_prompt

    def _call_llm(self, system_prompt: str, user_prompt: str) -> Optional[any]:
        """Call LLM API to generate summary.

        Args:
            system_prompt: System message defining agent role and guidelines.
            user_prompt: User message containing text to summarize.

        Returns:
            OpenAI API response object if successful, None if error occurred.
        """
        try:
            start_time = time.time()

            # Construct messages for OpenAI chat completions API
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]

            # Call OpenAI API with configured parameters
            response = self.llm_client.chat.completions.create(
                model=settings.llm_model,
                messages=messages,
                temperature=0.7,  # Balanced creativity for summary generation
            )

            # Log call duration and token usage
            duration = time.time() - start_time
            tokens_used = getattr(response.usage, 'total_tokens', None) if hasattr(response, 'usage') else None
            logger.info(f"LLM call successful: duration={duration:.2f}s, tokens={tokens_used}")

            return response

        except APIError as e:
            # Catch OpenAI API errors (network, auth, rate limit, etc.)
            logger.error(f"OpenAI API error: {type(e).__name__}: {e}")
            return None
        except Exception as e:
            # Catch any other unexpected errors
            logger.error(f"Unexpected error during LLM call: {type(e).__name__}: {e}")
            return None

    def _build_metadata(self, state: SummaryState, llm_response: any, summary: str) -> dict:
        """Build metadata dictionary with generation details.

        Args:
            state: SummaryState with original text.
            llm_response: OpenAI API response object.
            summary: Generated summary text.

        Returns:
            Dictionary with metadata fields.
        """
        # Extract token usage from response (may be None)
        tokens_used = None
        if llm_response and hasattr(llm_response, 'usage') and llm_response.usage:
            tokens_used = getattr(llm_response.usage, 'total_tokens', None)

        # Build metadata dictionary
        metadata = {
            "timestamp": datetime.now().isoformat(),
            "original_length": len(state.text),
            "summary_length": len(summary),
            "llm_model": settings.llm_model,
            "tokens_used": tokens_used
        }

        logger.debug(f"Metadata built: {metadata}")

        return metadata

    def run(self, state: SummaryState) -> SummaryState:
        """Execute summary generation workflow.

        Args:
            state: SummaryState with text and style populated.

        Returns:
            Updated SummaryState with summary and metadata (success path)
            or error field populated (failure path).

        Raises:
            ValueError: If input validation fails.
        """
        logger.info(f"Starting summary generation: style={state.style}, text_length={len(state.text)}")

        # Step 1: Validate input
        try:
            self._validate_input(state)
        except ValueError as e:
            logger.error(f"Input validation failed: {e}")
            raise

        # Step 2: Build prompts
        system_prompt, user_prompt = self._build_prompts(state)
        logger.debug("Prompts constructed successfully")

        # Step 3: Call LLM
        llm_response = self._call_llm(system_prompt, user_prompt)

        if llm_response is None:
            # LLM call failed - set error and return
            state.error = "LLM API call failed. Please check logs for details."
            logger.error("Summary generation failed: LLM API error")
            return state

        # Step 4: Extract summary from response
        try:
            content = llm_response.choices[0].message.content
            if content is None:
                finish_reason = llm_response.choices[0].finish_reason
                state.error = f"LLM response content is None (finish_reason={finish_reason})."
                logger.error(f"LLM returned None content: finish_reason={finish_reason}")
                return state

            summary = content.strip()

            if not summary:
                state.error = "Empty LLM response"
                logger.warning("LLM returned empty response")
                return state

            state.summary = summary
            logger.info(f"Summary generated successfully: length={len(summary)}")

        except (AttributeError, IndexError) as e:
            state.error = f"Failed to extract summary from LLM response: {e}"
            logger.error(f"Unexpected response structure: {e}")
            return state

        # Step 5: Build and attach metadata
        state.metadata = self._build_metadata(state, llm_response, summary)
        logger.info(f"Workflow completed successfully: style={state.style}")

        return state

    def run_stream(self, state: SummaryState):
        """Execute summary generation workflow with streaming output.

        This generator method yields events during the summary generation process,
        enabling real-time feedback via Server-Sent Events (SSE).

        Yields:
            dict: Event dictionaries with 'event' and 'data' keys:
                - {"event": "status", "data": {"message": "..."}}
                - {"event": "chunk", "data": {"text": "..."}}
                - {"event": "complete", "data": {"summary": "...", "metadata": {...}}}
                - {"event": "error", "data": {"error": "...", "message": "..."}}

        Args:
            state: SummaryState with text and style populated.
        """
        logger.info(f"Starting streaming summary generation: style={state.style}, text_length={len(state.text)}")

        # Step 1: Validate input
        try:
            yield {"event": "status", "data": {"message": "Validating input..."}}
            self._validate_input(state)
        except ValueError as e:
            logger.error(f"Input validation failed: {e}")
            yield {"event": "error", "data": {"error": "validation_error", "message": str(e)}}
            return

        # Step 2: Build prompts (always Chinese output)
        yield {"event": "status", "data": {"message": "Building prompts..."}}
        system_prompt, user_prompt = self._build_prompts(state)
        has_figures = bool(state.figures)
        logger.info(f"Prompts built: style={state.style}, has_figures={has_figures}")
        yield {"event": "status", "data": {"message": f"Style: {state.style}, Figures: {has_figures}"}}

        # Step 3: Call LLM with streaming
        yield {"event": "status", "data": {"message": "Generating summary..."}}

        try:
            start_time = time.time()
            full_summary = ""

            # Construct messages for OpenAI chat completions API
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]

            # Call OpenAI API with streaming enabled
            stream_response = self.llm_client.chat.completions.create(
                model=settings.llm_model,
                messages=messages,
                temperature=0.7,
                stream=True  # Enable streaming
            )

            # Stream chunks to client with character-level buffering for smooth output
            for chunk in stream_response:
                if chunk.choices[0].delta.content:
                    chunk_text = chunk.choices[0].delta.content
                    full_summary += chunk_text

                    # Split large chunk into smaller chunks for smooth streaming
                    chunk_size = settings.streaming_chunk_size
                    for i in range(0, len(chunk_text), chunk_size):
                        mini_chunk = chunk_text[i:i + chunk_size]
                        yield {"event": "chunk", "data": {"text": mini_chunk}}

            # Calculate duration
            duration = time.time() - start_time
            logger.info(f"LLM streaming completed: duration={duration:.2f}s, summary_length={len(full_summary)}")

            # Check for empty summary
            if not full_summary.strip():
                yield {"event": "error", "data": {"error": "empty_response", "message": "LLM returned empty response"}}
                return

            # Build metadata (tokens_used will be None for streaming)
            metadata = {
                "timestamp": datetime.now().isoformat(),
                "original_length": len(state.text),
                "summary_length": len(full_summary),
                "llm_model": settings.llm_model,
                "tokens_used": None  # Not available in streaming mode
            }

            # Yield completion event with full summary and metadata
            yield {
                "event": "complete",
                "data": {
                    "summary": full_summary.strip(),
                    "metadata": metadata
                }
            }

            logger.info(f"Streaming workflow completed successfully: style={state.style}")

        except APIError as e:
            logger.error(f"OpenAI API error during streaming: {type(e).__name__}: {e}")
            yield {"event": "error", "data": {"error": "llm_api_error", "message": f"LLM API call failed: {str(e)}"}}
        except Exception as e:
            logger.error(f"Unexpected error during streaming: {type(e).__name__}: {e}")
            yield {"event": "error", "data": {"error": "internal_error", "message": "An unexpected error occurred"}}
