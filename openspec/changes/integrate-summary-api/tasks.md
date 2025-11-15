# Implementation Tasks

## Phase 1: Backend API Setup ✅
- [x] Create `backend/routers/summary_router.py` with SSE endpoint structure
- [x] Implement text extraction from mindmap nodes and children
- [x] Add content aggregation for full paper summarization
- [x] Create prompt templates for three styles (blog, beginner, professional)
- [x] Implement language detection based on CJK character ratio
- [x] Add SSE event streaming with proper formatting
- [x] Integrate with existing LLM service for generation
- [x] Add error handling and validation (10-5000 char limit)
- [ ] Test SSE streaming with curl commands (optional, tested via frontend)

## Phase 2: Frontend UI Components ✅
- [x] Create `SummaryButtons` component with three style options
- [x] Design button UI with icons and hover states
- [x] Add button positioning above chat input field
- [x] Implement button state management (loading, disabled)
- [x] Add visual feedback during summary generation
- [x] Create tooltips explaining each style

## Phase 3: SSE Client Implementation ✅
- [x] Create SSE client in `handleSummarize` function
- [x] Implement fetch-based streaming connection management
- [x] Add event listeners for status, chunk, complete, error
- [x] Create error handling for dropped connections
- [x] Implement stream buffering via SSE backend (50ms intervals)
- [x] Add proper cleanup in try-finally blocks

## Phase 4: Chat Integration ✅
- [x] Connect summary stream to chat message system
- [x] Add summary messages as assistant type
- [x] Implement real-time text appending to messages
- [x] Add status indicators during generation (loading state)
- [x] Handle streaming completion and metadata display
- [x] Ensure chat auto-scrolls during streaming (via existing chatContainerRef)

## Phase 5: Content Scope Detection ✅
- [x] Implement mindmap selection state detection (selectedNodeId)
- [x] Extract content from selected node and children (recursive extractNodeContent)
- [x] Aggregate full paper content when no selection
- [x] Pass correct scope to summary API (node_id, paper_id)
- [x] Add visual indicators showing summary scope (user message)

## Phase 6: Testing & Polish ⏳
- [ ] Test all three summary styles with various content
- [ ] Verify streaming speed uniformity
- [ ] Test error scenarios (API failures, disconnections)
- [ ] Add loading states and error messages (already implemented, needs testing)
- [ ] Test with both Chinese and English content
- [ ] Verify mobile responsive design
- [ ] Performance testing with large papers

## Validation Criteria
- Summary buttons visible and properly styled
- Correct scope detection based on selection
- Smooth streaming at uniform speed
- Proper error handling and user feedback
- All three styles producing appropriate output
- Language auto-detection working correctly