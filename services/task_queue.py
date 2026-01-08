"""
Task Queue - Async queue with position tracking for long-running operations.

Provides FIFO queue with:
- Position tracking for queued items
- Max size limits with rejection
- Queue depth monitoring
"""
import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Callable, Awaitable
from enum import Enum

logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    """Task lifecycle states."""
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class QueuedTask:
    """Represents a task in the queue."""
    task_id: str
    task_type: str
    user_id: str
    resource_id: str
    params: Dict[str, Any]
    created_at: float = field(default_factory=time.time)
    status: TaskStatus = TaskStatus.QUEUED
    result: Any = None
    error: Optional[str] = None
    # Set when task starts processing
    started_at: Optional[float] = None
    # Set when task completes
    completed_at: Optional[float] = None


class TaskQueue:
    """
    Async task queue with position tracking.

    Each task type gets its own queue instance.
    """

    def __init__(
        self,
        task_type: str,
        max_size: int = 50,
        avg_duration: float = 30.0
    ):
        """
        Initialize task queue.

        Args:
            task_type: Type identifier (mindmap, idea, search, summary)
            max_size: Maximum queue size before rejecting
            avg_duration: Average task duration for wait time estimation
        """
        self.task_type = task_type
        self.max_size = max_size
        self.avg_duration = avg_duration

        # Internal asyncio queue
        self._queue: asyncio.Queue[QueuedTask] = asyncio.Queue(maxsize=max_size) # 实际存储任务的队列

        # Track tasks for position lookup (ordered list)
        self._pending_tasks: list[QueuedTask] = []
        self._lock = asyncio.Lock()

        # Track completed tasks for duration averaging
        self._recent_durations: list[float] = []
        self._max_duration_samples = 20

        logger.info(f"TaskQueue[{task_type}] initialized: max_size={max_size}, avg_duration={avg_duration}s")

    @property
    def depth(self) -> int:
        """Current number of queued tasks."""
        return len(self._pending_tasks)

    @property
    def is_full(self) -> bool:
        """Whether queue has reached max size."""
        return self.depth >= self.max_size

    async def enqueue(self, task: QueuedTask) -> int:
        """
        Add task to queue.

        Args:
            task: Task to enqueue

        Returns:
            Queue position (1-based)

        Raises:
            QueueFullError: If queue is at max capacity
        """
        async with self._lock:
            if self.is_full:
                raise QueueFullError(
                    f"Queue[{self.task_type}] is full ({self.max_size} tasks)"
                )

            self._pending_tasks.append(task)
            await self._queue.put(task)

            position = len(self._pending_tasks)
            logger.info(
                f"TaskQueue[{self.task_type}] enqueued task_id={task.task_id}, "
                f"position={position}, depth={self.depth}"
            )
            return position

    async def dequeue(self) -> QueuedTask:
        """
        Get next task from queue (blocks if empty).

        Returns:
            Next task to process
        """
        task = await self._queue.get()

        async with self._lock:
            if task in self._pending_tasks:
                self._pending_tasks.remove(task)
            task.status = TaskStatus.RUNNING
            task.started_at = time.time()

        logger.info(
            f"TaskQueue[{self.task_type}] dequeued task_id={task.task_id}, "
            f"remaining={self.depth}"
        )
        return task

    def get_position(self, task_id: str) -> Optional[int]:
        """
        Get current queue position for a task.

        Args:
            task_id: Task identifier

        Returns:
            1-based position or None if not in queue
        """
        for i, task in enumerate(self._pending_tasks):
            if task.task_id == task_id:
                return i + 1
        return None

    def estimate_wait_time(self, position: int) -> int:
        """
        Estimate wait time based on position and average duration.

        Args:
            position: Queue position (1-based)

        Returns:
            Estimated wait in seconds
        """
        # Use recent durations if available, otherwise default
        if self._recent_durations:
            avg = sum(self._recent_durations) / len(self._recent_durations)
        else:
            avg = self.avg_duration

        return int(position * avg)

    def record_duration(self, duration: float):
        """Record task duration for future estimations."""
        self._recent_durations.append(duration)
        if len(self._recent_durations) > self._max_duration_samples:
            self._recent_durations.pop(0)

    def get_stats(self) -> Dict[str, Any]:
        """Get queue statistics."""
        return {
            "task_type": self.task_type,
            "depth": self.depth,
            "max_size": self.max_size,
            "is_full": self.is_full,
            "avg_duration": (
                sum(self._recent_durations) / len(self._recent_durations)
                if self._recent_durations else self.avg_duration
            )
        }


class QueueFullError(Exception):
    """Raised when queue is at max capacity."""
    pass
