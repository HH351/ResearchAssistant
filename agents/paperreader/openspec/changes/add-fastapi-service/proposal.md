## Why

Currently, PaperReader only provides a CLI interface for PDF-to-mindmap conversion. This limits integration with web applications and services that need programmatic HTTP access to the conversion pipeline.

## What Changes

- **ADDED**: FastAPI HTTP service providing RESTful API for PDF-to-mindmap conversion
- **ADDED**: Two submission endpoints:
  - `POST /api/v1/mindmap/upload` - Accept PDF files via multipart upload
  - `POST /api/v1/mindmap/url` - Accept PDF URLs for remote processing
- **ADDED**: Asynchronous task processing with background worker pattern
- **ADDED**: Task status polling endpoint: `GET /api/v1/tasks/{task_id}`
- **ADDED**: Layered JSON response format (basic vs. detailed via query parameter)
- **ADDED**: In-memory task store with 24-hour retention
- **ADDED**: 50MB file size limit for uploads
- **ADDED**: Environment-based configuration for host/port

## Impact

- **New Capability**: `http-api` - HTTP service layer for PDF processing
- **Code Structure**: New `paperreader/api/` directory with FastAPI application
- **Dependencies**: Adds `fastapi` and `uvicorn` to project requirements
- **No Breaking Changes**: CLI interface (`demo.py`) remains unchanged and fully functional
- **Configuration**: New environment variables for API service settings
