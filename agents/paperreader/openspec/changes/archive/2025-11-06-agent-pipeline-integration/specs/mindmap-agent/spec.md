# mindmap-agent Specification

## Purpose
Delta spec for agent-pipeline-integration change.
Define MindmapAgent orchestrating Phase 1-2 workflows with LangGraph integration.

## ADDED Requirements

### Requirement: Agent Interface

The system SHALL define MindmapAgent with `run(state) -> state` signature.

#### Scenario: Function signature

GIVEN LangGraph requires node functions with state parameter
WHEN defining MindmapAgent.run
THEN it SHALL accept `state: MindmapState` parameter
AND it SHALL return updated `MindmapState` instance
AND it SHALL be compatible with LangGraph node registration

#### Scenario: Dependency injection

GIVEN agent needs external dependencies
WHEN initializing MindmapAgent
THEN it SHALL accept MinerUClient as parameter
AND it SHALL accept Phase 2 functions as parameters
AND dependencies SHALL be stored as instance attributes
AND this SHALL enable testing with mocked dependencies

---

### Requirement: Workflow Orchestration

The system SHALL orchestrate Phase 1-2 steps sequentially.

#### Scenario: Step 1 - PDF submission (URL workflow)

GIVEN state contains `pdf_source` starting with "http"
WHEN executing Step 1
THEN agent SHALL call `mineru_client.submit_pdf_url(pdf_source)`
AND agent SHALL update state with `task_id` from response
AND agent SHALL log submission success
AND agent SHALL proceed to Step 2

#### Scenario: Step 1 - PDF submission (file workflow)

GIVEN state contains `pdf_source` as local file path
WHEN executing Step 1
THEN agent SHALL call `mineru_client.upload_and_submit_pdf(pdf_source)`
AND agent SHALL update state with `batch_id` from response
AND agent SHALL log submission success
AND agent SHALL proceed to Step 2

#### Scenario: Step 2 - MinerU polling

GIVEN state contains `task_id` or `batch_id`
WHEN executing Step 2
THEN agent SHALL poll MinerU for task completion
AND agent SHALL use exponential backoff (5s → 30s max)
AND agent SHALL wait up to 5 minutes total
AND agent SHALL update state with `root_raw` JSON on success
AND agent SHALL raise MinerUServiceError on timeout

#### Scenario: Step 3 - JSON parsing

GIVEN state contains `root_raw` dict
WHEN executing Step 3
THEN agent SHALL call `parse_pdf_to_dataclass(root_raw)`
AND agent SHALL call `fix_block_indexes(root)` on result
AND agent SHALL update state with parsed `root` dataclass
AND agent SHALL raise MinerUParsingError on invalid JSON

#### Scenario: Step 4 - STTF generation

GIVEN state contains `root` dataclass
WHEN executing Step 4
THEN agent SHALL call `build_sttf_full_text(root)`
AND agent SHALL call `build_source_map(root)`
AND agent SHALL update state with `sttf_full_text` string
AND agent SHALL update state with `source_map` dict
AND both operations SHALL complete successfully

#### Scenario: Step 5 - LLM placeholder

GIVEN Phase 3 uses mock LLM
WHEN executing Step 5
THEN agent SHALL set `mindmap_mermaid_raw` to fixed stub
AND stub SHALL contain valid Mermaid syntax
AND stub SHALL contain SourceID markers like `[P1.B1]`
AND this SHALL be replaced with real LLM in Phase 4

---

### Requirement: Error Handling

The system SHALL handle errors gracefully with detailed reporting.

#### Scenario: Retryable error handling

GIVEN MinerUServiceError occurs (network, timeout, 5xx)
WHEN agent catches the exception
THEN it SHALL increment state `retries` counter
AND it SHALL check if `retries < 3`
AND it SHALL retry the operation if under limit
AND it SHALL set `validation_report` if max retries exceeded

#### Scenario: Non-retryable error handling

GIVEN MinerUAuthError or MinerUQuotaError occurs
WHEN agent catches the exception
THEN it SHALL set state `validation_report` with error message
AND it SHALL NOT increment retry counter
AND it SHALL return state immediately
AND it SHALL NOT attempt retry

#### Scenario: Parsing error handling

GIVEN MinerUParsingError occurs during Step 3
WHEN agent catches the exception
THEN it SHALL set state `validation_report` with context
AND it SHALL include error type and field name
AND it SHALL return state without retrying
AND state `root` SHALL remain None

