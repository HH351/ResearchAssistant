# summary-api Specification

## Purpose
TBD - created by archiving change integrate-summary-api. Update Purpose after archive.
## Requirements
### Requirement: Summary style buttons
The system SHALL provide three summary style buttons (blog, beginner, professional) positioned above the QA chat input field.

#### Scenario: User selects blog style summary
GIVEN the user is on the paper reading page
WHEN the user clicks the "Blog" summary button
THEN a blog-style summary is generated with conversational tone and vivid examples
AND the summary streams in real-time to the chat interface

#### Scenario: User selects beginner style summary
GIVEN the user is on the paper reading page
WHEN the user clicks the "Beginner" summary button
THEN a beginner-friendly summary is generated avoiding technical jargon
AND the summary uses simple explanations accessible to non-experts

#### Scenario: User selects professional style summary
GIVEN the user is on the paper reading page
WHEN the user clicks the "Professional" summary button
THEN a formal academic summary is generated with precise terminology
AND the summary maintains scholarly tone and technical accuracy

### Requirement: Context-aware summarization scope
The system SHALL automatically determine summarization scope based on mindmap node selection state.

#### Scenario: Summary with no node selected
GIVEN no mindmap node is currently selected
WHEN the user clicks any summary button
THEN the entire paper content is aggregated for summarization
AND the summary covers the full document comprehensively

#### Scenario: Summary with node selected
GIVEN a mindmap node is currently selected
WHEN the user clicks any summary button
THEN content from the selected node and all its children is extracted
AND the summary focuses only on that specific section

### Requirement: Real-time streaming output
The system SHALL stream summary generation output using Server-Sent Events with uniform display speed.

#### Scenario: Streaming text display
GIVEN a summary is being generated
WHEN text chunks are received from the API
THEN chunks are buffered and released at uniform 50ms intervals
AND the text appears smoothly without jarring speed variations

#### Scenario: Streaming status updates
GIVEN a summary generation is in progress
WHEN the backend processes different stages
THEN status events are sent (validating, detecting language, generating)
AND users see real-time progress indicators in the interface

### Requirement: Automatic language detection
The system SHALL automatically detect input language and generate summaries in the same language.

#### Scenario: Chinese content detection
GIVEN the input text contains >30% CJK characters
WHEN a summary is requested
THEN the system detects Chinese language
AND generates the summary in Chinese

#### Scenario: English content detection
GIVEN the input text contains <30% CJK characters
WHEN a summary is requested
THEN the system detects English language
AND generates the summary in English

### Requirement: Error handling and recovery
The system SHALL gracefully handle errors and connection failures during streaming.

#### Scenario: Connection drop recovery
GIVEN a summary is streaming
WHEN the SSE connection drops
THEN the client automatically attempts reconnection (max 3 times)
AND streaming resumes from the last received position

#### Scenario: API error handling
GIVEN a summary request is made
WHEN the LLM API returns an error
THEN an error event is streamed to the client
AND a user-friendly error message appears in the chat

### Requirement: Chat interface integration
The system SHALL integrate summary output seamlessly into the existing QA chat interface.

#### Scenario: Summary as chat message
GIVEN a summary is generated
WHEN streaming completes successfully
THEN the summary appears as an assistant message in chat history
AND the chat automatically scrolls to show the new content

#### Scenario: Concurrent chat operations
GIVEN a summary is being generated
WHEN the user wants to ask a different question
THEN summary generation can be cancelled
AND normal Q&A chat functionality remains available

### Requirement: Chat input area enhancement
The chat input area SHALL accommodate summary buttons without disrupting current functionality.

#### Scenario: Button positioning
GIVEN the QA chat interface is displayed
WHEN the interface renders
THEN summary buttons appear between the chat history and input field
AND existing chat functionality remains unchanged

#### Scenario: Visual hierarchy
GIVEN the summary buttons are displayed
WHEN users view the interface
THEN buttons are visually distinct but not overwhelming
AND the primary focus remains on the chat interaction

