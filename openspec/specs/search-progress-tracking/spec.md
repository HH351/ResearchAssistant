# search-progress-tracking Specification

## Purpose
TBD - created by archiving change integrate-search-agent. Update Purpose after archive.
## Requirements
### Requirement: Real-time search progress updates
Users MUST see live progress updates during long-running search operations to understand what's happening and how long to wait.

#### Scenario: Display search stage description
**Given** a search task is in "searching" stage
**When** the frontend polls for progress
**Then** stage_description shows "正在搜索 OpenAlex" or similar human-readable text
**And** the UI displays this message to the user
**And** the message updates as the search progresses through stages

#### Scenario: Show overall progress percentage
**Given** a search task is 58% complete
**When** progress is updated in the UI
**Then** a progress bar or percentage indicator shows 58%
**And** the percentage increases monotonically (never goes backward)
**And** reaches 100% when status becomes "completed"

#### Scenario: Display per-source progress details
**Given** search is querying multiple sources
**When** progress information is available
**Then** UI shows status for each source (s2, openalex, arxiv)
**And** displays how many papers fetched per source
**And** shows which sources are pending/in_progress/completed/failed

### Requirement: Adaptive polling strategy
The frontend MUST efficiently poll for task status without overwhelming the server while maintaining responsive updates.

#### Scenario: Initial fast polling
**Given** a search task has just been created
**When** the first status poll occurs
**Then** poll interval is 1 second
**And** subsequent polls continue at 1 second if progress is changing

#### Scenario: Backoff when progress stalls
**Given** progress has not changed for 2 consecutive polls
**When** the next poll is scheduled
**Then** poll interval increases by 20% (e.g., 1s → 1.2s → 1.44s)
**And** interval caps at 3 seconds maximum
**And** resets to 1 second when progress resumes

#### Scenario: Stop polling on completion
**Given** a search task status becomes "completed"
**When** the final results are received
**Then** polling stops immediately
**And** no further status requests are made
**And** results are displayed to the user

### Requirement: Task status endpoint
The backend MUST provide an endpoint to query the status of ongoing search tasks.

#### Scenario: Query task status by ID
**Given** a search task with ID "abc-123" exists
**When** GET /search/tasks/abc-123 is called
**Then** the response includes status, progress, and results (if completed)
**And** returns HTTP 200 with task data
**And** includes all progress fields from the search agent

#### Scenario: Task not found error
**Given** task ID "xyz-999" does not exist
**When** GET /search/tasks/xyz-999 is called
**Then** HTTP 404 is returned
**And** error message indicates task not found or expired
**And** suggests creating a new search

#### Scenario: Task expired after 30 minutes
**Given** a search task completed 31 minutes ago
**When** its status is queried
**Then** HTTP 404 is returned
**And** error indicates task has been cleaned up
**And** results are no longer available

### Requirement: Progress stage transitions
Search progress MUST follow a predictable sequence of stages with clear percentage ranges.

#### Scenario: Standard stage progression
**Given** a search task is created
**When** it progresses through stages
**Then** it follows this sequence: created (0%) → parsing (0-25%) → searching (25-75%) → ranking (75-100%) → completed (100%)
**And** progress never decreases
**And** each stage has a meaningful description

#### Scenario: Search stage with source breakdown
**Given** the task is in "searching" stage at 58%
**When** progress details are examined
**Then** sources show detailed status (pending/in_progress/completed)
**And** stage_description shows currently active source
**And** overall_percent reflects combined progress across all sources

### Requirement: Error state handling
The system MUST gracefully handle and communicate errors during search operations.

#### Scenario: Display search failure reasons
**Given** a search task fails with error "LLM parsing failed: invalid syntax"
**When** the frontend receives the error
**Then** a user-friendly error message is shown
**And** suggests actions like simplifying the query
**And** provides option to retry or modify search

#### Scenario: Network timeout during polling
**Given** the frontend is polling for task status
**When** a network timeout occurs
**Then** the error is logged but polling continues
**And** user sees "Connection issue, retrying..." message
**And** polling resumes after brief delay

#### Scenario: Partial source failures in progress
**Given** one search source fails but others continue
**When** progress is displayed
**Then** failed source shows status="failed" with error message
**And** overall search continues with remaining sources
**And** user is informed which sources succeeded/failed
**And** partial results are still usable

