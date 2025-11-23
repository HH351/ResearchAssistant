## 1. Project Setup
- [ ] 1.1 Add FastAPI and uvicorn to dependencies in pyproject.toml
- [ ] 1.2 Create `paperreader/api/` package directory
- [ ] 1.3 Update config.py with API service settings (HOST, PORT, MAX_FILE_SIZE)
- [ ] 1.4 Create .env configuration template for API settings

## 2. Core API Implementation
- [ ] 2.1 Create `paperreader/api/main.py` with FastAPI application factory
- [ ] 2.2 Create `paperreader/api/models.py` with Pydantic request/response models
- [ ] 2.3 Create `paperreader/api/task_manager.py` with in-memory task store
- [ ] 2.4 Create `paperreader/api/dependencies.py` with shared dependencies
- [ ] 2.5 Create `paperreader/api/routes/mindmap.py` with mindmap endpoints

## 3. Endpoint Implementation
- [ ] 3.1 Implement `POST /api/v1/mindmap/upload` with 50MB file validation
- [ ] 3.2 Implement `POST /api/v1/mindmap/url` with URL validation
- [ ] 3.3 Implement background task processing using ThreadPoolExecutor
- [ ] 3.4 Implement `GET /api/v1/tasks/{task_id}` with task status response
- [ ] 3.5 Add query parameter support for detailed/full response format

## 4. Integration and Utilities
- [ ] 4.1 Integrate existing MindmapAgent workflow into background tasks
- [ ] 4.2 Implement file upload handling with temp directory cleanup
- [ ] 4.3 Implement task state management (pending, processing, completed, failed)
- [ ] 4.4 Add error handling and HTTP status code mapping
- [ ] 4.5 Implement 24-hour task retention with automatic cleanup

## 5. Validation and Testing
- [ ] 5.1 Create tests for API endpoints in `tests/test_api.py`
- [ ] 5.2 Add tests for task manager functionality
- [ ] 5.3 Add tests for response format validation
- [ ] 5.4 Test error scenarios (invalid files, large files, bad URLs)
- [ ] 5.5 Run full test suite and ensure all tests pass

## 6. Documentation and Deployment
- [ ] 6.1 Add API usage examples to README or separate API docs
- [ ] 6.2 Create `run_api.py` or similar script to launch the service
- [ ] 6.3 Test service startup with different environment configurations
- [ ] 6.4 Verify CLI interface (`demo.py`) still works independently
- [ ] 6.5 Run manual integration testing with real PDFs
