# Implementation Tasks

## 1. Backend Infrastructure
- [ ] 1.1 Create `IdeaGenerationTask` database model with fields: `task_id`, `user_id`, `workspace_id`, `status`, `config`, `progress`, `ideas_result`, `created_at`, `updated_at`
- [ ] 1.2 Create database migration adding `idea_generation_tasks` table
- [ ] 1.3 Add `INTERN_AGENT_API_URL` and `INTERN_AGENT_API_KEY` to `.env.example`
- [ ] 1.4 Create Pydantic schemas: `TaskConfig`, `TaskStatusResponse`, `TaskFeedbackRequest`

## 2. InternAgent Service Client
- [ ] 2.1 Create `backend/services/intern_agent_client.py` extending `AIServiceClient`
- [ ] 2.2 Implement `submit_task(task_config)` → returns `task_id`
- [ ] 2.3 Implement `get_task_status(task_id)` → returns status and progress
- [ ] 2.4 Implement `submit_feedback(task_id, feedback)` → resumes task processing
- [ ] 2.5 Add dependency injection function `get_intern_agent_client()` in `dependencies.py`

## 3. Update IdeaService
- [ ] 3.1 Refactor `IdeaService.generate_research_ideas()` to call InternAgent API via client
- [ ] 3.2 Map paper data to InternAgent task config format (domain, background, constraints)
- [ ] 3.3 Create and persist `IdeaGenerationTask` record when submitting to InternAgent
- [ ] 3.4 Parse and format InternAgent idea results into existing response format

## 4. API Endpoints
- [ ] 4.1 Modify `POST /ideas/generate` to create task and return `task_id` and `status_url`
- [ ] 4.2 Create `GET /ideas/tasks/{task_id}` endpoint for status polling
- [ ] 4.3 Create `POST /ideas/tasks/{task_id}/feedback` endpoint for user feedback
- [ ] 4.4 Add authentication checks (require current user for all endpoints)
- [ ] 4.5 Add error handling for InternAgent API failures (timeout, rate limit, service errors)

## 5. Frontend Integration
- [ ] 5.1 Add task polling logic to `IdeaCreation.tsx` with exponential backoff
- [ ] 5.2 Create UI components for displaying task status (pending, running, awaiting_feedback, completed)
- [ ] 5.3 Add feedback form dialog for `awaiting_feedback` state
- [ ] 5.4 Implement auto-polling with pause/resume controls
- [ ] 5.5 Add error handling and user-friendly error messages
- [ ] 5.6 Update API client methods in `src/lib/api.ts` for task endpoints

## 6. Testing & Validation
- [ ] 6.1 Test InternAgent API integration with real API credentials
- [ ] 6.2 Test task lifecycle: submit → poll → receive feedback → poll → complete
- [ ] 6.3 Test error scenarios: timeout, rate limit, invalid task_id, API failures
- [ ] 6.4 Verify existing IdeaCard CRUD operations remain functional
- [ ] 6.5 Test frontend polling behavior and feedback submission UI

## 7. Documentation
- [ ] 7.1 Update `backend/.env.example` with InternAgent configuration comments
- [ ] 7.2 Document task lifecycle and status transitions
- [ ] 7.3 Add API endpoint documentation to CLAUDE.md
