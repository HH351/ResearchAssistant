"""Configuration management for PaperReader."""
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # MinerU API Configuration
    mineru_token: str = Field(
        default="",
        description="MinerU API authentication token",
    )

    # LLM Configuration
    llm_api_key: str = Field(
        default="",
        description="LLM provider API key",
    )
    llm_base_url: str = Field(
        default="https://openrouter.ai/api/v1",
        description="LLM API base URL",
    )
    llm_model: str = Field(
        default="gpt-4o-mini",
        description="LLM model name",
    )

    # HTTP & Polling Configuration
    request_timeout: int = Field(
        default=30,
        description="HTTP request timeout in seconds",
    )
    upload_timeout: int = Field(
        default=120,
        description="File upload timeout in seconds (longer for large files and DNS issues)",
    )
    poll_max_retry: int = Field(
        default=40,
        description="Maximum polling retry attempts",
    )

    # Directory Configuration
    download_dir: str = Field(
        default="data/downloads",
        description="Directory for downloaded results",
    )
    upload_temp_dir: str = Field(
        default="data/uploads",
        description="Temporary directory for file uploads",
    )

    # Logging Configuration
    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR)",
    )

    # API Service Configuration
    api_host: str = Field(
        default="0.0.0.0",
        description="API service host address",
    )
    api_port: int = Field(
        default=8000,
        description="API service port",
    )
    api_max_file_size: int = Field(
        default=52428800,  # 50MB in bytes
        description="Maximum file upload size in bytes",
    )
    api_task_retention_hours: int = Field(
        default=24,
        description="Task retention time in hours",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    def ensure_directories(self) -> None:
        """Create data directories if they don't exist."""
        Path(self.download_dir).mkdir(parents=True, exist_ok=True)
        Path(self.upload_temp_dir).mkdir(parents=True, exist_ok=True)


# Global settings instance
settings = Settings()
