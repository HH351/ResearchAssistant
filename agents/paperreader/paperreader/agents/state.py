"""State model for PDF to Mindmap workflow.

This module defines the Pydantic state model used by LangGraph to track
workflow progress through all phases:

- Phase 1 (MinerU API): PDF submission and polling
- Phase 2 (Parsing): JSON parsing, STTF generation, source mapping
- Phase 4 (LLM): JSON mindmap generation with auto-enrichment
- Error tracking: retry counters

State progresses through these stages:
1. Initial: pdf_source provided
2. After submission: task_id or batch_id populated
3. After polling: root_raw and root populated
4. After STTF: sttf_full_text and source_map populated
5. After LLM: mindmap_json populated (with level and original_text enrichment)
"""

from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from paperreader.parsers.pdf_structures import Root


class MindmapState(BaseModel):
    """Pydantic state model for PDF to Mindmap workflow.

    This model tracks workflow progress through Phase 1-4 operations,
    enabling LangGraph state management with type safety and validation.
    """

    # Input field (required)
    pdf_source: str = Field(
        ...,
        description="PDF source: URL (http/https) or local file path. Used in Phase 1 to determine submission workflow."
    )

    # Temporary file tracking for cleanup
    temp_download_path: Optional[Path] = Field(
        default=None,
        description="Temporary file path for downloaded PDFs. When pdf_source is a URL, the PDF is downloaded to this temporary location and must be cleaned up after processing completes or fails."
    )

    # Phase 1: MinerU API tracking
    task_id: Optional[str] = Field(
        default=None,
        description="Phase 1: MinerU task ID from URL submission workflow."
    )

    batch_id: Optional[str] = Field(
        default=None,
        description="Phase 1: MinerU batch ID from file upload workflow."
    )

    root_raw: Optional[dict] = Field(
        default=None,
        description="Phase 1: Raw MinerU JSON response after polling completion."
    )

    # Phase 2: Parsing outputs
    root: Optional[Root] = Field(
        default=None,
        description="Phase 2: Parsed Root dataclass with fixed block indexes."
    )

    sttf_full_text: Optional[str] = Field(
        default=None,
        description="Phase 2: Complete STTF text with [Px.By] markers for all blocks."
    )

    source_map: Optional[Dict[str, Dict]] = Field(
        default=None,
        description="Phase 2: Source mapping dictionary for O(1) SourceID lookup. Keys are 'P1.B1' format, values contain text, page, bbox, type."
    )

    # Phase 4: LLM output (final)
    mindmap_json: Optional[dict] = Field(
        default=None,
        description="Phase 4: JSON mindmap (final output). LLM generates minimal JSON (title, source_id, children), then auto-enriched with level and original_text fields."
    )

    # Error tracking

    retries: int = Field(
        default=0,
        description="Error tracking: Retry counter for retryable errors (MinerUServiceError). Max 3 retries."
    )

    model_config = {"arbitrary_types_allowed": True}  # Allow Root dataclass


class SummaryState(BaseModel):
    """Pydantic state model for text summarization workflow.

    This model tracks the workflow progress for generating stylized summaries
    of arbitrary text content. Supports three distinct writing styles optimized for
    different audiences and use cases.

    Workflow stages:
    1. Initial: text and style provided by user
    2. After agent.run(): summary and metadata populated (success path)
    3. Error path: error field populated if generation fails

    Style descriptions:
    - "blog": Conversational, engaging tone suitable for general audiences
    - "beginner": Beginner-friendly explanations avoiding technical jargon
    - "professional": Formal academic style with precise terminology
    """

    # Input fields (required)
    text: str = Field(
        ...,
        description="Text content to summarize (10-200000 characters).",
        min_length=10,
        max_length=200000
    )

    style: Literal["blog", "beginner", "professional"] = Field(
        ...,
        description="Summary style: 'blog' (conversational), 'beginner' (simple), 'professional' (academic)"
    )

    language: str = Field(
        default="zh",
        description="Output language code. Ignored - always outputs Chinese."
    )

    figures: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Figure metadata for visual summary. Each dict: {figure_number, image_url, caption, page_number}"
    )

    # Output fields (populated by agent)
    summary: Optional[str] = Field(
        default=None,
        description="Generated summary text in the specified style and language."
    )

    metadata: Optional[dict] = Field(
        default=None,
        description="Generation metadata: {timestamp, original_length, summary_length, llm_model, tokens_used}"
    )

    # Error tracking
    error: Optional[str] = Field(
        default=None,
        description="Error message if generation failed."
    )
