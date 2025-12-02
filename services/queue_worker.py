"""
Queue Worker - Background worker for processing queued tasks.

Each task type gets its own worker with semaphore-based concurrency control.
"""
import asyncio
import logging
import time
from typing import Any, Callable, Awaitable, Dict, Optional

from services.task_queue import TaskQueue, QueuedTask, TaskStatus

logger = logging.getLogger(__name__)


class QueueWorker:
    """
    Background worker that processes tasks from a queue.

    Uses semaphore to limit concurrent executions.
    """

    def __init__(
        self,
        queue: TaskQueue,
        max_concurrent: int,
        executor: Callable[[QueuedTask], Awaitable[Any]]
    ):
        """
        Initialize worker.

        Args:
            queue: Task queue to consume from
            max_concurrent: Maximum concurrent task executions
            executor: Async function to execute tasks
        """
        self.queue = queue
        self.max_concurrent = max_concurrent
        self.executor = executor

        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._running = False
        self._worker_task: Optional[asyncio.Task] = None
        self._active_tasks: Dict[str, asyncio.Task] = {}

        logger.info(
            f"QueueWorker[{queue.task_type}] initialized: "
            f"max_concurrent={max_concurrent}"
        )

    @property
    def active_count(self) -> int:
        """Number of currently executing tasks."""
        return len(self._active_tasks)

    async def start(self):
        """Start the worker loop."""
        if self._running:
            logger.warning(f"QueueWorker[{self.queue.task_type}] already running")
            return

        self._running = True
        self._worker_task = asyncio.create_task(self._worker_loop())
        logger.info(f"QueueWorker[{self.queue.task_type}] started")

    async def stop(self, timeout: float = 30.0):
        """
        Stop the worker and wait for active tasks.

        Args:
            timeout: Max seconds to wait for active tasks
        """
        self._running = False

        if self._worker_task:
            self._worker_task.cancel()
            try:
                await asyncio.wait_for(self._worker_task, timeout=5.0)
            except (asyncio.CancelledError, asyncio.TimeoutError):
                pass

        # Wait for active tasks to complete
        if self._active_tasks:
            logger.info(
                f"QueueWorker[{self.queue.task_type}] waiting for "
                f"{len(self._active_tasks)} active tasks"
            )
            try:
                await asyncio.wait_for(
                    asyncio.gather(*self._active_tasks.values(), return_exceptions=True),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                logger.warning(
                    f"QueueWorker[{self.queue.task_type}] timeout waiting for tasks"
                )

        logger.info(f"QueueWorker[{self.queue.task_type}] stopped")

    async def _worker_loop(self):
        """Main worker loop - continuously dequeues and processes tasks."""
        while self._running:
            try:
                # Get next task from queue (blocks if empty)
                task = await self.queue.dequeue()

                # Schedule task execution with semaphore control
                execution_task = asyncio.create_task(
                    self._execute_with_semaphore(task)
                )
                self._active_tasks[task.task_id] = execution_task

                # Cleanup completed task from active set
                execution_task.add_done_callback(
                    lambda t, tid=task.task_id: self._active_tasks.pop(tid, None)
                )

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"QueueWorker[{self.queue.task_type}] loop error: {e}")
                await asyncio.sleep(1)  # Prevent tight error loop

    async def _execute_with_semaphore(self, task: QueuedTask):
        """Execute task with semaphore-controlled concurrency."""
        start_time = time.time()

        async with self._semaphore:
            logger.info(
                f"QueueWorker[{self.queue.task_type}] executing task_id={task.task_id}, "
                f"active={self.active_count}/{self.max_concurrent}"
            )

            try:
                result = await self.executor(task)
                task.status = TaskStatus.COMPLETED
                task.result = result
                task.completed_at = time.time()

                duration = task.completed_at - start_time
                self.queue.record_duration(duration)

                logger.info(
                    f"QueueWorker[{self.queue.task_type}] completed task_id={task.task_id}, "
                    f"duration={duration:.1f}s"
                )

            except Exception as e:
                task.status = TaskStatus.FAILED
                task.error = str(e)
                task.completed_at = time.time()

                logger.error(
                    f"QueueWorker[{self.queue.task_type}] failed task_id={task.task_id}: {e}"
                )

    def get_stats(self) -> Dict[str, Any]:
        """Get worker statistics."""
        return {
            "task_type": self.queue.task_type,
            "running": self._running,
            "active_count": self.active_count,
            "max_concurrent": self.max_concurrent,
            "queue_depth": self.queue.depth
        }
