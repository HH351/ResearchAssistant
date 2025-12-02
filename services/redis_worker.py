"""
Redis Queue Worker - Distributed worker for processing queued tasks.

Supports multi-worker deployments with Redis-based coordination.
Uses Redis distributed semaphore with task-level leases for concurrency control.

Lease-based semaphore mechanism:
- Each active task registers a lease with TTL in Redis Hash
- Semaphore value is calculated from valid (non-expired) leases
- Crashed workers' leases auto-expire, preventing semaphore leakage
"""
import asyncio
import logging
import time
from typing import Any, Callable, Awaitable, Dict, Optional

import redis.asyncio as redis

from services.redis_queue import RedisTaskQueue, QueuedTask, TaskStatus

logger = logging.getLogger(__name__)

# Default lease TTL for active tasks (seconds)
# Should be longer than the longest expected task duration
DEFAULT_LEASE_TTL = 600  # 10 minutes


class RedisQueueWorker:
    """
    Distributed worker that processes tasks from a Redis queue.

    Uses Redis-based semaphore for cross-process concurrency control.
    """

    def __init__(
        self,
        redis_client: redis.Redis,
        queue: RedisTaskQueue,
        max_concurrent: int,
        executor: Callable[[QueuedTask], Awaitable[Any]],
        worker_id: str = "",
        lease_ttl: int = DEFAULT_LEASE_TTL
    ):
        """
        Initialize worker.

        Args:
            redis_client: Async Redis client
            queue: Redis task queue to consume from
            max_concurrent: Maximum concurrent task executions (global)
            executor: Async function to execute tasks
            worker_id: Unique identifier for this worker instance
            lease_ttl: TTL for task leases in seconds (default: 600)
        """
        self.redis = redis_client
        self.queue = queue
        self.max_concurrent = max_concurrent
        self.executor = executor
        self.worker_id = worker_id or f"worker_{id(self)}"
        self.lease_ttl = lease_ttl

        # Redis keys for coordination
        # Use Hash to store active task leases: {task_id: expire_timestamp}
        self._leases_key = f"leases:{queue.task_type}"
        # Keep legacy semaphore key for backward compatibility during transition
        self._semaphore_key = f"semaphore:{queue.task_type}"

        # Local state
        self._running = False
        self._worker_task: Optional[asyncio.Task] = None
        self._local_active: Dict[str, asyncio.Task] = {}
        self._lease_refresh_task: Optional[asyncio.Task] = None

        logger.info(
            f"RedisQueueWorker[{queue.task_type}] initialized: "
            f"worker_id={self.worker_id}, max_concurrent={max_concurrent}, "
            f"lease_ttl={lease_ttl}s"
        )

    async def _cleanup_expired_leases(self) -> int:
        """
        Remove expired leases from Redis Hash.

        Returns:
            Number of expired leases cleaned up
        """
        now = time.time()
        expired_count = 0

        # Get all leases
        leases = await self.redis.hgetall(self._leases_key)
        if not leases:
            return 0

        # Find and remove expired leases
        expired_tasks = []
        for task_id_bytes, expire_time_bytes in leases.items():
            task_id = task_id_bytes.decode() if isinstance(task_id_bytes, bytes) else task_id_bytes
            try:
                expire_time = float(expire_time_bytes.decode() if isinstance(expire_time_bytes, bytes) else expire_time_bytes)
                if expire_time < now:
                    expired_tasks.append(task_id)
            except (ValueError, AttributeError):
                # Invalid data, mark for cleanup
                expired_tasks.append(task_id)

        if expired_tasks:
            await self.redis.hdel(self._leases_key, *expired_tasks)
            expired_count = len(expired_tasks)
            logger.warning(
                f"RedisQueueWorker[{self.queue.task_type}] cleaned up {expired_count} "
                f"expired leases: {expired_tasks[:5]}{'...' if len(expired_tasks) > 5 else ''}"
            )

        return expired_count

    async def _acquire_lease(self, task_id: str) -> bool:
        """
        Try to acquire a lease for a task.

        Uses Redis Hash with expiration timestamps for distributed lease tracking.

        Args:
            task_id: Unique task identifier

        Returns:
            True if lease acquired, False if at max concurrency
        """
        # First cleanup expired leases
        await self._cleanup_expired_leases()

        # Check current active count
        current_count = await self.redis.hlen(self._leases_key)

        if current_count >= self.max_concurrent:
            return False

        # Register lease with expiration timestamp
        expire_time = time.time() + self.lease_ttl
        # Use HSETNX to avoid race conditions (only set if not exists)
        # Then verify the count didn't exceed during race
        await self.redis.hset(self._leases_key, task_id, str(expire_time))

        # Double-check count after set (handle race condition)
        new_count = await self.redis.hlen(self._leases_key)
        if new_count > self.max_concurrent:
            # Race condition: too many acquired, release ours
            await self.redis.hdel(self._leases_key, task_id)
            return False

        return True

    async def _release_lease(self, task_id: str):
        """
        Release a task lease.

        Args:
            task_id: Unique task identifier
        """
        removed = await self.redis.hdel(self._leases_key, task_id)
        if removed:
            logger.debug(f"Released lease for task {task_id}")

    async def _refresh_lease(self, task_id: str):
        """
        Refresh a task lease to prevent expiration during long-running tasks.

        Args:
            task_id: Unique task identifier
        """
        expire_time = time.time() + self.lease_ttl
        await self.redis.hset(self._leases_key, task_id, str(expire_time))

    async def _get_active_count(self) -> int:
        """Get global active task count (valid leases only)."""
        await self._cleanup_expired_leases()
        return await self.redis.hlen(self._leases_key)

    # Legacy methods for backward compatibility
    async def _acquire_slot(self, timeout: float = 5.0) -> bool:
        """Legacy method - delegates to lease-based mechanism."""
        # This is called before we have a task_id, so we can't acquire lease yet
        # Just check if there's capacity
        await self._cleanup_expired_leases()
        current_count = await self.redis.hlen(self._leases_key)
        return current_count < self.max_concurrent

    async def _release_slot(self):
        """Legacy method - no-op, leases are released per-task."""
        pass

    @property
    def local_active_count(self) -> int:
        """Number of locally executing tasks."""
        return len(self._local_active)

    async def start(self):
        """Start the worker loop."""
        if self._running:
            logger.warning(f"RedisQueueWorker[{self.queue.task_type}] already running")
            return

        # Cleanup legacy semaphore (migrate to lease-based system)
        legacy_exists = await self.redis.exists(self._semaphore_key)
        if legacy_exists:
            legacy_value = await self.redis.get(self._semaphore_key)
            if legacy_value and int(legacy_value) > 0:
                logger.info(
                    f"RedisQueueWorker[{self.queue.task_type}] cleaning up legacy semaphore "
                    f"(value={legacy_value})"
                )
            await self.redis.delete(self._semaphore_key)

        # Cleanup expired leases from previous runs
        expired_count = await self._cleanup_expired_leases()
        if expired_count > 0:
            logger.info(
                f"RedisQueueWorker[{self.queue.task_type}] cleaned up {expired_count} "
                f"expired leases on startup"
            )

        self._running = True
        self._worker_task = asyncio.create_task(self._worker_loop())

        # Start lease refresh background task
        self._lease_refresh_task = asyncio.create_task(self._lease_refresh_loop())

        logger.info(f"RedisQueueWorker[{self.queue.task_type}] started")

    async def _lease_refresh_loop(self):
        """Background task to refresh leases for long-running tasks."""
        refresh_interval = self.lease_ttl // 3  # Refresh at 1/3 of TTL
        while self._running:
            try:
                await asyncio.sleep(refresh_interval)
                # Refresh leases for all locally active tasks
                for task_id in list(self._local_active.keys()):
                    await self._refresh_lease(task_id)
                    logger.debug(f"Refreshed lease for task {task_id}")
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Lease refresh error: {e}")

    async def stop(self, timeout: float = 30.0):
        """
        Stop the worker and wait for active tasks.

        Args:
            timeout: Max seconds to wait for active tasks
        """
        self._running = False

        # Stop lease refresh task
        if self._lease_refresh_task:
            self._lease_refresh_task.cancel()
            try:
                await asyncio.wait_for(self._lease_refresh_task, timeout=2.0)
            except (asyncio.CancelledError, asyncio.TimeoutError):
                pass

        if self._worker_task:
            self._worker_task.cancel()
            try:
                await asyncio.wait_for(self._worker_task, timeout=5.0)
            except (asyncio.CancelledError, asyncio.TimeoutError):
                pass

        # Wait for local active tasks to complete
        if self._local_active:
            logger.info(
                f"RedisQueueWorker[{self.queue.task_type}] waiting for "
                f"{len(self._local_active)} active tasks"
            )
            try:
                await asyncio.wait_for(
                    asyncio.gather(*self._local_active.values(), return_exceptions=True),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                logger.warning(
                    f"RedisQueueWorker[{self.queue.task_type}] timeout waiting for tasks"
                )

        # Release all local leases on graceful shutdown
        for task_id in list(self._local_active.keys()):
            await self._release_lease(task_id)

        logger.info(f"RedisQueueWorker[{self.queue.task_type}] stopped")

    async def _worker_loop(self):
        """Main worker loop - continuously dequeues and processes tasks."""
        while self._running:
            try:
                # Check if we have capacity (without acquiring lease yet)
                if not await self._acquire_slot():
                    # All slots taken, wait and retry
                    await asyncio.sleep(0.5)
                    continue

                # Try to get a task (with timeout to allow stopping)
                task = await self.queue.dequeue(timeout=2)

                if task is None:
                    # No task available, continue (no lease to release)
                    continue

                # Acquire lease for this specific task
                if not await self._acquire_lease(task.task_id):
                    # Lost race condition, put task back
                    logger.warning(
                        f"RedisQueueWorker[{self.queue.task_type}] "
                        f"could not acquire lease for task {task.task_id}, requeueing"
                    )
                    # Re-queue the task (at front) for retry
                    await self.queue.requeue(task)
                    await asyncio.sleep(0.5)
                    continue

                # Schedule task execution
                execution_task = asyncio.create_task(
                    self._execute_task(task)
                )
                self._local_active[task.task_id] = execution_task

                # Cleanup completed task from local active set
                def cleanup(t, tid=task.task_id):
                    self._local_active.pop(tid, None)

                execution_task.add_done_callback(cleanup)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"RedisQueueWorker[{self.queue.task_type}] loop error: {e}")
                await asyncio.sleep(1)

    async def _execute_task(self, task: QueuedTask):
        """Execute task and update status."""
        start_time = time.time()
        active_count = await self._get_active_count()

        logger.info(
            f"RedisQueueWorker[{self.queue.task_type}] executing task_id={task.task_id}, "
            f"global_active={active_count}/{self.max_concurrent}"
        )

        try:
            result = await self.executor(task)
            task.status = TaskStatus.COMPLETED
            task.result = result
            task.completed_at = time.time()

            duration = task.completed_at - start_time
            await self.queue.record_duration(duration)

            logger.info(
                f"RedisQueueWorker[{self.queue.task_type}] completed task_id={task.task_id}, "
                f"duration={duration:.1f}s"
            )

        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = time.time()

            logger.error(
                f"RedisQueueWorker[{self.queue.task_type}] failed task_id={task.task_id}: {e}"
            )

        finally:
            # Update task in Redis
            await self.queue.update_task(task)
            # Release task lease (guaranteed cleanup)
            await self._release_lease(task.task_id)

    async def get_stats(self) -> Dict[str, Any]:
        """Get worker statistics."""
        global_active = await self._get_active_count()
        queue_depth = await self.queue._get_queue_depth()

        return {
            "task_type": self.queue.task_type,
            "worker_id": self.worker_id,
            "running": self._running,
            "local_active_count": self.local_active_count,
            "global_active_count": global_active,
            "max_concurrent": self.max_concurrent,
            "queue_depth": queue_depth
        }
