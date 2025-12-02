"""Pydantic models for API request/response handling."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, HttpUrl


class TaskStatus(str, Enum):
    """Task status enumeration."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class PdfUrlRequest(BaseModel):
    """Request model for PDF URL submission."""

    url: HttpUrl = Field(..., description="PDF URL to process")


class TaskSubmitResponse(BaseModel):
    """Response model for task submission (upload or URL)."""

    task_id: str = Field(..., description="Unique task identifier")
    status: TaskStatus = Field(..., description="Current task status")
    message: str = Field(..., description="Status message")


class FigureInfo(BaseModel):
    """Figure metadata extracted from PDF."""

    figure_number: int = Field(..., description="Sequential figure number (1-based)")
    image_path: str = Field(..., description="Relative path to image file")
    caption: Optional[str] = Field(None, description="Figure caption if available")
    page_number: int = Field(..., description="Page number where figure appears (0-based)")


class MindmapSummary(BaseModel):
    """Summary information about generated mindmap."""

    node_count: int = Field(..., description="Total number of nodes in mindmap")
    max_depth: int = Field(..., description="Maximum depth of mindmap tree")
    has_validation_errors: bool = Field(..., description="Whether validation found issues")


class ValidationReportSummary(BaseModel):
    """Summary of validation report."""

    is_valid: bool = Field(..., description="Whether mindmap passed validation")
    error_count: int = Field(..., description="Number of validation errors")
    warning_count: int = Field(..., description="Number of validation warnings")


class TaskStatusResponse(BaseModel):
    """Response model for task status query."""

    task_id: str = Field(..., description="Unique task identifier")
    status: TaskStatus = Field(..., description="Current task status")
    created_at: datetime = Field(..., description="Task creation timestamp")
    completed_at: Optional[datetime] = Field(None, description="Task completion timestamp")
    message: Optional[str] = Field(None, description="Status or error message")

    # Basic format fields (always included when available)
    mindmap_summary: Optional[Dict[str, Any]] = Field(None, description="Mindmap summary")
    validation_summary: Optional[Dict[str, Any]] = Field(
        None, description="Validation summary"
    )

    # Detailed format fields (only included when detail=full)
    mindmap_json: Optional[Dict[str, Any]] = Field(None, description="Full mindmap tree structure")
    source_map: Optional[Dict[str, Any]] = Field(None, description="Source ID to content mapping")
    validation_report: Optional[Dict[str, Any]] = Field(None, description="Full validation report")
    pdf_metadata: Optional[Dict[str, Any]] = Field(None, description="PDF metadata")
    figures: Optional[List[Dict[str, Any]]] = Field(None, description="Extracted figure metadata")


class ErrorResponse(BaseModel):
    """Error response model."""

    error: str = Field(..., description="Error type or code")
    message: str = Field(..., description="Human-readable error message")
    detail: Optional[str] = Field(None, description="Additional error details")


class SummaryRequest(BaseModel):
    """Request model for text summary generation.

    Note: Text exceeding 200000 characters will be auto-truncated to first 200000 chars.
    """

    text: str = Field(
        ...,
        min_length=10,
        description="Text to summarize (min 10 characters, auto-truncated if >200000)",
    )
    style: Literal["blog", "beginner", "professional"] = Field(
        ...,
        description="Writing style for summary: blog (conversational), beginner (simple), professional (formal)",
    )
    language: str = Field(
        "zh",
        description="Output language. Ignored - always outputs Chinese.",
    )
    figures: Optional[List[Dict[str, Any]]] = Field(
        None,
        description="Figure metadata for visual summary. Each dict: {figure_number, image_url, caption, page_number}",
    )


class SummaryResponse(BaseModel):
    """Response model for summary generation."""

    summary: str = Field(..., description="Generated summary text")
    metadata: Dict[str, Any] = Field(..., description="Generation metadata (timestamp, lengths, model, tokens)")
    error: Optional[str] = Field(None, description="Error message if generation failed")
