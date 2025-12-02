"""
Redis-based Task Queue - Distributed queue with position tracking.

Supports multi-worker deployments with shared queue state.
Uses Redis LIST for queue operations and HASH for task metadata.
"""
import asyncio
import json
import logging
import time
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, Optional
from enum import Enum

import redis.asyncio as redis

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
    started_at: Optional[float] = None
    completed_at: Optional[float] = None

    def to_json(self) -> str:
        """Serialize task to JSON."""
        data = asdict(self)
        data["status"] = self.status.value
        return json.dumps(data)

    @classmethod
    def from_json(cls, json_str: str) -> "QueuedTask":
        """Deserialize task from JSON."""
        data = json.loads(json_str)
        data["status"] = TaskStatus(data["status"])
        return cls(**data)


class RedisTaskQueue:
    """
    Redis-based async task queue with position tracking.

    Uses:
    - LIST for FIFO queue: queue:{task_type}
    - HASH for task metadata: task:{task_id}
    - STRING for duration samples: duration:{task_type}
    """

    def __init__(
        self,
        redis_client: redis.Redis,
        task_type: str,
        max_size: int = 50,
        avg_duration: float = 30.0
    ):
        """
        Initialize Redis task queue.

        Args:
            redis_client: Async Redis client
            task_type: Type identifier (mindmap, idea, search, summary)
            max_size: Maximum queue size before rejecting
            avg_duration: Default average task duration for estimation
        """
        self.redis = redis_client
        self.task_type = task_type
        self.max_size = max_size
        self.avg_duration = avg_duration

        # Redis key prefixes
        self._queue_key = f"queue:{task_type}"
        self._task_prefix = f"task:"
        self._duration_key = f"duration:{task_type}"
        self._stats_key = f"stats:{task_type}"

        logger.info(
            f"RedisTaskQueue[{task_type}] initialized: "
            f"max_size={max_size}, avg_duration={avg_duration}s"
        )

    async def _get_queue_depth(self) -> int:
        """Get current queue depth from Redis."""
        return await self.redis.llen(self._queue_key)

    @property
    async def depth(self) -> int:
        """Current number of queued tasks."""
        return await self._get_queue_depth()

    async def is_full(self) -> bool:
        """Whether queue has reached max size."""
        return await self._get_queue_depth() >= self.max_size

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
        # Check capacity first
        current_depth = await self._get_queue_depth()
        if current_depth >= self.max_size:
            raise QueueFullError(
                f"Queue[{self.task_type}] is full ({self.max_size} tasks)"
            )

        # Store task metadata
        task_key = f"{self._task_prefix}{task.task_id}"
        await self.redis.set(task_key, task.to_json(), ex=86400)  # 24h TTL

        # Add to queue (RPUSH for FIFO)
        await self.redis.rpush(self._queue_key, task.task_id)

        # Get position (1-based)
        position = await self._get_queue_depth()

        logger.info(
            f"RedisTaskQueue[{self.task_type}] enqueued task_id={task.task_id}, "
            f"position={position}"
        )
        return position

    async def dequeue(self, timeout: float = 0) -> Optional[QueuedTask]:
        """
        Get next task from queue.

        Args:
            timeout: Seconds to block waiting for task (0 = block forever)

        Returns:
            Next task to process or None if timeout
        """
        # BLPOP blocks until item available
        result = await self.redis.blpop(self._queue_key, timeout=timeout)

        if result is None:
            return None

        _, task_id = result
        if isinstance(task_id, bytes):
            task_id = task_id.decode()

        # Get task metadata
        task_key = f"{self._task_prefix}{task_id}"
        task_json = await self.redis.get(task_key)

        if task_json is None:
            logger.warning(f"Task metadata not found for {task_id}")
            return None

        if isinstance(task_json, bytes):
            task_json = task_json.decode()

        task = QueuedTask.from_json(task_json)
        task.status = TaskStatus.RUNNING
        task.started_at = time.time()

        # Update task metadata
        await self.redis.set(task_key, task.to_json(), ex=86400)

        logger.info(
            f"RedisTaskQueue[{self.task_type}] dequeued task_id={task.task_id}"
        )
        return task

    async def get_position(self, task_id: str) -> Optional[int]:
        """
        Get current queue position for a task.

        Args:
            task_id: Task identifier

        Returns:
            1-based position or None if not in queue
        """
        # Get all items in queue (LRANGE)
        items = await self.redis.lrange(self._queue_key, 0, -1)

        for i, item in enumerate(items):
            if isinstance(item, bytes):
                item = item.decode()
            if item == task_id:
                return i + 1

        return None

    async def get_task(self, task_id: str) -> Optional[QueuedTask]:
        """Get task by ID."""
        task_key = f"{self._task_prefix}{task_id}"
        task_json = await self.redis.get(task_key)

        if task_json is None:
            return None

        if isinstance(task_json, bytes):
            task_json = task_json.decode()

        return QueuedTask.from_json(task_json)

    async def update_task(self, task: QueuedTask):
        """Update task metadata in Redis."""
        task_key = f"{self._task_prefix}{task.task_id}"
        await self.redis.set(task_key, task.to_json(), ex=86400)

    async def requeue(self, task: QueuedTask):
        """
        Put task back at the front of the queue.

        Used when a worker dequeues a task but cannot acquire a lease.
        The task is placed at the front (LPUSH) so it will be processed next.

        Args:
            task: Task to requeue
        """
        # Reset task status to QUEUED
        task.status = TaskStatus.QUEUED
        task.started_at = None

        # Update task metadata
        task_key = f"{self._task_prefix}{task.task_id}"
        await self.redis.set(task_key, task.to_json(), ex=86400)

        # Add to front of queue (LPUSH)
        await self.redis.lpush(self._queue_key, task.task_id)

        logger.info(
            f"RedisTaskQueue[{self.task_type}] requeued task_id={task.task_id} "
            f"to front of queue"
        )

    async def estimate_wait_time(self, position: int) -> int:
        """
        Estimate wait time based on position and average duration.

        Args:
            position: Queue position (1-based)

        Returns:
            Estimated wait in seconds
        """
        avg = await self._get_avg_duration()
        return int(position * avg)

    async def _get_avg_duration(self) -> float:
        """Get average task duration from recent samples."""
        samples = await self.redis.lrange(self._duration_key, 0, 19)
        if not samples:
            return self.avg_duration

        durations = [float(s) for s in samples]
        return sum(durations) / len(durations)

    async def record_duration(self, duration: float):
        """Record task duration for future estimations."""
        await self.redis.lpush(self._duration_key, str(duration))
        await self.redis.ltrim(self._duration_key, 0, 19)  # Keep last 20

    async def get_stats(self) -> Dict[str, Any]:
        """Get queue statistics."""
        depth = await self._get_queue_depth()
        avg_duration = await self._get_avg_duration()

        return {
            "task_type": self.task_type,
            "depth": depth,
            "max_size": self.max_size,
            "is_full": depth >= self.max_size,
            "avg_duration": avg_duration
        }


class QueueFullError(Exception):
    """Raised when queue is at max capacity."""
    pass
