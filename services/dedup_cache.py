"""
内存型去重缓存,基于TTL(过期时间)防止任务重复提交，适合单机环境。
用于存储和检索任务状态，防止用户在短时间内重复提交相同任务。
Key格式: {user_id}:{resource_id}:{task_type}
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
    """缓存条目，带有TTL（过期时间）跟踪。"""
    task_id: str
    status: str
    created_at: float
    expires_at: float
    data: Optional[Dict[str, Any]] = None


class DedupCache:
    """
    内存型TTL缓存，用于任务去重。

    Key格式: {user_id}:{resource_id}:{task_type}
    """

    DEFAULT_TTL = 600  # 默认TTL时间为600秒（10分钟，减少了原先30分钟的时间，以便更快重试）

    def __init__(self, ttl: int = DEFAULT_TTL, cleanup_interval: int = 60):
        """
        初始化去重缓存。

        参数:
            ttl: 存活时间（单位：秒，默认：600秒）
            cleanup_interval: 清理过期条目的间隔时间（单位：秒，默认：60秒）
        """
        self._cache: Dict[str, CacheEntry] = {}
        self._lock = asyncio.Lock()
        self._ttl = ttl
        self._cleanup_interval = cleanup_interval
        self._cleanup_task: Optional[asyncio.Task] = None

        logger.info(f"DedupCache 初始化: ttl={ttl}s, cleanup_interval={cleanup_interval}s")

    @staticmethod
    def make_key(user_id: str, resource_id: str, task_type: str) -> str:
        """
        生成去重缓存的键值。

        参数:
            user_id: 用户标识
            resource_id: 资源标识（例如论文ID或查询哈希值）
            task_type: 任务类型（例如 mindmap, idea, search, summary）

        返回:
            返回去重键值字符串
        """
        return f"{user_id}:{resource_id}:{task_type}"

    @staticmethod
    def hash_query(query: str) -> str:
        """对查询进行哈希处理，用于生成resource_id。"""
        return hashlib.md5(query.encode()).hexdigest()[:16]

    async def get(self, key: str) -> Optional[CacheEntry]:
        """
        从缓存中获取条目，若未过期。

        参数:
            key: 去重键值

        返回:
            如果缓存中存在且未过期，返回缓存条目；否则返回 None
        """
        async with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return None

            # 检查是否已过期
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
        设置或更新缓存条目。

        参数:
            key: 去重键值
            task_id: 任务标识
            status: 当前任务状态
            data: 可选的附加数据
            ttl: 可选的自定义TTL（未指定则使用默认TTL）

        返回:
            返回创建/更新的缓存条目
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

        logger.debug(f"DedupCache 设置: key={key}, task_id={task_id}, status={status}")
        return entry

    async def update_status(self, key: str, status: str) -> bool:
        """
        更新已存在条目的状态。

        参数:
            key: 去重键值
            status: 新状态

        返回:
            如果条目已更新返回 True，未找到条目则返回 False
        """
        async with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return False

            entry.status = status
            return True

    async def delete(self, key: str) -> bool:
        """
        从缓存中删除条目。

        参数:
            key: 去重键值

        返回:
            如果条目删除成功返回 True，未找到条目返回 False
        """
        async with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False

    async def start_cleanup(self):
        """启动后台清理任务。"""
        if self._cleanup_task is None or self._cleanup_task.done():
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())
            logger.info("DedupCache 清理任务已启动")

    async def stop_cleanup(self):
        """停止后台清理任务。"""
        if self._cleanup_task and not self._cleanup_task.done():
            """self._cleanup_task.cancel() 会尝试取消清理任务。
            然后通过 await self._cleanup_task 等待任务的取消操作完成。"""
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
            logger.info("DedupCache 清理任务已停止")

    async def _cleanup_loop(self):
        """后台循环，定期清理过期的条目。"""
        while True:
            try:
                await asyncio.sleep(self._cleanup_interval)
                await self._cleanup_expired()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"DedupCache 清理错误: {e}")

    async def _cleanup_expired(self):
        """移除所有过期的条目。"""
        now = time.time()
        expired_keys = []

        async with self._lock:
            for key, entry in self._cache.items():
                if now > entry.expires_at:
                    expired_keys.append(key)

            for key in expired_keys:
                del self._cache[key]

        if expired_keys:
            logger.debug(f"DedupCache 清理了 {len(expired_keys)} 个过期条目")

    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息。"""
        return {
            "size": len(self._cache),
            "ttl": self._ttl
        }
