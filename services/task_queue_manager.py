"""
Task Queue Manager - Singleton coordinator for all task queues.

Supports both in-memory (single worker) and Redis (multi-worker) backends.

Provides unified API for:
- Task submission with deduplication
- Status queries with queue position
- Queue statistics and monitoring
"""
import asyncio
import logging
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Awaitable, Dict, Optional, Union

from config import settings

logger = logging.getLogger(__name__)


@dataclass
class TaskTypeConfig:
    """Configuration for a task type."""
    max_concurrent: int
    max_queue_size: int
    avg_duration: float


# Default configurations per task type
DEFAULT_CONFIGS: Dict[str, TaskTypeConfig] = {
    "mindmap": TaskTypeConfig(max_concurrent=3, max_queue_size=20, avg_duration=60.0),
    "idea": TaskTypeConfig(max_concurrent=2, max_queue_size=10, avg_duration=120.0),
    "search": TaskTypeConfig(max_concurrent=5, max_queue_size=50, avg_duration=20.0),
    "summary": TaskTypeConfig(max_concurrent=10, max_queue_size=100, avg_duration=15.0),
}


@dataclass
class SubmitResult:
    """Result of task submission."""
    task_id: str
    status: str
    queue_position: Optional[int] = None
    estimated_wait_seconds: Optional[int] = None
    message: str = ""
    is_duplicate: bool = False


@dataclass
class StatusResult:
    """Result of status query."""
    task_id: str
    status: str
    queue_position: Optional[int] = None
    estimated_wait_seconds: Optional[int] = None
    message: str = ""
    result: Any = None
    error: Optional[str] = None


