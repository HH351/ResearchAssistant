#!/usr/bin/env python3
"""Launch script for PaperReader FastAPI service."""

import uvicorn
from paperreader.api.main import create_app
from paperreader.config import settings

def main():
    """Run the FastAPI application."""
    app = create_app()

    uvicorn.run(
        app,
        host=settings.api_host,
        port=settings.api_port,
        log_level=settings.log_level.lower(),
    )

if __name__ == "__main__":
    main()
