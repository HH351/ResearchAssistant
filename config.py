#backend/config.py
from pydantic_settings import BaseSettings
from typing import List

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
    LLM_MODEL: str = "qwen-plus"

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

    # 开发环境默认用户ID
    DEV_USER_ID: str = "0000000"

    class Config:
        env_file = ".env"
        case_sensitive = True

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]

settings = Settings()
