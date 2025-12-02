"""Summary API routes for text summarization with SSE streaming."""

import json
import logging

from fastapi import APIRouter, status
from fastapi.responses import StreamingResponse

from paperreader.agents.summary_agent import SummaryAgent
from paperreader.agents.state import SummaryState
from paperreader.api.models import SummaryRequest
from paperreader.utils.logging_config import setup_logging

setup_logging()
logger = logging.getLogger(__name__)

router = APIRouter()


async def generate_sse_events(agent: SummaryAgent, state: SummaryState):
    """Generate Server-Sent Events for streaming summary generation.

    Yields SSE-formatted messages for each event from the agent's streaming workflow.

    Args:
        agent: SummaryAgent instance to generate summary.
        state: SummaryState with text and style populated.

    Yields:
        str: SSE-formatted event strings in the format:
             event: <event_type>
             data: <json_data>
    """
    try:
        for event in agent.run_stream(state):
            event_type = event["event"]
            event_data = event["data"]

            # Format as Server-Sent Events
            yield f"event: {event_type}\n"
            yield f"data: {json.dumps(event_data, ensure_ascii=False)}\n\n"

    except Exception as e:
        # Catch any unexpected errors during streaming
        logger.exception(f"Unexpected error in SSE generator: {e}")
        yield f"event: error\n"
        yield f'data: {json.dumps({"error": "internal_error", "message": "An unexpected error occurred"}, ensure_ascii=False)}\n\n'


@router.post(
    "/summary",
    status_code=status.HTTP_200_OK,
    response_class=StreamingResponse,
)
async def generate_summary_stream(request: SummaryRequest):
    """Generate stylized bilingual summary with real-time streaming.

    This endpoint provides Server-Sent Events (SSE) streaming for summary generation,
    enabling real-time feedback as the summary is being generated.

    Automatically detects input language and generates summaries in the same language:
    - Chinese input -> Chinese output
    - English input -> English output

    **Input text length**: 10-200000 characters
    - Text exceeding 200000 characters will be automatically truncated

    **SSE Event Types:**

    1. **status** - Progress updates during workflow
    2. **chunk** - Streaming text chunks as summary is generated
    3. **complete** - Final event with full summary and metadata
    4. **error** - Error occurred during generation

    Args:
        request: SummaryRequest with text, style, and optional language

    Returns:
        StreamingResponse: SSE stream with events as summary is generated
    """
    logger.info(f"Received streaming summary request: style={request.style}, text_length={len(request.text)}, figures_count={len(request.figures) if request.figures else 0}")
    if request.figures:
        logger.info(f"Figures received: {request.figures[:2]}...")  # Log first 2 figures

    # Auto-truncate text if exceeds 200000 characters
    text = request.text
    if len(text) > 200000:
        logger.warning(f"Input text length {len(text)} exceeds 200000 chars, truncating to first 200000 characters")
        text = text[:200000]

    # Create SummaryState from request
    state = SummaryState(
        text=text,
        style=request.style,
        language=request.language,
        figures=request.figures,
    )

    # Initialize agent
    agent = SummaryAgent()

    # Return SSE streaming response
    return StreamingResponse(
        generate_sse_events(agent, state),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        }
    )
