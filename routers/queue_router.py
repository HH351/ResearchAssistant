"""
Queue Router - Endpoints for queue status and statistics.
"""
import asyncio
import logging
import random
from fastapi import APIRouter
from pydantic import BaseModel
from config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/queue", tags=["任务队列"])


class StressTestRequest(BaseModel):
    """压测请求模型"""
    task_id: str = "test-task"
    delay_ms: int = 100  # 模拟处理延迟(毫秒)


@router.get("/stats")
async def get_queue_stats():
    """
    获取任务队列统计信息（公开端点，用于监控）

    返回各任务类型的队列深度、并发限制等信息
    """
    if not settings.ENABLE_TASK_QUEUE:
        return {
            "enabled": False,
            "message": "任务队列系统未启用"
        }

    try:
        from services.task_queue_manager import get_queue_manager
        queue_manager = get_queue_manager()
        
        # 使用异步方法获取详细统计
        stats = await queue_manager.get_stats_async()

        return {
            "enabled": stats.get("enabled", False),
            "backend": stats.get("backend", "unknown"),
            "worker_id": stats.get("worker_id", "unknown"),
            "queues": stats.get("queues", {}),
            "workers": stats.get("workers", {}),
            "dedup_cache": stats.get("dedup_cache", {}),
            "total_tasks": stats.get("total_tasks", 0)
        }
    except Exception as e:
        logger.error(f"Failed to get queue stats: {e}")
        return {
            "enabled": False,
            "error": str(e)
        }


@router.get("/health")
async def queue_health():
    """
    队列系统健康检查

    用于监控队列系统是否正常运行
    """
    if not settings.ENABLE_TASK_QUEUE:
        return {
            "status": "disabled",
            "message": "任务队列系统未启用"
        }

    try:
        from services.task_queue_manager import get_queue_manager
        queue_manager = get_queue_manager()
        stats = await queue_manager.get_stats_async()

        # Check if workers are running
        workers = stats.get("workers", {})
        workers_healthy = all(
            w.get("running", False)
            for w in workers.values()
        ) if workers else False

        # Get queue depths
        queues = stats.get("queues", {})
        queue_depths = {
            task_type: q.get("depth", 0)
            for task_type, q in queues.items()
        }

        return {
            "status": "healthy" if workers_healthy else "degraded",
            "backend": stats.get("backend", "unknown"),
            "worker_id": stats.get("worker_id", "unknown"),
            "workers_running": workers_healthy,
            "queue_depths": queue_depths
        }
    except Exception as e:
        logger.error(f"Queue health check failed: {e}")
        return {
            "status": "error",
            "error": str(e)
        }


@router.post("/stress-test")
async def stress_test_endpoint(request: StressTestRequest):
    """
    队列压测端点 - 模拟队列任务执行

    不需要真实的 paper_id，只测试队列的排队和并发控制能力。

    - task_id: 任务标识
    - delay_ms: 模拟处理延迟(毫秒)
    """
    if not settings.ENABLE_TASK_QUEUE:
        return {
            "status": "skipped",
            "message": "队列未启用，直接返回"
        }

    try:
        from services.task_queue_manager import get_queue_manager
        queue_manager = get_queue_manager()

        # 定义模拟任务
        async def mock_task():
            # 模拟处理延迟 (添加随机抖动)
            jitter = random.uniform(0.8, 1.2)
            await asyncio.sleep(request.delay_ms * jitter / 1000)
            return {"task_id": request.task_id, "processed": True}

        # 通过队列执行
        result = await queue_manager.execute(
            task_type="mindmap",  # 使用 mindmap 队列测试
            task_id=request.task_id,
            task_func=mock_task
        )

        return {
            "status": "completed",
            "result": result
        }
    except Exception as e:
        logger.error(f"Stress test failed: {e}")
        return {
            "status": "error",
            "error": str(e)
        }
