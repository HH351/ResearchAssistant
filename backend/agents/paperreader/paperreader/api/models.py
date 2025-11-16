"""Pydantic models for API request/response handling."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional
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


class ErrorResponse(BaseModel):
    """Error response model."""

    error: str = Field(..., description="Error type or code")
    message: str = Field(..., description="Human-readable error message")
    detail: Optional[str] = Field(None, description="Additional error details")
