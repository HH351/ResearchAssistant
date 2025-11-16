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

from typing import Dict, Optional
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
