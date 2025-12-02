"""
Queue Integration - Utilities for integrating task queue with routers.

Provides helper functions and response formatters for queue-enabled endpoints.
"""
import logging
from typing import Any, Dict, Optional, Callable, Awaitable
from fastapi import HTTPException
from fastapi.responses import JSONResponse

from config import settings
from services.task_queue import QueueFullError
from services.task_queue_manager import TaskQueueManager, get_queue_manager, SubmitResult, StatusResult

logger = logging.getLogger(__name__)


def format_queue_response(result: SubmitResult) -> Dict[str, Any]:
    """
    Format SubmitResult for API response.

    Returns dict compatible with existing API contracts, with added queue fields.
    """
    response = {
        "task_id": result.task_id,
        "status": result.status,
        "message": result.message
    }

    if result.queue_position is not None:
        response["queue_position"] = result.queue_position

    if result.estimated_wait_seconds is not None:
        response["estimated_wait_seconds"] = result.estimated_wait_seconds

    return response


def format_status_response(result: StatusResult) -> Dict[str, Any]:
    """
    Format StatusResult for API response.

    Returns dict compatible with existing API contracts, with added queue fields.
    """
    response = {
        "task_id": result.task_id,
        "status": result.status,
        "message": result.message
    }

    if result.queue_position is not None:
        response["queue_position"] = result.queue_position

    if result.estimated_wait_seconds is not None:
        response["estimated_wait_seconds"] = result.estimated_wait_seconds

    if result.error is not None:
        response["error"] = result.error

    return response


def handle_queue_full_error(e: QueueFullError, task_type: str) -> JSONResponse:
    """
    Handle QueueFullError with proper HTTP response.

    Returns 503 with Retry-After header.
    """
    # Estimate retry delay based on task type
    retry_delays = {
        "mindmap": 60,
        "idea": 120,
        "search": 30,
        "summary": 15
    }
    retry_after = retry_delays.get(task_type, 60)

    logger.warning(f"Queue full for {task_type}: {e}")

    return JSONResponse(
        status_code=503,
        content={
            "detail": f"服务繁忙，请稍后重试",
            "retry_after": retry_after,
            "message": f"当前{task_type}任务队列已满，请{retry_after}秒后重试"
        },
        headers={"Retry-After": str(retry_after)}
    )


class QueueEnabledMixin:
    """
    Mixin for services that support queue integration.

    Provides common queue operations for service classes.
    """

    def __init__(self):
        self._queue_manager: Optional[TaskQueueManager] = None

    @property
    def queue_manager(self) -> TaskQueueManager:
        if self._queue_manager is None:
            self._queue_manager = get_queue_manager()
        return self._queue_manager

    @property
    def queue_enabled(self) -> bool:
        return self.queue_manager.enabled


def get_queue_stats() -> Dict[str, Any]:
    """Get queue statistics for monitoring."""
    return get_queue_manager().get_stats()


# Response models for queue-enabled endpoints
def queue_submit_response(
    task_id: str,
    status: str = "queued",
    queue_position: Optional[int] = None,
    estimated_wait_seconds: Optional[int] = None,
    message: Optional[str] = None
) -> Dict[str, Any]:
    """Build standard queue submit response."""
    response = {
        "data": {
            "task_id": task_id,
            "status": status,
            "message": message or _default_message(status, queue_position)
        }
    }

    if status == "queued" and queue_position is not None:
        response["data"]["queue_position"] = queue_position
        if estimated_wait_seconds is not None:
            response["data"]["estimated_wait_seconds"] = estimated_wait_seconds

    return response


def _default_message(status: str, position: Optional[int]) -> str:
    """Generate default status message."""
    if status == "queued":
        if position is None or position <= 1:
            return "任务即将开始处理"
        return f"任务排队中，前方还有 {position - 1} 个任务"
    elif status == "running":
        return "任务正在处理中"
    elif status == "completed":
        return "任务已完成"
    elif status == "failed":
        return "任务处理失败"
    return "任务状态未知"
