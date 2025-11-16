# Change: Integrate InternAgent External Idea Generation Service

## Why

The current idea generation system (`/ideas/generate`) returns hardcoded mock data instead of real AI-generated research ideas. The InternAgent API provides a production-ready, asynchronous idea generation service that can analyze research papers and generate novel research ideas based on domain knowledge, background context, and user constraints. Integrating this service will replace mock responses with real, contextually relevant research ideas.

## What Changes

- **Add InternAgent API client** - Create service client extending `AIServiceClient` base class with support for task submission, status polling, and feedback
- **Add task state management** - Create database model and endpoints to track async task lifecycle (pending, running, awaiting_feedback, completed, failed)
- **Update idea generation endpoint** - Modify `/ideas/generate` to submit tasks to InternAgent API instead of returning mock data
- **Add task status polling endpoint** - Create `/ideas/tasks/{task_id}` GET endpoint for clients to poll task status
- **Add feedback submission endpoint** - Create `/ideas/tasks/{task_id}/feedback` POST endpoint for user feedback during idea refinement
- **Add frontend integration** - Update IdeaCreation page to handle async task flow with status polling and feedback submission

## Impact

- **Affected specs**:
  - New capability: `idea-agent-integration`
- **Affected code**:
  - `backend/services/idea_service.py` - Replace mock implementation with InternAgent API calls
  - `backend/models.py` - Add `IdeaGenerationTask` model
  - `backend/routers/idea_router.py` - Add task endpoints, modify `/generate` endpoint
  - `backend/dependencies.py` - Add InternAgent client dependency injection
  - `backend/.env.example` - Add InternAgent API configuration
  - `src/pages/IdeaCreation.tsx` - Add async task handling UI
  - `src/lib/api.ts` - Add task polling and feedback API methods
- **Breaking changes**: None - endpoint paths remain the same, response format enhanced with task tracking
- **Migration needed**: Existing IdeaCard data unaffected, no schema migration required
