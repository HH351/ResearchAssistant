from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os
from config import settings
from database import engine, Base

# 导入路由
from routers import (
    auth_router,
    papers_router,
    mindmap_router,
    chat_router,
    session_router,
    idea_router,
    workspace_router,
    summary_router,
    search_router,
    config_router,
    queue_router
)

# 创建数据库表
Base.metadata.create_all(bind=engine)

# 配置日志
logger = logging.getLogger(__name__)


# 应用生命周期管理
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup/shutdown events."""
    # Startup
    logger.info("Starting application...")

    # Initialize task queue if enabled
    if settings.ENABLE_TASK_QUEUE:
        try:
            from services.task_queue_manager import get_queue_manager
            from services.executors.mindmap_executor import mindmap_executor
            from services.executors.idea_executor import idea_executor
            from services.executors.search_executor import search_executor

            queue_manager = get_queue_manager()

            # Register executors for each task type
            queue_manager.register_executor("mindmap", mindmap_executor)
            queue_manager.register_executor("idea", idea_executor)
            queue_manager.register_executor("search", search_executor)
            logger.info("Registered mindmap, idea, and search executors")

            await queue_manager.start()
            logger.info("Task queue system started")
        except Exception as e:
            logger.error(f"Failed to start task queue: {e}")
            # Continue without queue - graceful degradation

    yield

    # Shutdown
    logger.info("Shutting down application...")

    if settings.ENABLE_TASK_QUEUE:
        try:
            from services.task_queue_manager import get_queue_manager
            queue_manager = get_queue_manager()
            await queue_manager.stop()
            logger.info("Task queue system stopped")
        except Exception as e:
            logger.error(f"Error stopping task queue: {e}")


# 创建FastAPI应用
# root_path 用于在反向代理后面部署（如部署在 /apps/easyresearch 路径下）
app = FastAPI(
    title="Research Assistant API",
    description="学术论文研究助手后端API",
    version="1.0.0",
    root_path=os.environ.get("ROOT_PATH", ""),  # 从环境变量读取，默认为空
    lifespan=lifespan  # 生命周期管理
)

# 配置CORS
# 添加常见的开发服务器地址
dev_origins = [
    "http://localhost:5173",
    "http://localhost:3000",
    "http://localhost:8000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:8000",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list + dev_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# 挂载静态文件目录
static_dir = os.path.join(os.path.dirname(__file__), "static")
app.mount("/assets", StaticFiles(directory=os.path.join(static_dir, "assets")), name="assets")

# 注册路由 - 所有API路由使用 /api 前缀，避免与前端SPA路由冲突
app.include_router(auth_router.router, prefix="/api")
app.include_router(papers_router.router, prefix="/api")
app.include_router(mindmap_router.router, prefix="/api")
app.include_router(chat_router.router, prefix="/api")
app.include_router(session_router.router, prefix="/api")
app.include_router(idea_router.router, prefix="/api")
app.include_router(workspace_router.router, prefix="/api")
app.include_router(summary_router.router)  # 已有 /api/v1 前缀
app.include_router(search_router.router)   # 已有 /api/v1 前缀
app.include_router(config_router.router, prefix="/api")  # 付费配置接口
app.include_router(queue_router.router, prefix="/api")  # 任务队列状态接口


@app.get("/")
async def root():
    """根路径 - 返回前端页面"""
    static_dir = os.path.join(os.path.dirname(__file__), "static")
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {
        "message": "Research Assistant API",
        "version": "1.0.0",
        "status": "running"
    }

@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


@app.get("/{path:path}")
async def spa_catch_all(path: str):
    """SPA catch-all路由 - 返回index.html支持前端路由刷新"""
    static_dir = os.path.join(os.path.dirname(__file__), "static")
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"error": "Frontend not found", "path": path}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.API_HOST, port=settings.API_PORT)
