# Idea Agent Integration

## ADDED Requirements

### Requirement: Task Submission
The system SHALL submit research idea generation tasks to the InternAgent API when users request idea generation, creating a persistent task record and returning task tracking information.

#### Scenario: Submit task with valid paper data
- **GIVEN** a user has selected 1-10 papers in a workspace
- **AND** the user optionally provides research interests
- **WHEN** the user submits an idea generation request via `POST /ideas/generate`
- **THEN** the system SHALL construct a task config with domain (from paper keywords), background (from paper abstracts), and constraints (from research interests)
- **AND** submit the task to InternAgent API `POST /api/v1/ideas/generate`
- **AND** create an `IdeaGenerationTask` record with status `pending`
- **AND** return response with `task_id`, `status`, and `status_url`

#### Scenario: Reject task with no papers
- **GIVEN** a user submits an idea generation request
- **WHEN** the request contains zero papers
- **THEN** the system SHALL return HTTP 400 with error message "请至少选择一篇论文作为基础"

#### Scenario: Limit maximum papers
- **GIVEN** a user submits an idea generation request with more than 10 papers
- **WHEN** the request is processed
- **THEN** the system SHALL truncate the paper list to first 10 papers
- **AND** log a warning about truncation
- **AND** proceed with task submission using truncated list

### Requirement: Task Status Polling
The system SHALL provide task status information including progress updates and final results when polled by clients.

#### Scenario: Poll running task
- **GIVEN** a task exists with status `running`
- **WHEN** the client requests `GET /ideas/tasks/{task_id}`
- **THEN** the system SHALL return status `running` and current progress message
- **AND** update the local task record with latest progress from InternAgent API

#### Scenario: Poll awaiting feedback task
- **GIVEN** a task exists with status `awaiting_feedback`
- **WHEN** the client requests `GET /ideas/tasks/{task_id}`
- **THEN** the system SHALL return status `awaiting_feedback`, current progress, and generated ideas requiring feedback

#### Scenario: Poll completed task
- **GIVEN** a task exists with status `completed`
- **WHEN** the client requests `GET /ideas/tasks/{task_id}`
- **THEN** the system SHALL return status `completed`, final progress message, and complete ideas result
- **AND** ideas result SHALL include baseline summary, generated ideas with methodology, novelty score, and reference papers

#### Scenario: Poll non-existent task
- **GIVEN** a task_id that does not exist in the database
- **WHEN** the client requests `GET /ideas/tasks/{task_id}`
- **THEN** the system SHALL return HTTP 404 with error message "任务不存在"

#### Scenario: Poll unauthorized task
- **GIVEN** a task exists owned by user A
- **WHEN** user B requests `GET /ideas/tasks/{task_id}`
- **THEN** the system SHALL return HTTP 404 (do not reveal task exists)

### Requirement: User Feedback Submission
The system SHALL accept user feedback during the idea refinement process and resume task execution with the provided feedback.

#### Scenario: Submit feedback for awaiting task
- **GIVEN** a task exists with status `awaiting_feedback`
- **WHEN** the user submits `POST /ideas/tasks/{task_id}/feedback` with feedback content
- **THEN** the system SHALL send feedback to InternAgent API `POST /api/v1/tasks/{task_id}/feedback`
- **AND** update local task status to `running`
- **AND** return response with `task_id`, success message, and `status_url`

#### Scenario: Reject feedback for non-awaiting task
- **GIVEN** a task exists with status `completed`
- **WHEN** the user attempts to submit feedback
- **THEN** the system SHALL return HTTP 400 with error message "任务状态不是 awaiting_feedback"

#### Scenario: Submit feedback for non-existent task
- **GIVEN** a task_id that does not exist
- **WHEN** the user attempts to submit feedback
- **THEN** the system SHALL return HTTP 404 with error message "任务不存在"

### Requirement: Error Handling and Resilience
The system SHALL handle InternAgent API failures gracefully with appropriate error messages and retry logic.

#### Scenario: Handle network timeout
- **GIVEN** the InternAgent API is unreachable or slow
- **WHEN** a request times out after configured timeout period (30 seconds)
- **THEN** the system SHALL retry up to 3 times with exponential backoff (1s, 2s, 4s)
- **AND** if all retries fail, return HTTP 500 with message "连接InternAgent服务失败，请检查网络"
- **AND** mark task as `failed` if applicable

#### Scenario: Handle rate limit
- **GIVEN** InternAgent API returns HTTP 429
- **WHEN** processing a request
- **THEN** the system SHALL retry up to 3 times with exponential backoff (1s, 2s, 4s)
- **AND** if rate limit persists, return HTTP 500 with message "请求过于频繁，请稍后重试"

#### Scenario: Handle service error
- **GIVEN** InternAgent API returns HTTP 500 or 503
- **WHEN** processing a request
- **THEN** the system SHALL retry up to 3 times with exponential backoff
- **AND** if service error persists, return HTTP 500 with message "想法生成服务暂时不可用"
- **AND** mark task as `failed`

### Requirement: Task Lifecycle Management
The system SHALL track task state transitions and maintain data integrity throughout the async workflow.

#### Scenario: Create task record on submission
- **GIVEN** a valid idea generation request
- **WHEN** the system submits to InternAgent API
- **THEN** the system SHALL create an `IdeaGenerationTask` record with:
  - Unique UUID `id`
  - InternAgent `task_id` from API response
  - Associated `user_id` and `workspace_id`
  - Initial status `pending`
  - Task `config` JSON (domain, background, constraints)
  - Timestamps `created_at` and `updated_at`

#### Scenario: Update task on status change
- **GIVEN** a task with status `pending`
- **WHEN** polling InternAgent API returns status `running`
- **THEN** the system SHALL update the task record:
  - Set status to `running`
  - Update `current_progress` with latest message
  - Set `updated_at` to current timestamp

#### Scenario: Store final results on completion
- **GIVEN** a task with status `running`
- **WHEN** polling InternAgent API returns status `completed`
- **THEN** the system SHALL update the task record:
  - Set status to `completed`
  - Store complete ideas in `ideas_result` JSON field
  - Update `current_progress` with final message
  - Set `updated_at` to current timestamp

### Requirement: Configuration Management
The system SHALL support configurable InternAgent API endpoints and credentials via environment variables.

#### Scenario: Load configuration on startup
- **GIVEN** environment variables `INTERN_AGENT_API_URL` and `INTERN_AGENT_API_KEY` are set
- **WHEN** the backend application starts
- **THEN** the system SHALL initialize InternAgentClient with these credentials
- **AND** validate that both URL and API key are non-empty

#### Scenario: Fail gracefully with missing config
- **GIVEN** `INTERN_AGENT_API_URL` or `INTERN_AGENT_API_KEY` is not set
- **WHEN** attempting to use InternAgentClient
- **THEN** the system SHALL log configuration error
- **AND** return HTTP 500 with message "InternAgent服务未配置"
