# Technical Design

## Architecture Overview

The summary API integration follows a streaming architecture pattern using Server-Sent Events (SSE) for real-time content delivery:

```
User Click → Frontend → Backend SSE → LLM API → Stream Response → Chat UI
```

## Component Design

### Frontend Architecture

#### SummaryButtons Component
```typescript
interface SummaryButtonsProps {
  onSummarize: (style: 'blog' | 'beginner' | 'professional') => void;
  disabled: boolean;
  loading: boolean;
}
```

- Positioned above chat input using absolute positioning
- Three buttons with distinct visual styles and icons
- Disabled state during active generation
- Loading indicator overlay

#### SSE Client Service
```typescript
class SummaryStreamClient {
  private eventSource: EventSource | null;

  startStream(params: SummaryRequest): Observable<SummaryEvent> {
    // Create EventSource connection
    // Parse SSE events
    // Handle reconnection
    // Buffer for uniform speed
  }
}
```

#### Stream Speed Control
- Buffer incoming chunks in a queue
- Release chunks at 50ms intervals for uniform speed
- Adjust interval based on total content length
- Smooth transition between chunks

### Backend Architecture

#### Summary Router Structure
```python
@router.post("/api/v1/summary")
async def generate_summary(
    request: SummaryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Extract content based on scope
    # Detect language
    # Generate with LLM
    # Stream via SSE
```

#### Content Extraction Logic
```python
def extract_content(paper_id: str, node_id: Optional[str], db: Session) -> str:
    if node_id:
        # Get node and all children recursively
        # Concatenate content fields
    else:
        # Get all nodes for paper
        # Order by hierarchy
        # Concatenate all content
    return aggregated_content
```

#### SSE Event Format
```python
def format_sse_event(event_type: str, data: dict) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
```

## Data Flow

### Summary Generation Flow
1. User clicks style button
2. Frontend determines scope (selected node or full paper)
3. POST request to `/api/v1/summary` with:
   - `text`: Extracted content
   - `style`: Selected style
   - `language`: Optional override
4. Backend processes:
   - Validates input (10-5000 chars)
   - Detects language if not specified
   - Builds style-specific prompt
   - Calls LLM API with streaming
5. Streams response:
   - `status` events for progress
   - `chunk` events for text
   - `complete` event with full summary
   - `error` event if failed
6. Frontend receives and displays:
   - Appends chunks to chat message
   - Shows typing indicator
   - Handles completion/error

### Mindmap Selection Integration
```typescript
// In PaperReadingPage component
const getContentForSummary = () => {
  if (selectedNode) {
    // Recursively collect node and children content
    return collectNodeContent(selectedNode, mindmapNodes);
  } else {
    // Collect all nodes content
    return collectAllNodesContent(mindmapNodes);
  }
};
```

## State Management

### Frontend State
```typescript
interface SummaryState {
  isGenerating: boolean;
  currentStyle: 'blog' | 'beginner' | 'professional' | null;
  streamBuffer: string[];
  error: Error | null;
}
```

### Chat Message Integration
- Summary messages added as assistant role
- Streaming text appended to last message
- Metadata stored for complete summaries
- Session preserved for history

## Error Handling

### Connection Errors
- Automatic retry with exponential backoff
- Maximum 3 retry attempts
- Fallback to non-streaming if SSE fails
- User notification on persistent failure

### Content Errors
- Validation before sending (length checks)
- Chunking for oversized content
- Graceful degradation for missing nodes
- Clear error messages in chat

### LLM API Errors
- Rate limit handling with queuing
- Timeout detection (30s max)
- Error event streaming to client
- Retry logic for transient failures

## Performance Considerations

### Streaming Optimization
- Chunk size: 20-50 characters per event
- Buffer size: 10 chunks maximum
- Release interval: 50ms default
- Dynamic adjustment based on length

### Resource Management
- Single EventSource per session
- Proper cleanup on unmount
- Connection pooling for multiple users
- Memory-efficient buffering

### Scalability
- Stateless SSE connections
- Horizontal scaling capability
- Redis for session state (future)
- CDN for static assets

## Security Considerations

- Input sanitization for XSS prevention
- Content length validation
- Rate limiting per user
- API key protection
- CORS configuration for SSE

## Testing Strategy

### Unit Tests
- Content extraction logic
- Language detection algorithm
- Prompt template generation
- SSE event formatting

### Integration Tests
- End-to-end streaming flow
- Error scenario handling
- Multi-language support
- Style variation output

### Performance Tests
- Concurrent user streaming
- Large content handling
- Network interruption recovery
- Memory usage monitoring