"""
Redis-based Dedup Cache - Distributed TTL cache for task deduplication.

Supports multi-worker deployments with shared deduplication state.
"""
import hashlib
import json
import logging
import time
from dataclasses import dataclass, asdict
from typing import Dict, Optional, Any

import redis.asyncio as redis

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """Cache entry with TTL tracking."""
    task_id: str
    status: str
    created_at: float
    expires_at: float
    data: Optional[Dict[str, Any]] = None

    def to_json(self) -> str:
        """Serialize entry to JSON."""
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, json_str: str) -> "CacheEntry":
        """Deserialize entry from JSON."""
        data = json.loads(json_str)
        return cls(**data)


class RedisDedupCache:
    """
    Redis-based TTL cache for task deduplication.

    Key format: dedup:{user_id}:{resource_id}:{task_type}
    """

    DEFAULT_TTL = 600  # 10 minutes (reduced from 30 min for faster retry)

    def __init__(self, redis_client: redis.Redis, ttl: int = DEFAULT_TTL):
        """
        Initialize Redis dedup cache.

        Args:
            redis_client: Async Redis client
            ttl: Time-to-live in seconds (default: 10 min)
        """
        self.redis = redis_client
        self._ttl = ttl
        self._prefix = "dedup:"

        logger.info(f"RedisDedupCache initialized: ttl={ttl}s")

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

    def _full_key(self, key: str) -> str:
        """Get full Redis key with prefix."""
        return f"{self._prefix}{key}"

    async def get(self, key: str) -> Optional[CacheEntry]:
        """
        Get entry from cache if not expired.

        Args:
            key: Dedup key

        Returns:
            Cache entry or None if not found/expired
        """
        full_key = self._full_key(key)
        entry_json = await self.redis.get(full_key)

        if entry_json is None:
            return None

        if isinstance(entry_json, bytes):
            entry_json = entry_json.decode()

        entry = CacheEntry.from_json(entry_json)

        # Check expiration (Redis handles this, but double-check)
        if time.time() > entry.expires_at:
            await self.redis.delete(full_key)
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

        full_key = self._full_key(key)
        await self.redis.set(full_key, entry.to_json(), ex=actual_ttl)

        logger.debug(f"RedisDedupCache set: key={key}, task_id={task_id}, status={status}")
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
        full_key = self._full_key(key)
        entry_json = await self.redis.get(full_key)

        if entry_json is None:
            return False

        if isinstance(entry_json, bytes):
            entry_json = entry_json.decode()

        entry = CacheEntry.from_json(entry_json)
        entry.status = status

        # Get remaining TTL
        ttl = await self.redis.ttl(full_key)
        if ttl > 0:
            await self.redis.set(full_key, entry.to_json(), ex=ttl)
        else:
            await self.redis.set(full_key, entry.to_json(), ex=self._ttl)

        return True

    async def delete(self, key: str) -> bool:
        """
        Remove entry from cache.

        Args:
            key: Dedup key

        Returns:
            True if entry was deleted, False if not found
        """
        full_key = self._full_key(key)
        result = await self.redis.delete(full_key)
        return result > 0

    async def start_cleanup(self):
        """No-op: Redis handles TTL expiration automatically."""
        logger.info("RedisDedupCache: Redis handles TTL expiration automatically")

    async def stop_cleanup(self):
        """No-op: Redis handles TTL expiration automatically."""
        pass

    async def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        # Count keys with our prefix
        cursor = 0
        count = 0
        while True:
            cursor, keys = await self.redis.scan(
                cursor=cursor,
                match=f"{self._prefix}*",
                count=100
            )
            count += len(keys)
            if cursor == 0:
                break

        return {
            "size": count,
            "ttl": self._ttl,
            "backend": "redis"
        }
