## ADDED Requirements

### Requirement: HTTP API Service
The system SHALL provide a FastAPI-based HTTP service for accessing PDF-to-mindmap conversion capabilities via RESTful endpoints.

#### Scenario: Service startup with environment configuration
- **GIVEN** configuration variables are set (`API_HOST`, `API_PORT`)
- **WHEN** the API service is started
- **THEN** it binds to the specified host and port
- **AND** it loads the FastAPI application with all routes

### Requirement: PDF File Upload Endpoint
The system SHALL accept PDF files via `POST /api/v1/mindmap/upload` with multipart/form-data encoding.

#### Scenario: Valid PDF file upload
- **GIVEN** a valid PDF file (≤50MB) is uploaded with correct Content-Type
- **WHEN** a client sends POST request to `/api/v1/mindmap/upload`
- **THEN** the system validates file size and type
- **AND** returns a JSON response with task_id and status "pending"
- **AND** HTTP status code is 202 (Accepted)

#### Scenario: Oversized file rejection
- **GIVEN** a PDF file > 50MB is uploaded
- **WHEN** the request is processed
- **THEN** the system rejects the file
- **AND** returns HTTP status 413 (Payload Too Large)
- **AND** error message indicates file size limit

### Requirement: PDF URL Submission Endpoint
The system SHALL accept PDF URLs via `POST /api/v1/mindmap/url` for remote PDF processing.

#### Scenario: Valid PDF URL submission
- **GIVEN** a valid, accessible PDF URL is provided in the request body
- **WHEN** a client sends POST request to `/api/v1/mindmap/url`
- **THEN** the system validates URL format and accessibility
- **AND** returns a JSON response with task_id and status "pending"
- **AND** HTTP status code is 202 (Accepted)

#### Scenario: Invalid or inaccessible URL
- **GIVEN** an invalid or inaccessible PDF URL is provided
- **WHEN** the request is processed
- **THEN** the system returns HTTP status 400 (Bad Request)
- **AND** error message indicates the URL is invalid or inaccessible

### Requirement: Asynchronous Task Processing
The system SHALL process PDF-to-mindmap conversions asynchronously in background workers.

#### Scenario: Task moves through processing states
- **GIVEN** a task is submitted via upload or URL endpoint
- **WHEN** the task is queued for processing
- **THEN** the system creates a BackgroundTask that calls MindmapAgent workflow
- **AND** task status transitions: pending → processing → completed or failed
- **AND** results are stored in the task store for later retrieval

### Requirement: Task Status Polling Endpoint
The system SHALL provide `GET /api/v1/tasks/{task_id}` to check task status and retrieve results.

#### Scenario: Query pending task
- **GIVEN** a task with status "pending" or "processing"
- **WHEN** a client queries `GET /api/v1/tasks/{task_id}`
- **THEN** the system returns task status and metadata
- **AND** mindmap data is NOT included in the response

#### Scenario: Query completed task with basic format
- **GIVEN** a task with status "completed"
- **WHEN** a client queries without `?detail=full` parameter
- **THEN** the system returns basic response with:
  - task_id, status, created_at, completed_at
  - mindmap summary (node count, depth)
  - validation_report overview
- **AND** full mindmap_json and source_map are NOT included

#### Scenario: Query completed task with detailed format
- **GIVEN** a task with status "completed"
- **WHEN** a client queries with `?detail=full` parameter
- **THEN** the system returns complete response with:
  - task_id, status, created_at, completed_at
  - full mindmap_json tree structure
  - validation_report details
  - source_map for traceability
  - metadata about the PDF (page count, etc.)

#### Scenario: Query failed task
- **GIVEN** a task with status "failed"
- **WHEN** a client queries the task
- **THEN** the system returns error details and failure reason
- **AND** HTTP status code is 200 (task exists) with error information in body

#### Scenario: Query non-existent task
- **GIVEN** an invalid or expired task_id
- **WHEN** a client queries the task
- **THEN** the system returns HTTP status 404 (Not Found)

### Requirement: Task Store with Automatic Cleanup
The system SHALL maintain an in-memory task store with automatic cleanup of tasks older than 24 hours.

#### Scenario: Task cleanup runs periodically
- **GIVEN** tasks exist with age > 24 hours
- **WHEN** cleanup runs (on schedule or at new task creation)
- **THEN** expired tasks are removed from memory
- **AND** associated temporary files are deleted

### Requirement: Error Handling and Status Codes
The system SHALL return appropriate HTTP status codes for different error conditions.

#### Scenario: Malformed request
- **WHEN** a client sends invalid JSON or malformed data
- **THEN** the system returns HTTP status 422 (Unprocessable Entity)
- **AND** error message describes the validation failure

#### Scenario: Internal processing error
- **GIVEN** an unexpected error occurs during PDF processing
- **WHEN** the background task fails
- **THEN** the task status is set to "failed"
- **AND** error details are stored for retrieval via task status endpoint