#### Scenario: Error context preservation

GIVEN any error occurs at any step
WHEN setting `validation_report`
THEN error message SHALL include step number
AND error message SHALL include timestamp
AND error message SHALL include original exception message
AND error message SHALL enable debugging

---

### Requirement: State Management

The system SHALL update state progressively through workflow steps.

#### Scenario: State updates are cumulative

GIVEN agent updates state fields incrementally
WHEN moving from step to step
THEN previous fields SHALL remain populated
AND new fields SHALL be added
AND no fields SHALL be overwritten unless intended

#### Scenario: State validation at each step

GIVEN each step has input requirements
WHEN starting a step
THEN agent SHALL validate required fields are present
AND agent SHALL log step start with field summary
AND agent SHALL proceed only if validation passes

#### Scenario: Final state completeness

GIVEN workflow completes successfully
WHEN agent returns final state
THEN state SHALL have all expected fields populated
AND `validation_report` SHALL be None or empty
AND `retries` SHALL be less than max
AND state SHALL be ready for Phase 4

---

### Requirement: Logging and Debugging

The system SHALL provide comprehensive logging for debugging.

#### Scenario: Step-level logging

GIVEN agent executes each workflow step
WHEN starting a step
THEN agent SHALL log "Step N: {description}" at INFO level
AND agent SHALL log input state fields at DEBUG level
AND agent SHALL log step completion at INFO level

#### Scenario: Error logging

GIVEN errors occur during workflow
WHEN catching exceptions
THEN agent SHALL log error at ERROR level
AND log SHALL include exception type and message
AND log SHALL include step context
AND log SHALL include retry attempt number if applicable

#### Scenario: Performance logging

GIVEN workflow steps have duration
WHEN completing a step
THEN agent SHALL log execution time at DEBUG level
AND polling operations SHALL log cumulative wait time
AND final workflow duration SHALL be logged

---

### Requirement: Testability

The system SHALL support comprehensive testing with mocked dependencies.

#### Scenario: Mock MinerU client

GIVEN tests need to mock MinerU API
WHEN constructing MindmapAgent for tests
THEN mock MinerUClient SHALL be injectable
AND mock SHALL have `submit_pdf_url`, `upload_and_submit_pdf` methods
AND mock SHALL return controllable responses
AND mock SHALL enable testing without real API calls

#### Scenario: Mock Phase 2 functions

GIVEN tests need to mock parsing functions
WHEN constructing MindmapAgent for tests
THEN mock `parse_pdf_to_dataclass` SHALL be injectable
AND mock `build_sttf_full_text` SHALL be injectable
AND mock `build_source_map` SHALL be injectable
AND mocks SHALL return fixture data

#### Scenario: Error scenario testing

GIVEN tests need to verify error handling
WHEN mocks raise specific exceptions
THEN agent SHALL handle according to error type
AND retry logic SHALL be testable
AND validation_report population SHALL be verifiable

---

### Requirement: Integration with LangGraph

The system SHALL integrate seamlessly with LangGraph nodes.

#### Scenario: Node registration

GIVEN StateGraph needs to register agent
WHEN calling `workflow.add_node("mindmap", MindmapAgent.run)`
THEN registration SHALL succeed
AND node SHALL be callable by LangGraph
AND state SHALL flow through node correctly

#### Scenario: Entry and exit points

GIVEN workflow has entry and exit points
WHEN setting entry point to "mindmap" node
THEN workflow SHALL start at agent
AND agent SHALL return state for exit point
AND LangGraph SHALL recognize completion

---

### Requirement: Documentation

The system SHALL document agent behavior and usage.

#### Scenario: Module docstring

GIVEN developers need to understand agent purpose
WHEN reading agents/mindmap_agent.py docstring
THEN it SHALL describe workflow orchestration
AND it SHALL list all 5 steps with descriptions
AND it SHALL explain error handling strategy

#### Scenario: Function docstrings

GIVEN agent has complex run() method
WHEN reading run() docstring
THEN it SHALL document parameters and return type
AND it SHALL describe state transformations
AND it SHALL list possible exceptions
AND it SHALL provide usage example

#### Scenario: Usage examples

GIVEN developers need integration examples
WHEN reading module documentation
THEN it SHALL provide construction example
AND it SHALL show LangGraph integration pattern
AND it SHALL demonstrate error handling
