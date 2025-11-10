from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    # 数据库配置
    DATABASE_URL: str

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

    # MinerU API
    MINERU_API_TOKEN: str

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
