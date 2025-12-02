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
    llm_max_retries: int = Field(
        default=3,
        description="Maximum retry attempts for LLM API calls",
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
    mineru_poll_task_timeout: int = Field(
        default=300,
        description="MinerU task polling timeout in seconds (default: 5 minutes)",
    )
    mineru_poll_batch_timeout: int = Field(
        default=600,
        description="MinerU batch polling timeout in seconds (default: 10 minutes)",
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

    # Streaming Configuration
    streaming_chunk_size: int = Field(
        default=2,
        description="Number of characters per SSE chunk for smooth streaming output (1-10)",
    )

    # PDF Download Configuration (Aria2)
    pdf_download_use_aria2: bool = Field(
        default=True,
        description="Use aria2 for PDF downloads (faster, with resume support). Falls back to requests if unavailable.",
    )
    pdf_download_timeout: int = Field(
        default=120,
        description="PDF download timeout in seconds",
    )
    aria2_connections: int = Field(
        default=8,
        description="Number of connections per server for aria2 downloads (1-16)",
    )
    aria2_max_tries: int = Field(
        default=5,
        description="Maximum retry attempts for aria2 downloads",
    )
    aria2_retry_wait: int = Field(
        default=3,
        description="Seconds to wait between aria2 retry attempts",
    )
    aria2_split: int = Field(
        default=8,
        description="Number of parts to split file for parallel download",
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


def validate_config() -> tuple[bool, list[str]]:
    """Validate critical configuration on startup.

    Checks for required configuration values and validates timeout ranges.
    Use SKIP_CONFIG_VALIDATION=true environment variable to skip validation
    during development.

    Returns:
        Tuple of (is_valid, error_messages):
            - is_valid: True if all validation checks pass, False otherwise
            - error_messages: List of specific validation errors (empty if valid)

    Example:
        >>> is_valid, errors = validate_config()
        >>> if not is_valid:
        ...     for error in errors:
        ...         print(f"Config error: {error}")
    """
    import os

    # Check if validation should be skipped
    if os.getenv("SKIP_CONFIG_VALIDATION", "").lower() in ("true", "1", "yes"):
        return (True, [])

    errors = []

    # Check required authentication tokens
    if not settings.mineru_token:
        errors.append(
            "MINERU_TOKEN not configured. "
            "Set environment variable or add to .env file. "
            "Obtain token from https://mineru.net/settings"
        )

    if not settings.llm_api_key:
        errors.append(
            "LLM_API_KEY not configured. "
            "Set environment variable or add to .env file."
        )

    # Validate timeout ranges (must be positive)
    if settings.request_timeout <= 0:
        errors.append(
            f"REQUEST_TIMEOUT must be greater than 0 (current: {settings.request_timeout})"
        )

    if settings.upload_timeout <= 0:
        errors.append(
            f"UPLOAD_TIMEOUT must be greater than 0 (current: {settings.upload_timeout})"
        )

    if settings.mineru_poll_task_timeout <= 0:
        errors.append(
            f"MINERU_POLL_TASK_TIMEOUT must be greater than 0 (current: {settings.mineru_poll_task_timeout})"
        )

    if settings.mineru_poll_batch_timeout <= 0:
        errors.append(
            f"MINERU_POLL_BATCH_TIMEOUT must be greater than 0 (current: {settings.mineru_poll_batch_timeout})"
        )

    return (len(errors) == 0, errors)
