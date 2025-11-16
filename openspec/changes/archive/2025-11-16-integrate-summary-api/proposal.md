# Integrate Summary API

## Why
Researchers need efficient ways to understand complex academic papers. Current reading requires processing entire documents or sections manually, which is time-consuming. By integrating an AI-powered summary API with multiple style options (blog, beginner, professional), users can quickly grasp key concepts in their preferred format. Real-time streaming provides immediate feedback, while context-aware scope selection (full paper vs. specific nodes) enables targeted comprehension. This significantly improves research efficiency and learning outcomes.

## Overview
Integrate an AI-powered text summarization API into the research assistant platform's paper reading interface. This feature will enable users to generate stylized summaries of academic papers or specific mindmap nodes with real-time streaming output in the QA chat interface.

## Summary
Add three style-specific summary buttons above the QA chat input that trigger AI-powered summarization with Server-Sent Events (SSE) streaming. The summary scope adapts based on mindmap selection: full paper when no nodes are selected, or specific node and its children when a node is selected. The summary streams directly into the QA chat interface with smooth, uniform speed.

## Business Value
- **Enhanced Research Efficiency**: Researchers can quickly understand papers or specific sections in their preferred style (blog/beginner/professional)
- **Improved Comprehension**: Multiple summary styles cater to different understanding levels and contexts
- **Better User Experience**: Real-time streaming provides immediate feedback and engaging interaction
- **Contextual Intelligence**: Smart scope detection based on mindmap selection provides targeted summaries

## User Stories
1. As a researcher, I want to generate a blog-style summary of an entire paper so I can quickly understand its key concepts in accessible language
2. As a student, I want to generate beginner-friendly summaries of complex sections so I can learn without technical jargon
3. As an academic, I want professional summaries of specific mindmap nodes so I can extract precise technical information
4. As a user, I want to see summaries stream in real-time so I get immediate feedback and can start reading while generation continues

## Success Criteria
- [ ] Three summary style buttons appear above the QA chat input
- [ ] Clicking a button triggers summary generation for the correct scope
- [ ] Summaries stream smoothly at uniform speed in the chat interface
- [ ] Full paper is summarized when no nodes are selected
- [ ] Selected node and children are summarized when a node is active
- [ ] Streaming provides real-time status updates and error handling
- [ ] Summary appears as assistant messages in the chat history

## Technical Scope
### Frontend Changes
- Add summary button component with three style options
- Implement SSE client for streaming API consumption
- Integrate streaming into existing chat message system
- Add uniform speed text streaming display logic

### Backend Changes
- Create summary router with SSE endpoint
- Implement content extraction from mindmap nodes
- Add streaming response handler with rate control
- Integrate with LLM API for summary generation

### API Design
- POST `/api/v1/summary` - SSE endpoint
- Event types: status, chunk, complete, error
- Automatic language detection and style application
- Token-based streaming with buffering for uniform speed

## Risks & Mitigations
| Risk | Impact | Mitigation |
|------|---------|------------|
| LLM API rate limits | High | Implement retry logic and queuing |
| Large content exceeding limits | Medium | Chunk content and summarize incrementally |
| Streaming connection drops | Medium | Add reconnection logic and resume capability |
| Inconsistent streaming speed | Low | Buffer chunks and release at uniform rate |

## Dependencies
- Existing LLM API configuration (already in place)
- Mindmap node content extraction capability
- QA chat interface for message display
- Paper content access from database

## Out of Scope
- Summary persistence/caching
- Custom prompt configuration
- Summary export functionality
- Multi-language UI (backend supports auto-detection)
- Summary comparison between styles