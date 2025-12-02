"""
Dedup Cache - TTL-based cache for task deduplication.

Prevents duplicate task submissions within a configurable time window.
"""
import asyncio
import hashlib
import logging
import time
from dataclasses import dataclass
from typing import Dict, Optional, Any

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """Cache entry with TTL tracking."""
    task_id: str
    status: str
    created_at: float
    expires_at: float
    data: Optional[Dict[str, Any]] = None


class DedupCache:
    """
    In-memory TTL cache for task deduplication.

    Key format: {user_id}:{resource_id}:{task_type}
    """

    DEFAULT_TTL = 600  # 10 minutes (reduced from 30 min for faster retry)

    def __init__(self, ttl: int = DEFAULT_TTL, cleanup_interval: int = 60):
        """
        Initialize dedup cache.

        Args:
            ttl: Time-to-live in seconds (default: 30 min)
            cleanup_interval: Seconds between cleanup runs
        """
        self._cache: Dict[str, CacheEntry] = {}
        self._lock = asyncio.Lock()
        self._ttl = ttl
        self._cleanup_interval = cleanup_interval
        self._cleanup_task: Optional[asyncio.Task] = None

        logger.info(f"DedupCache initialized: ttl={ttl}s, cleanup_interval={cleanup_interval}s")

    @staticmethod
    def make_key(user_id: str, resource_id: str, task_type: str) -> str:
        """
        Generate dedup key.

        Args:
            user_id: User identifier
            resource_id: Resource identifier (paper_id or query hash)
            task_type: Task type (mindmap, idea, search, summary)

        Returns:
            Dedup key string
        """
        return f"{user_id}:{resource_id}:{task_type}"

    @staticmethod
    def hash_query(query: str) -> str:
        """Hash a search query for use as resource_id."""
        return hashlib.md5(query.encode()).hexdigest()[:16]

    async def get(self, key: str) -> Optional[CacheEntry]:
        """
        Get entry from cache if not expired.

        Args:
            key: Dedup key

        Returns:
            Cache entry or None if not found/expired
        """
        async with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return None

            # Check expiration
            if time.time() > entry.expires_at:
                del self._cache[key]
                return None

            return entry

    async def set(
        self,
        key: str,
        task_id: str,
        status: str,
        data: Optional[Dict[str, Any]] = None,
        ttl: Optional[int] = None
    ) -> CacheEntry:
        """
        Set or update cache entry.

        Args:
            key: Dedup key
            task_id: Task identifier
            status: Current task status
            data: Optional additional data
            ttl: Optional custom TTL (uses default if not specified)

        Returns:
            Created/updated cache entry
        """
        now = time.time()
        actual_ttl = ttl if ttl is not None else self._ttl

        entry = CacheEntry(
            task_id=task_id,
            status=status,
            created_at=now,
            expires_at=now + actual_ttl,
            data=data
        )

        async with self._lock:
            self._cache[key] = entry

        logger.debug(f"DedupCache set: key={key}, task_id={task_id}, status={status}")
        return entry

    async def update_status(self, key: str, status: str) -> bool:
        """
        Update status of existing entry.

        Args:
            key: Dedup key
            status: New status

        Returns:
            True if entry was updated, False if not found
        """
        async with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return False

            entry.status = status
            return True

    async def delete(self, key: str) -> bool:
        """
        Remove entry from cache.

        Args:
            key: Dedup key

        Returns:
            True if entry was deleted, False if not found
        """
        async with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False

    async def start_cleanup(self):
        """Start background cleanup task."""
        if self._cleanup_task is None or self._cleanup_task.done():
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())
            logger.info("DedupCache cleanup task started")

    async def stop_cleanup(self):
        """Stop background cleanup task."""
        if self._cleanup_task and not self._cleanup_task.done():
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
            logger.info("DedupCache cleanup task stopped")

    async def _cleanup_loop(self):
        """Background loop to clean expired entries."""
        while True:
            try:
                await asyncio.sleep(self._cleanup_interval)
                await self._cleanup_expired()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"DedupCache cleanup error: {e}")

    async def _cleanup_expired(self):
        """Remove all expired entries."""
        now = time.time()
        expired_keys = []

        async with self._lock:
            for key, entry in self._cache.items():
                if now > entry.expires_at:
                    expired_keys.append(key)

            for key in expired_keys:
                del self._cache[key]

        if expired_keys:
            logger.debug(f"DedupCache cleaned {len(expired_keys)} expired entries")

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            "size": len(self._cache),
            "ttl": self._ttl
        }
