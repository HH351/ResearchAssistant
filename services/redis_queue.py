"""
基于 Redis 的任务队列 - 支持分布式队列和位置跟踪。

每个任务类型 (task_type) 对应一个 任务队列，任务队列的管理依赖于多个 Redis 键 来存储不同的数据：

    主队列（queue:{task_type}）：存储任务的排队顺序。

    任务元数据（task:{task_id}）：存储任务的详细信息。

    任务持续时间（duration:{task_type}）：存储任务的持续时间样本。

    任务统计信息（stats:{task_type}）：存储队列的统计信息。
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
    """任务生命周期状态"""
    QUEUED = "queued"  # 排队中
    RUNNING = "running"  # 处理中
    COMPLETED = "completed"  # 已完成
    FAILED = "failed"  # 失败


@dataclass
class QueuedTask:
    """表示队列中的任务"""
    task_id: str  # 任务 ID
    task_type: str  # 任务类型
    user_id: str  # 用户 ID
    resource_id: str  # 资源 ID
    params: Dict[str, Any]  # 任务参数
    created_at: float = field(default_factory=time.time)  # 创建时间
    status: TaskStatus = TaskStatus.QUEUED  # 任务状态
    result: Any = None  # 任务结果
    error: Optional[str] = None  # 错误信息（如果有）
    started_at: Optional[float] = None  # 任务开始时间
    completed_at: Optional[float] = None  # 任务完成时间

    def to_json(self) -> str:
        """将任务序列化为 JSON 字符串"""
        data = asdict(self)  # 将任务对象转为字典
        data["status"] = self.status.value  # 状态转为字符串
        return json.dumps(data)  # 转为 JSON 格式字符串

    @classmethod
    def from_json(cls, json_str: str) -> "QueuedTask":
        """从 JSON 字符串反序列化为任务对象"""
        data = json.loads(json_str)  # 反序列化 JSON 字符串
        data["status"] = TaskStatus(data["status"])  # 将状态转为枚举类型
        return cls(**data)  # 创建任务对象并返回


class RedisTaskQueue:
    """
    基于 Redis 的异步任务队列，支持位置跟踪。

    使用：
    - LIST 用于 FIFO 队列：queue:{task_type}
    - HASH 用于任务元数据：task:{task_id}
    - STRING 用于任务持续时间样本：duration:{task_type}
    """

    def __init__(
        self,
        redis_client: redis.Redis,  # Redis 客户端
        task_type: str,  # 任务类型标识（如 mindmap, idea, search, summary）
        max_size: int = 50,  # 最大队列大小
        avg_duration: float = 30.0  # 默认任务平均持续时间，用于估算等待时间
    ):
        """
        初始化 Redis 任务队列。

        参数：
            redis_client: 异步 Redis 客户端
            task_type: 任务类型标识
            max_size: 最大队列大小，超出后拒绝新任务
            avg_duration: 默认的任务平均持续时间，用于等待时间估算
        """
        self.redis = redis_client
        self.task_type = task_type
        self.max_size = max_size
        self.avg_duration = avg_duration

        # Redis 键的前缀
        self._queue_key = f"queue:{task_type}"  # 任务队列的 Redis 键
        self._task_prefix = f"task:"  # 任务元数据的 Redis 键前缀
        self._duration_key = f"duration:{task_type}"  # 任务持续时间的 Redis 键
        self._stats_key = f"stats:{task_type}"  # 队列统计的 Redis 键

        logger.info(
            f"RedisTaskQueue[{task_type}] 初始化完成: "
            f"max_size={max_size}, avg_duration={avg_duration}s"
        )

    async def _get_queue_depth(self) -> int:
        """从 Redis 获取当前队列深度"""
        return await self.redis.llen(self._queue_key)

    @property
    async def depth(self) -> int:
        """获取当前队列中任务的数量"""
        return await self._get_queue_depth()

    async def is_full(self) -> bool:
        """检查队列是否已满"""
        return await self._get_queue_depth() >= self.max_size

    async def enqueue(self, task: QueuedTask) -> int:
        """
        将任务添加到队列。

        参数：
            task: 要添加的任务对象

        返回：
            队列中的位置（1 为首位）

        异常：
            QueueFullError: 如果队列已满
        """
        # 检查队列是否已满
        current_depth = await self._get_queue_depth()
        if current_depth >= self.max_size:
            raise QueueFullError(
                f"队列[{self.task_type}]已满 ({self.max_size} 个任务)"
            )

        # 存储任务元数据
        task_key = f"{self._task_prefix}{task.task_id}"
        await self.redis.set(task_key, task.to_json(), ex=86400)  # 设置 24 小时过期时间

        # 将任务添加到队列（使用 RPUSH 实现 FIFO）
        await self.redis.rpush(self._queue_key, task.task_id)

        # 获取队列位置（1-based）
        position = await self._get_queue_depth()

        logger.info(
            f"RedisTaskQueue[{self.task_type}] 添加任务 task_id={task.task_id}, "
            f"位置={position}"
        )
        return position

    async def dequeue(self, timeout: float = 0) -> Optional[QueuedTask]:
        """
        从队列中获取下一个任务。

        参数：
            timeout: 等待任务的超时时间（0 表示永远等待）

        返回：
            要处理的任务，或如果超时则返回 None
        """
        # BLPOP 阻塞直到任务可用
        result = await self.redis.blpop(self._queue_key, timeout=timeout)

        if result is None:
            return None

        _, task_id = result
        if isinstance(task_id, bytes):
            task_id = task_id.decode()

        # 获取任务元数据
        task_key = f"{self._task_prefix}{task_id}"
        task_json = await self.redis.get(task_key)

        if task_json is None:
            logger.warning(f"未找到任务元数据 {task_id}")
            return None

        if isinstance(task_json, bytes):
            task_json = task_json.decode()

        task = QueuedTask.from_json(task_json)
        task.status = TaskStatus.RUNNING  # 设置任务状态为 RUNNING
        task.started_at = time.time()  # 记录任务开始时间

        # 更新任务元数据
        await self.redis.set(task_key, task.to_json(), ex=86400)

        logger.info(
            f"RedisTaskQueue[{self.task_type}] 从队列中取出任务 task_id={task.task_id}"
        )
        return task

    async def get_position(self, task_id: str) -> Optional[int]:
        """
        获取任务在队列中的位置。

        参数：
            task_id: 任务的标识符

        返回：
            1-based 的队列位置，如果任务不在队列中则返回 None
        """
        # 获取队列中的所有任务 ID（LRANGE）
        items = await self.redis.lrange(self._queue_key, 0, -1)

        for i, item in enumerate(items):
            if isinstance(item, bytes):
                item = item.decode()
            if item == task_id:
                return i + 1

        return None

    async def get_task(self, task_id: str) -> Optional[QueuedTask]:
        """根据任务 ID 获取任务对象"""
        task_key = f"{self._task_prefix}{task_id}"
        task_json = await self.redis.get(task_key)

        if task_json is None:
            return None

        if isinstance(task_json, bytes):
            task_json = task_json.decode()

        return QueuedTask.from_json(task_json)

    async def update_task(self, task: QueuedTask):
        """更新 Redis 中的任务元数据"""
        task_key = f"{self._task_prefix}{task.task_id}"
        await self.redis.set(task_key, task.to_json(), ex=86400)

    async def requeue(self, task: QueuedTask):
        """
        将任务重新放入队列的前面。

        当工作者无法获取任务时，将任务重新加入队列的最前面（LPUSH）。

        参数：
            task: 要重新排队的任务
        """
        # 重置任务状态为 QUEUED
        task.status = TaskStatus.QUEUED
        task.started_at = None

        # 更新任务元数据
        task_key = f"{self._task_prefix}{task.task_id}"
        await self.redis.set(task_key, task.to_json(), ex=86400)

        # 将任务放到队列前端（LPUSH）
        await self.redis.lpush(self._queue_key, task.task_id)

        logger.info(
            f"RedisTaskQueue[{self.task_type}] 将任务 task_id={task.task_id} "
            f"重新排到队列前端"
        )

    async def estimate_wait_time(self, position: int) -> int:
        """
        根据任务在队列中的位置和平均持续时间估算等待时间。

        参数：
            position: 队列位置（1-based）

        返回：
            估算的等待时间（秒）
        """
        avg = await self._get_avg_duration()
        return int(position * avg)

    async def _get_avg_duration(self) -> float:
        """获取任务的平均持续时间（从最近的样本中计算）"""
        samples = await self.redis.lrange(self._duration_key, 0, 19)
        if not samples:
            return self.avg_duration

        durations = [float(s) for s in samples]
        return sum(durations) / len(durations)

    async def record_duration(self, duration: float):
        """记录任务的持续时间，用于后续的等待时间估算"""
        await self.redis.lpush(self._duration_key, str(duration))
        await self.redis.ltrim(self._duration_key, 0, 19)  # 保留最近的 20 个样本

    async def get_stats(self) -> Dict[str, Any]:
        """获取队列统计信息"""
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
    """当队列已满时抛出此异常"""
    pass
