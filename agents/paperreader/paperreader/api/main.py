"""FastAPI application factory and configuration."""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from paperreader.api.routes import mindmap, summary
from paperreader.api.models import ErrorResponse
from paperreader.config import validate_config, settings
from paperreader.utils.logging_config import setup_logging

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager.

    Validates configuration on startup and manages application lifecycle.

    Args:
        app: FastAPI application instance

    Raises:
        RuntimeError: If configuration validation fails

    Note:
        Set SKIP_CONFIG_VALIDATION=true environment variable to skip
        validation during development.
    """
    logger.info("Starting PaperReader API service...")

    # Validate configuration on startup
    is_valid, errors = validate_config()
    if not is_valid:
        logger.error("Configuration validation failed:")
        for error in errors:
            logger.error(f"  - {error}")
        logger.error("Set environment variables or create .env file")
        logger.error("Use SKIP_CONFIG_VALIDATION=true to bypass validation (development only)")
        raise RuntimeError("Invalid configuration. Check logs for details.")

    logger.info("Configuration validated successfully")
    yield
    logger.info("Shutting down PaperReader API service...")


def create_app() -> FastAPI:
    """Create and configure FastAPI application.

    Returns:
        Configured FastAPI application
    """
    app = FastAPI(
        title="PaperReader API",
        description="HTTP API for PDF-to-mindmap conversion with source traceability",
        version="0.1.0",
        lifespan=lifespan,
    )

    # Configure CORS for static image access from frontend
    # CORS_ORIGINS can be set via environment variable, defaults to common dev ports
    cors_origins_str = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000,http://localhost:8006")
    cors_origins = [origin.strip() for origin in cors_origins_str.split(",")]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["Content-Length", "Content-Type"],
    )
    logger.info(f"CORS configured for origins: {cors_origins}")

    # Include routers
    app.include_router(mindmap.router, prefix="/api/v1", tags=["mindmap"])
    app.include_router(summary.router, prefix="/api/v1", tags=["summary"])

    # Mount static files for serving extracted PDF images
    # Images are stored in download_dir after MinerU extraction
    download_path = Path(settings.download_dir)
    download_path.mkdir(parents=True, exist_ok=True)  # Ensure directory exists
    app.mount("/static/images", StaticFiles(directory=str(download_path)), name="images")
    logger.info(f"Mounted static images directory: {download_path}")

    # Exception handlers
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request, exc):
        """Handle HTTP exceptions."""
        # Handle case where exc.detail is a dict (e.g., {'error': 'code', 'detail': 'msg'})
        if isinstance(exc.detail, dict):
            error_code = exc.detail.get('error', 'unknown_error')
            # Handle None values - get('detail') can return None if key exists but value is None
            message = exc.detail.get('detail') if exc.detail.get('detail') is not None else str(exc.detail)
        else:
            error_code = str(exc.detail)
            message = str(exc.detail)

        # Ensure both error_code and message are strings (defensive validation)
        if not isinstance(error_code, str):
            error_code = str(error_code)
        if not isinstance(message, str):
            message = str(message)

        logger.debug(f"HTTPException {exc.status_code}: error_code={error_code}, message={message}")

        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(error=error_code, message=message).model_dump(),
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request, exc):
        """Handle unexpected exceptions."""
        logger.exception(f"Unexpected error: {exc}")
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(
                error="internal_error", message="An unexpected error occurred"
            ).model_dump(),
        )

    return app