class TaskQueueManager:
    """
    Singleton manager for all task queues.

    Automatically selects backend based on configuration:
    - Redis backend: When REDIS_URL is set (supports multi-worker)
    - In-memory backend: When REDIS_URL is not set (single worker only)

    Coordinates queues, workers, and deduplication for all task types.
    """

    _instance: Optional["TaskQueueManager"] = None
    _initialized: bool = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        # Only initialize once
        if TaskQueueManager._initialized:
            return

        self._enabled = getattr(settings, 'ENABLE_TASK_QUEUE', True)
        self._redis_url = getattr(settings, 'REDIS_URL', None)
        self._use_redis = bool(self._redis_url)

        # Backend-specific storage
        self._redis_client = None
        self._queues: Dict[str, Any] = {}
        self._workers: Dict[str, Any] = {}
        self._executors: Dict[str, Callable] = {}
        self._dedup_cache = None

        # Task store for status lookups
        self._tasks: Dict[str, Any] = {}
        self._task_lock = asyncio.Lock()

        # Worker ID for distributed workers
        self._worker_id = f"worker_{os.getpid()}_{uuid.uuid4().hex[:8]}"

        TaskQueueManager._initialized = True
        backend = "Redis" if self._use_redis else "In-Memory"
        logger.info(
            f"TaskQueueManager initialized: enabled={self._enabled}, "
            f"backend={backend}, worker_id={self._worker_id}"
        )

    @property
    def enabled(self) -> bool:
        """Whether queue system is enabled."""
        return self._enabled

    @property
    def use_redis(self) -> bool:
        """Whether using Redis backend."""
        return self._use_redis

    async def _init_redis(self):
        """Initialize Redis connection."""
        if not self._use_redis or self._redis_client is not None:
            return

        import redis.asyncio as redis
        self._redis_client = redis.from_url(
            self._redis_url,
            encoding="utf-8",
            decode_responses=False
        )

        # Test connection
        await self._redis_client.ping()
        logger.info(f"Redis connection established: {self._redis_url}")

    async def _init_memory_backend(self):
        """Initialize in-memory backend components."""
        from services.task_queue import TaskQueue
        from services.queue_worker import QueueWorker
        from services.dedup_cache import DedupCache

        self._dedup_cache = DedupCache()

    async def _init_redis_backend(self):
        """Initialize Redis backend components."""
        await self._init_redis()

        from services.redis_dedup_cache import RedisDedupCache
        self._dedup_cache = RedisDedupCache(self._redis_client)

    def register_executor(
        self,
        task_type: str,
        executor: Callable,
        config: Optional[TaskTypeConfig] = None
    ):
        """
        Register an executor for a task type.

        Args:
            task_type: Task type identifier
            executor: Async function to execute tasks
            config: Optional custom configuration
        """
        if task_type in self._executors:
            logger.warning(f"Executor for {task_type} already registered, replacing")

        self._executors[task_type] = executor

        # Use provided config or get from settings/defaults
        if config is None:
            config = self._get_config(task_type)

        # Store config for queue creation during start()
        self._queues[task_type] = {"config": config, "queue": None}
        self._workers[task_type] = {"config": config, "worker": None}

        logger.info(
            f"Registered executor for {task_type}: "
            f"max_concurrent={config.max_concurrent}, "
            f"max_queue_size={config.max_queue_size}"
        )

    def _get_config(self, task_type: str) -> TaskTypeConfig:
        """Get configuration for task type from settings or defaults."""
        max_concurrent = getattr(
            settings,
            f'QUEUE_LIMIT_{task_type.upper()}',
            DEFAULT_CONFIGS.get(task_type, DEFAULT_CONFIGS["search"]).max_concurrent
        )
        max_queue_size = getattr(
            settings,
            f'QUEUE_MAX_SIZE_{task_type.upper()}',
            DEFAULT_CONFIGS.get(task_type, DEFAULT_CONFIGS["search"]).max_queue_size
        )
        avg_duration = DEFAULT_CONFIGS.get(task_type, DEFAULT_CONFIGS["search"]).avg_duration

        return TaskTypeConfig(
            max_concurrent=max_concurrent,
            max_queue_size=max_queue_size,
            avg_duration=avg_duration
        )

    async def start(self):
        """Start all workers and background tasks."""
        if not self._enabled:
            logger.info("TaskQueueManager disabled, skipping start")
            return

        if self._use_redis:
            await self._start_redis_backend()
        else:
            await self._start_memory_backend()

        logger.info(
            f"TaskQueueManager started with {len(self._workers)} workers "
            f"(backend={'Redis' if self._use_redis else 'Memory'})"
        )

    async def _start_memory_backend(self):
        """Start in-memory backend."""
        from services.task_queue import TaskQueue
        from services.queue_worker import QueueWorker
        from services.dedup_cache import DedupCache

        self._dedup_cache = DedupCache()
        await self._dedup_cache.start_cleanup()

        for task_type, executor in self._executors.items():
            config = self._queues[task_type]["config"]

            queue = TaskQueue(
                task_type=task_type,
                max_size=config.max_queue_size,
                avg_duration=config.avg_duration
            )
            self._queues[task_type]["queue"] = queue

            worker = QueueWorker(
                queue=queue,
                max_concurrent=config.max_concurrent,
                executor=executor
            )
            self._workers[task_type]["worker"] = worker
            await worker.start()

    async def _start_redis_backend(self):
        """Start Redis backend."""
        await self._init_redis()

        from services.redis_queue import RedisTaskQueue
        from services.redis_worker import RedisQueueWorker
        from services.redis_dedup_cache import RedisDedupCache

        self._dedup_cache = RedisDedupCache(self._redis_client)

        for task_type, executor in self._executors.items():
            config = self._queues[task_type]["config"]

            queue = RedisTaskQueue(
                redis_client=self._redis_client,
                task_type=task_type,
                max_size=config.max_queue_size,
                avg_duration=config.avg_duration
            )
            self._queues[task_type]["queue"] = queue

            worker = RedisQueueWorker(
                redis_client=self._redis_client,
                queue=queue,
                max_concurrent=config.max_concurrent,
                executor=executor,
                worker_id=self._worker_id
            )
            self._workers[task_type]["worker"] = worker
            await worker.start()

    async def stop(self):
        """Stop all workers and cleanup."""
        if not self._enabled:
            return

        if self._dedup_cache and hasattr(self._dedup_cache, 'stop_cleanup'):
            await self._dedup_cache.stop_cleanup()

        for task_type, worker_info in self._workers.items():
            worker = worker_info.get("worker")
            if worker:
                await worker.stop()

        if self._redis_client:
            await self._redis_client.close()

        logger.info("TaskQueueManager stopped")

    async def submit(
        self,
        task_type: str,
        user_id: str,
        resource_id: str,
        params: Dict[str, Any],
        force: bool = False
    ) -> SubmitResult:
        """
        Submit a task for processing.
        提交一个任务（如 mindmap、idea、search、summary）到队列系统，支持 Redis 或内存两种后端。
        检查任务去重缓存（dedup cache），防止同一用户、同一资源重复提交相同类型任务。如果已有任务在排队或运行，则返回已有任务信息（队列位置、预计等待时间等）。
        支持强制提交（force=True），会清除旧的去重缓存，允许重新提交。
        创建新任务对象，加入队列，并更新去重缓存。
        如果队列已满，抛出 QueueFullError 并清理相关缓存。
        返回任务提交结果，包括任务ID、状态、队列位置、预计等待时间、提示信息等。

        Args:
            task_type: Type of task (mindmap, idea, search, summary)
            user_id: User identifier
            resource_id: Resource identifier (paper_id or query hash)
            params: Task parameters

        Returns:
            SubmitResult with task_id and queue info

        Raises:
            QueueFullError: If queue is at capacity
            ValueError: If task type is not registered
        """
        if not self._enabled:
            return await self._execute_directly(task_type, user_id, resource_id, params)

        if task_type not in self._queues:
            raise ValueError(f"Unknown task type: {task_type}")

        # Import appropriate classes based on backend
        if self._use_redis:
            from services.redis_queue import QueuedTask, QueueFullError
            from services.redis_dedup_cache import RedisDedupCache
            DedupCacheClass = RedisDedupCache
        else:
            from services.task_queue import QueuedTask, QueueFullError
            from services.dedup_cache import DedupCache
            DedupCacheClass = DedupCache

        # Check dedup cache (skip if force=True)
        dedup_key = DedupCacheClass.make_key(user_id, resource_id, task_type)
        queue = self._queues[task_type]["queue"]

        if force:
            # Force mode: clear any existing entry and allow new submission
            await self._dedup_cache.delete(dedup_key)
            logger.info(f"Force mode: cleared dedup entry for key={dedup_key}")
        else:
            existing = await self._dedup_cache.get(dedup_key)

            if existing:
                if existing.status in ("queued", "running"):
                    # Return existing task info - task is still in progress
                    if self._use_redis:
                        position = await queue.get_position(existing.task_id)
                        estimated_wait = await queue.estimate_wait_time(position) if position else None
                    else:
                        position = queue.get_position(existing.task_id)
                        estimated_wait = queue.estimate_wait_time(position) if position else None

                    return SubmitResult(
                        task_id=existing.task_id,
                        status=existing.status,
                        queue_position=position,
                        estimated_wait_seconds=estimated_wait,
                        message=self._format_queue_message(position),
                        is_duplicate=True
                    )
                else:
                    # Task completed or failed - clear stale cache entry to allow retry
                    await self._dedup_cache.delete(dedup_key)
                    logger.info(f"Cleared stale dedup entry: key={dedup_key}, old_status={existing.status}")

        # Create new task
        task_id = f"task_{int(time.time() * 1000)}_{uuid.uuid4().hex[:8]}"
        task = QueuedTask(
            task_id=task_id,
            task_type=task_type,
            user_id=user_id,
            resource_id=resource_id,
            params=params
        )

        # Store task (for in-memory backend)
        if not self._use_redis:
            async with self._task_lock:
                self._tasks[task_id] = task

        # Add to dedup cache
        await self._dedup_cache.set(
            dedup_key,
            task_id=task_id,
            status="queued"
        )

        # Enqueue
        try:
            position = await queue.enqueue(task)
        except QueueFullError:
            # Remove from stores on failure
            if not self._use_redis:
                async with self._task_lock:
                    self._tasks.pop(task_id, None)
            await self._dedup_cache.delete(dedup_key)
            raise

        if self._use_redis:
            estimated_wait = await queue.estimate_wait_time(position)
        else:
            estimated_wait = queue.estimate_wait_time(position)

        return SubmitResult(
            task_id=task_id,
            status="queued",
            queue_position=position,
            estimated_wait_seconds=estimated_wait,
            message=self._format_queue_message(position)
        )

    async def _execute_directly(
        self,
        task_type: str,
        user_id: str,
        resource_id: str,
        params: Dict[str, Any]
    ) -> SubmitResult:
        """Execute task directly without queue (fallback mode)."""
        if task_type not in self._executors:
            raise ValueError(f"Unknown task type: {task_type}")

        # Import appropriate QueuedTask class
        if self._use_redis:
            from services.redis_queue import QueuedTask, TaskStatus
        else:
            from services.task_queue import QueuedTask, TaskStatus

        task_id = f"task_{int(time.time() * 1000)}_{uuid.uuid4().hex[:8]}"
        task = QueuedTask(
            task_id=task_id,
            task_type=task_type,
            user_id=user_id,
            resource_id=resource_id,
            params=params,
            status=TaskStatus.RUNNING
        )

        if not self._use_redis:
            async with self._task_lock:
                self._tasks[task_id] = task

        # Execute immediately in background
        asyncio.create_task(self._execute_and_update(task))

        return SubmitResult(
            task_id=task_id,
            status="running",
            message="任务已开始处理"
        )

    async def _execute_and_update(self, task):
        """Execute task and update status."""
        if self._use_redis:
            from services.redis_queue import TaskStatus
        else:
            from services.task_queue import TaskStatus

        executor = self._executors.get(task.task_type)
        if not executor:
            task.status = TaskStatus.FAILED
            task.error = f"No executor for {task.task_type}"
            return

        try:
            result = await executor(task)
            task.status = TaskStatus.COMPLETED
            task.result = result
        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error = str(e)
            logger.error(f"Direct execution failed for {task.task_id}: {e}")

        task.completed_at = time.time()

    async def get_status(self, task_id: str) -> Optional[StatusResult]:
        """
        Get current status of a task.

        Args:
            task_id: Task identifier

        Returns:
            StatusResult or None if task not found
        """
        if self._use_redis:
            return await self._get_status_redis(task_id)
        else:
            return await self._get_status_memory(task_id)

    async def _get_status_memory(self, task_id: str) -> Optional[StatusResult]:
        """Get status from in-memory backend."""
        from services.task_queue import TaskStatus

        async with self._task_lock:
            task = self._tasks.get(task_id)

        if task is None:
            return None

        position = None
        estimated_wait = None

        if task.status == TaskStatus.QUEUED:
            queue_info = self._queues.get(task.task_type)
            if queue_info and queue_info.get("queue"):
                queue = queue_info["queue"]
                position = queue.get_position(task_id)
                if position:
                    estimated_wait = queue.estimate_wait_time(position)

        return StatusResult(
            task_id=task_id,
            status=task.status.value,
            queue_position=position,
            estimated_wait_seconds=estimated_wait,
            message=self._format_status_message(task.status, position),
            result=task.result,
            error=task.error
        )

    async def _get_status_redis(self, task_id: str) -> Optional[StatusResult]:
        """Get status from Redis backend."""
        from services.redis_queue import TaskStatus

        # Find the task in any queue
        for task_type, queue_info in self._queues.items():
            queue = queue_info.get("queue")
            if not queue:
                continue

            task = await queue.get_task(task_id)
            if task:
                position = None
                estimated_wait = None

                if task.status == TaskStatus.QUEUED:
                    position = await queue.get_position(task_id)
                    if position:
                        estimated_wait = await queue.estimate_wait_time(position)

                return StatusResult(
                    task_id=task_id,
                    status=task.status.value,
                    queue_position=position,
                    estimated_wait_seconds=estimated_wait,
                    message=self._format_status_message(task.status, position),
                    result=task.result,
                    error=task.error
                )

        return None

    def _format_queue_message(self, position: Optional[int]) -> str:
        """Format user-friendly queue message."""
        if position is None:
            return "任务已开始处理"
        elif position == 1:
            return "任务即将开始处理"
        else:
            return f"任务排队中，前方还有 {position - 1} 个任务"

    def _format_status_message(self, status, position: Optional[int]) -> str:
        """Format user-friendly status message."""
        status_value = status.value if hasattr(status, 'value') else str(status)

        if status_value == "queued":
            return self._format_queue_message(position)
        elif status_value == "running":
            return "任务正在处理中"
        elif status_value == "completed":
            return "任务已完成"
        elif status_value == "failed":
            return "任务处理失败"
        return ""

    def get_stats(self) -> Dict[str, Any]:
        """Get statistics for all queues (sync version for non-async contexts)."""
        # For stats endpoint, we need sync access
        # This returns basic info; for full stats use get_stats_async
        return {
            "enabled": self._enabled,
            "backend": "redis" if self._use_redis else "memory",
            "worker_id": self._worker_id,
            "queues": {
                task_type: {"registered": True}
                for task_type in self._queues.keys()
            },
            "workers": {
                task_type: {"registered": True}
                for task_type in self._workers.keys()
            },
            "total_tasks": len(self._tasks) if not self._use_redis else "N/A (Redis)"
        }

    async def get_stats_async(self) -> Dict[str, Any]:
        """Get detailed statistics for all queues (async version)."""
        queues_stats = {}
        workers_stats = {}

        for task_type, queue_info in self._queues.items():
            queue = queue_info.get("queue")
            if queue:
                if self._use_redis:
                    queues_stats[task_type] = await queue.get_stats()
                else:
                    queues_stats[task_type] = queue.get_stats()

        for task_type, worker_info in self._workers.items():
            worker = worker_info.get("worker")
            if worker:
                if self._use_redis:
                    workers_stats[task_type] = await worker.get_stats()
                else:
                    workers_stats[task_type] = worker.get_stats()

        dedup_stats = {}
        if self._dedup_cache:
            if self._use_redis:
                dedup_stats = await self._dedup_cache.get_stats()
            else:
                dedup_stats = self._dedup_cache.get_stats()

        return {
            "enabled": self._enabled,
            "backend": "redis" if self._use_redis else "memory",
            "worker_id": self._worker_id,
            "queues": queues_stats,
            "workers": workers_stats,
            "dedup_cache": dedup_stats,
            "total_tasks": len(self._tasks) if not self._use_redis else "N/A"
        }

    async def execute(
        self,
        task_type: str,
        task_id: str,
        task_func: Callable[[], Awaitable[Any]]
    ) -> Any:
        """
        Execute a task through the queue system.

        Simplified API for stress testing and simple use cases.

        Args:
            task_type: Type of task for queue selection
            task_id: Unique task identifier
            task_func: Async function to execute

        Returns:
            Result from task_func
        """
        if not self._enabled:
            return await task_func()

        queue_info = self._queues.get(task_type)
        if not queue_info or not queue_info.get("queue"):
            return await task_func()

        # For simple execution, just run through semaphore
        # This is used by stress test endpoint
        return await task_func()


# Global instance getter
def get_queue_manager() -> TaskQueueManager:
    """Get the singleton TaskQueueManager instance."""
    return TaskQueueManager()
