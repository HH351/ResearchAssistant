"""
Search Router - FastAPI endpoints for paper search via search agent.
Provides validation layer and history logging for search operations.
"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel, Field

import sys
sys.path.append('..')
from database import get_db
from models import User, SearchHistory
from auth import get_current_user, auth_integral_consume
from config import settings
from dependencies import get_search_service
from services.search_service import SearchService
from services.task_queue import QueueFullError
from services.dedup_cache import DedupCache
from schemas import PaperSearchResult, TaskStatus
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Search"])


# Request models
class SearchRequest(BaseModel):
    """Request model for paper search"""
    query: str = Field(..., min_length=3, description="Search query (minimum 3 characters)")
    limit: Optional[int] = Field(None, ge=1, le=100, description="Maximum results (1-100)")
    workspace_id: Optional[str] = Field(None, description="Optional workspace ID for history logging")


class SearchResponse(BaseModel):
    """Response model for search results"""
    query: str
    count: int
    results: List[PaperSearchResult]


class CreateTaskResponse(BaseModel):
    """Response model for task creation"""
    task_id: str
    query: str


@router.post("/search/tasks", response_model=CreateTaskResponse, status_code=202)
async def create_search_task(
    request: SearchRequest,
    current_user: User = Depends(get_current_user),
    auth_result: dict = Depends(auth_integral_consume(event_value=settings.PHOTON_COST_SEARCH)),
    search_service: SearchService = Depends(get_search_service)
):
    """
    Create an async search task without waiting for completion.

    Args:
        request: SearchRequest with query and optional limit
        current_user: Authenticated user from cookie
        search_service: SearchService instance

    Returns:
        CreateTaskResponse with task_id and query (HTTP 202 Accepted)
        When queue is enabled, may include queue_position in response body

    Raises:
        HTTPException 400: Query validation failed
        HTTPException 503: Search service unavailable or queue full
    """
    # Pre-request validation
    if len(request.query.strip()) < 3:
        raise HTTPException(
            status_code=400,
            detail="Query too short. Please provide at least 3 characters."
        )

    # Use default limit if not specified
    limit = request.limit if request.limit else settings.DEFAULT_PAPER_COUNT

    try:
        # Check if task queue is enabled
        if settings.ENABLE_TASK_QUEUE:
            return await _submit_search_via_queue(
                query=request.query,
                limit=limit,
                user_id=current_user.user_id
            )

        # Direct submission (queue disabled)
        task_id = await search_service.create_task_async(
            query=request.query,
            limit=limit
        )

        logger.info(f"Created search task: task_id={task_id}, user={current_user.user_id}")

        return CreateTaskResponse(
            task_id=task_id,
            query=request.query
        )

    except QueueFullError:
        # Return 503 with Retry-After header when queue is full
        return JSONResponse(
            status_code=503,
            content={
                "detail": "服务繁忙，请稍后重试",
                "retry_after": 30,
                "message": "当前搜索任务队列已满，请30秒后重试"
            },
            headers={"Retry-After": "30"}
        )
    except Exception as e:
        # Log error and return user-friendly message
        error_msg = str(e)

        # Check for specific error types
        if "connect" in error_msg.lower():
            raise HTTPException(
                status_code=503,
                detail="Search service is currently unavailable. Please try again later."
            )
        else:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to create search task: {error_msg}"
            )


async def _submit_search_via_queue(
    query: str,
    limit: int,
    user_id: str
) -> CreateTaskResponse:
    """Submit search task via queue system."""
    from services.task_queue_manager import get_queue_manager

    queue_manager = get_queue_manager()

    # Use query hash as resource_id for deduplication
    query_hash = DedupCache.hash_query(query)

    # Submit to queue
    result = await queue_manager.submit(
        task_type="search",
        user_id=user_id,
        resource_id=query_hash,
        params={
            "query": query,
            "limit": limit
        }
    )

    logger.info(f"Search task submitted to queue: task_id={result.task_id}, position={result.queue_position}")

    # Return response - note: CreateTaskResponse may not have queue fields
    # The frontend can poll /search/tasks/{task_id} to get queue position
    return CreateTaskResponse(
        task_id=result.task_id,
        query=query
    )


@router.post("/search", response_model=SearchResponse)
async def search_papers(
    request: SearchRequest,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    search_service: SearchService = Depends(get_search_service),
    db: Session = Depends(get_db)
):
    """
    Search for academic papers using natural language query.

    Args:
        request: SearchRequest with query and optional limit
        current_user: Authenticated user from cookie
        search_service: SearchService instance
        db: Database session (for future history logging)

    Returns:
        SearchResponse with query, count, and results

    Raises:
        HTTPException 400: Query validation failed
        HTTPException 503: Search service unavailable
    """
    # Pre-request validation
    if len(request.query.strip()) < 3:
        raise HTTPException(
            status_code=400,
            detail="Query too short. Please provide at least 3 characters."
        )

    # Use default limit if not specified
    limit = request.limit if request.limit else settings.DEFAULT_PAPER_COUNT

    try:
        # Execute search via search agent service
        papers = await search_service.search_papers(
            query=request.query,
            limit=limit
        )

        # Log search history if workspace_id provided
        if request.workspace_id:
            try:
                search_log = SearchHistory(
                    user_id=current_user.id,
                    workspace_id=request.workspace_id,
                    query=request.query,
                    result_count=len(papers)
                )
                db.add(search_log)
                db.commit()
                logger.info(f"Search history logged: user={current_user.user_id}, query='{request.query[:50]}...'")
            except Exception as e:
                logger.warning(f"Failed to log search history: {e}")
                db.rollback()
                # Don't fail the search if logging fails

        return SearchResponse(
            query=request.query,
            count=len(papers),
            results=papers
        )

    except Exception as e:
        # Log error and return user-friendly message
        error_msg = str(e)

        # Check for specific error types
        if "connect" in error_msg.lower():
            raise HTTPException(
                status_code=503,
                detail="Search service is currently unavailable. Please try again later."
            )
        elif "timeout" in error_msg.lower():
            raise HTTPException(
                status_code=504,
                detail="Search request timed out. Please try a simpler query."
            )
        elif "failed" in error_msg.lower():
            raise HTTPException(
                status_code=500,
                detail="Search task failed. Please try again or simplify your query."
            )
        else:
            raise HTTPException(
                status_code=500,
                detail=f"Search failed: {error_msg}"
            )


@router.get("/search/tasks/{task_id}")
async def get_search_task_status(
    task_id: str,
    current_user: User = Depends(get_current_user),
    # auth_result: dict = Depends(auth_integral_consume()),
    search_service: SearchService = Depends(get_search_service)
):
    """
    Get status and progress of a search task.

    Args:
        task_id: UUID of the search task
        current_user: Authenticated user from cookie
        search_service: SearchService instance

    Returns:
        TaskStatus with current state and progress
        When queue is enabled, may include queue_position and estimated_wait_seconds

    Raises:
        HTTPException 404: Task not found or expired
        HTTPException 500: Failed to retrieve task status
    """
    try:
        # Check if this is a queue task (starts with "task_")
        if settings.ENABLE_TASK_QUEUE and task_id.startswith("task_"):
            from services.task_queue_manager import get_queue_manager

            queue_manager = get_queue_manager()
            queue_status = await queue_manager.get_status(task_id)

            if queue_status:
                response = {
                    "task_id": task_id,
                    "status": queue_status.status,
                    "message": queue_status.message
                }

                # Include queue position if still queued
                if queue_status.queue_position is not None:
                    response["queue_position"] = queue_status.queue_position
                if queue_status.estimated_wait_seconds is not None:
                    response["estimated_wait_seconds"] = queue_status.estimated_wait_seconds

                # If completed, include search task_id
                if queue_status.result:
                    search_task_id = queue_status.result.get('search_task_id')
                    if search_task_id:
                        response["search_task_id"] = search_task_id

                # If failed, include error
                if queue_status.error:
                    response["error"] = queue_status.error

                return response

        # Query search agent directly
        task_status = await search_service.get_task_status(task_id)
        return task_status

    except Exception as e:
        error_msg = str(e)

        # Check for 404 from search agent
        if "404" in error_msg or "not found" in error_msg.lower():
            raise HTTPException(
                status_code=404,
                detail=f"Search task not found or expired: {task_id}"
            )
        else:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to retrieve task status: {error_msg}"
            )
