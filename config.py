#backend/config.py
from pydantic_settings import BaseSettings
from typing import List, Optional

class Settings(BaseSettings):
    # 数据库配置
    DATABASE_URL:  str 

    # 服务器配置
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8006

    # JWT配置
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # LLM API配置
    LLM_API_BASE_URL: str
    LLM_API_KEY: str
    LLM_MODEL: str = "gemini-2.5-flash-lite"

    # Semantic Scholar API
    SEMANTIC_SCHOLAR_API_KEY: str

    # Mind API 配置 (根据 docs/Mind_API_USAGE.md)
    MIND_API_HOST: str = "localhost"
    MIND_API_PORT: int = 8008
    MIND_API_TIMEOUT: float = 30.0
    MIND_API_MAX_RETRIES: int = 3
    MIND_API_MAX_CONCURRENT: int = 2  # 并发请求限制

    # Summary API 配置 (外部summary服务)
    SUMMARY_API_HOST: str = "localhost"
    SUMMARY_API_PORT: int = 8000

    # Search Agent API 配置 (外部论文搜索服务)
    SEARCH_API_HOST: str = "localhost"
    SEARCH_API_PORT: int = 8066
    DEFAULT_PAPER_COUNT: int = 10

    # Idea API 配置 (研究想法生成服务，参考 Idea_API.md)
    IDEA_API_HOST: str = "localhost"
    IDEA_API_PORT: int = 8001

    # CORS配置
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    # 文件存储路径
    UPLOAD_DIR: str = "./uploads"

    # Mindmap文件存储路径 (内容和边界框存储)
    MINDMAP_STORAGE_DIR: str = "data/mindmaps"

    # 开发环境默认用户ID
    DEV_USER_ID: str = "0000000"

    # 付费功能开关 (控制是否启用积分消费)
    ENABLE_PAID_FEATURES: bool = False

    # 各功能的光子费用配置
    PHOTON_COST_SEARCH: int = 1
    PHOTON_COST_MINDMAP: int = 5
    PHOTON_COST_CHAT: int = 5
    PHOTON_COST_IDEA_GENERATE: int = 5
    PHOTON_COST_IDEA_FEEDBACK: int = 1
    PHOTON_COST_SUMMARY: int = 5

    # 任务队列配置
    ENABLE_TASK_QUEUE: bool = True  # 队列系统总开关

    # Redis 配置 (设置后启用分布式队列，支持多 Worker)
    # 格式: redis://[[username]:[password]@]host[:port][/database]
    # 示例: redis://localhost:6379/0
    REDIS_URL: Optional[str] = None

    # 各任务类型的并发限制
    QUEUE_LIMIT_MINDMAP: int = 3
    QUEUE_LIMIT_IDEA: int = 2
    QUEUE_LIMIT_SEARCH: int = 5
    QUEUE_LIMIT_SUMMARY: int = 10

    # 各任务类型的队列容量
    QUEUE_MAX_SIZE_MINDMAP: int = 20
    QUEUE_MAX_SIZE_IDEA: int = 10
    QUEUE_MAX_SIZE_SEARCH: int = 50
    QUEUE_MAX_SIZE_SUMMARY: int = 100

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"  # 忽略未声明的环境变量（如前端 VITE_* 配置）

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]

settings = Settings()
