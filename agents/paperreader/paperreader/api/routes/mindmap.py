"""Mindmap API routes for PDF-to-mindmap conversion."""

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from paperreader.api.dependencies import get_task_manager
from paperreader.api.models import (
    ErrorResponse,
    PdfUrlRequest,
    TaskStatus,
    TaskStatusResponse,
    TaskSubmitResponse,
)
from paperreader.config import settings
from paperreader.utils.logging_config import setup_logging

setup_logging()
logger = logging.getLogger(__name__)

router = APIRouter()


def validate_pdf_file(file: UploadFile) -> None:
    """Validate uploaded PDF file.

    Args:
        file: UploadFile object

    Raises:
        HTTPException: If file is invalid
    """
    # Check Content-Type
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=ErrorResponse(
                error="invalid_file_type",
                message=f"Invalid file type: {file.content_type}. Only PDF files are accepted.",
            ).model_dump(),
        )

    # Check file size (by reading content)
    content = file.file.read()
    file.file.seek(0)  # Reset file pointer

    if len(content) > settings.api_max_file_size:
        max_size_mb = settings.api_max_file_size // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=ErrorResponse(
                error="file_too_large",
                message=f"File size exceeds limit of {max_size_mb}MB",
            ).model_dump(),
        )


def save_upload_file(upload_file: UploadFile, destination: Path) -> None:
    """Save uploaded file to destination.

    Args:
        upload_file: UploadFile object
        destination: Destination file path
    """
    try:
        with destination.open("wb") as buffer:
            content = upload_file.file.read()
            buffer.write(content)
    finally:
        upload_file.file.close()


@router.post(
    "/mindmap/upload",
    response_model=TaskSubmitResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        413: {"model": ErrorResponse, "description": "File too large"},
        422: {"model": ErrorResponse, "description": "Invalid file"},
    },
)
async def upload_pdf(
    file: UploadFile = File(..., description="PDF file to process"),
    task_manager=Depends(get_task_manager),
):
    """Upload PDF file for mindmap generation.

    Args:
        file: PDF file uploaded via multipart/form-data
        task_manager: Task manager dependency

    Returns:
        Task submission response with task_id
    """
    # Validate file
    validate_pdf_file(file)

    # Save file to temp directory
    temp_file = Path(settings.upload_temp_dir) / f"{Path(file.filename).name}"
    save_upload_file(file, temp_file)

    # Submit task
    task_id = task_manager.submit_task(str(temp_file), is_url=False)

    return TaskSubmitResponse(
        task_id=task_id,
        status=TaskStatus.PENDING,
        message="File uploaded successfully. Use GET /api/v1/tasks/{task_id} to check status.",
    )


@router.post(
    "/mindmap/url",
    response_model=TaskSubmitResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid URL"},
    },
)
async def submit_pdf_url(
    request: PdfUrlRequest,
    task_manager=Depends(get_task_manager),
):
    """Submit PDF URL for mindmap generation.

    Args:
        request: PDF URL request body
        task_manager: Task manager dependency

    Returns:
        Task submission response with task_id
    """
    # Validate URL by checking scheme
    url_str = str(request.url)
    if not (url_str.startswith("http://") or url_str.startswith("https://")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error="invalid_url",
                message="URL must use http or https scheme",
            ).model_dump(),
        )

    # Submit task
    task_id = task_manager.submit_task(url_str, is_url=True)

    return TaskSubmitResponse(
        task_id=task_id,
        status=TaskStatus.PENDING,
        message="URL submitted successfully. Use GET /api/v1/tasks/{task_id} to check status.",
    )


@router.get(
    "/tasks/{task_id}",
    response_model=TaskStatusResponse,
    response_model_exclude_none=True,
    responses={
        404: {"model": ErrorResponse, "description": "Task not found"},
    },
)
async def get_task_status(
    task_id: str,
    detail: str = Query("basic", enum=["basic", "full"], description="Response detail level"),
    task_manager=Depends(get_task_manager),
):
    """Get task status and results.

    Args:
        task_id: Task identifier
        detail: Response detail level (basic or full)
        task_manager: Task manager dependency

    Returns:
        Task status response
    """
    # Remove leading/trailing whitespace (including newlines) from task_id
    # This handles cases where task_id is copied with extra whitespace
    task_id = task_id.strip()

    task = task_manager.get_task(task_id)
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(error="task_not_found", message=f"Task {task_id} not found").model_dump(),
        )

    # Create response based on detail level
    data = task.model_dump()

    if detail == "basic":
        # Remove detailed fields for basic response
        data["mindmap_json"] = None
        data["source_map"] = None
        data["validation_report"] = None
        data["pdf_metadata"] = None

    return TaskStatusResponse(**data)
