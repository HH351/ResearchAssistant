from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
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
    search_router
)

# 创建数据库表
Base.metadata.create_all(bind=engine)

# 创建FastAPI应用
app = FastAPI(
    title="Research Assistant API",
    description="学术论文研究助手后端API",
    version="1.0.0"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth_router.router)
app.include_router(papers_router.router)
app.include_router(mindmap_router.router)
app.include_router(chat_router.router)
app.include_router(session_router.router)
app.include_router(idea_router.router)
app.include_router(workspace_router.router)
app.include_router(summary_router.router)
app.include_router(search_router.router)

@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "Research Assistant API",
        "version": "1.0.0",
        "status": "running"
    }

@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.API_HOST, port=settings.API_PORT)
