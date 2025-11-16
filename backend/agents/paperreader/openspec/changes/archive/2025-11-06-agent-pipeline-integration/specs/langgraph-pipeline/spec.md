# langgraph-pipeline Specification

## Purpose
Delta spec for agent-pipeline-integration change.
Define LangGraph StateGraph workflow for PDF to mindmap pipeline.

## ADDED Requirements

### Requirement: StateGraph Definition

The system SHALL define a LangGraph StateGraph with MindmapState type.

#### Scenario: Graph initialization

GIVEN LangGraph framework is available
WHEN initializing workflow graph
THEN it SHALL create `StateGraph(MindmapState)`
AND graph SHALL use MindmapState as type parameter
AND graph SHALL support state tracking and transitions

#### Scenario: Node registration

GIVEN MindmapAgent.run exists
WHEN adding node to workflow
THEN it SHALL call `workflow.add_node("mindmap", MindmapAgent.run)`
AND node name SHALL be "mindmap"
AND node function SHALL be MindmapAgent.run
AND registration SHALL succeed without errors

#### Scenario: Entry point configuration

GIVEN workflow needs starting point
WHEN setting entry point
THEN it SHALL call `workflow.set_entry_point("mindmap")`
AND entry SHALL be "mindmap" node
AND workflow invocation SHALL start at this node

#### Scenario: Finish point configuration

GIVEN workflow needs ending condition
WHEN setting finish point
THEN it SHALL call `workflow.set_finish_point("mindmap")`
AND finish SHALL be "mindmap" node
AND workflow SHALL end after node completes
AND state SHALL be returned to caller

#### Scenario: Graph compilation

GIVEN workflow is fully configured
WHEN compiling the graph
THEN it SHALL call `workflow.compile()`
AND compilation SHALL succeed
AND result SHALL be an executable CompiledGraph
AND graph SHALL be ready for invocation

---

### Requirement: Pipeline Invocation

The system SHALL provide convenient wrapper for pipeline execution.

#### Scenario: run_pipeline function

GIVEN pipeline needs external invocation interface
WHEN defining run_pipeline function
THEN it SHALL accept `pdf_source: str` parameter
AND it SHALL create initial MindmapState with pdf_source
AND it SHALL invoke compiled graph with state
AND it SHALL return final state after workflow completion

#### Scenario: Initial state construction

GIVEN run_pipeline receives pdf_source
WHEN constructing initial state
THEN it SHALL create MindmapState with pdf_source field set
AND retries SHALL be initialized to 0
AND all optional fields SHALL be None
AND state SHALL be valid MindmapState instance

#### Scenario: Graph invocation

GIVEN compiled graph and initial state exist
WHEN invoking graph
THEN it SHALL call `graph.invoke(initial_state)`
AND LangGraph SHALL execute "mindmap" node
AND node SHALL process state through all steps
AND final state SHALL be returned

#### Scenario: Return value

GIVEN workflow completes
WHEN run_pipeline returns
THEN return value SHALL be final MindmapState
AND state SHALL contain all populated fields
AND caller SHALL access mindmap_mermaid_raw (or error report)
AND state SHALL be serializable for logging

---

### Requirement: Error Propagation

The system SHALL propagate errors through LangGraph correctly.

#### Scenario: Agent error handling

GIVEN MindmapAgent.run sets validation_report on error
WHEN agent returns state with error
THEN LangGraph SHALL complete node execution
AND final state SHALL contain validation_report
AND workflow SHALL not crash
AND caller SHALL receive error state

#### Scenario: Exception propagation

GIVEN unhandled exceptions occur in agent
WHEN exception bubbles up
THEN LangGraph SHALL propagate exception to caller
AND stack trace SHALL be preserved
AND workflow SHALL terminate
AND caller SHALL catch exception

---

### Requirement: Integration Testing Support

The system SHALL enable comprehensive integration testing.

#### Scenario: Mock dependency injection

GIVEN tests need to mock MinerU and Phase 2 functions
WHEN constructing MindmapAgent for pipeline
THEN agent constructor SHALL accept mock dependencies
AND pipeline SHALL use mocked agent
AND tests SHALL control all external interactions
AND tests SHALL run without real API calls

#### Scenario: URL workflow testing

GIVEN test provides URL pdf_source
WHEN calling run_pipeline with URL
THEN workflow SHALL execute URL submission path
AND mock MinerU SHALL handle submit_pdf_url
AND state SHALL progress through all steps
AND final state SHALL have expected fields

#### Scenario: File workflow testing

GIVEN test provides file path pdf_source
WHEN calling run_pipeline with file path
THEN workflow SHALL execute file upload path
AND mock MinerU SHALL handle upload_and_submit_pdf
AND state SHALL progress through all steps
AND final state SHALL have expected fields

#### Scenario: Error scenario testing

GIVEN test mocks raise specific exceptions
WHEN running pipeline
THEN agent error handling SHALL be triggered
AND state validation_report SHALL be populated
AND workflow SHALL complete gracefully
AND test SHALL verify error message content

---

### Requirement: State Visualization

The system SHALL support LangGraph state visualization tools.

#### Scenario: Graph structure inspection

GIVEN compiled graph exists
WHEN using LangGraph visualization tools
THEN graph structure SHALL be visible
AND single node "mindmap" SHALL be shown
AND entry and exit points SHALL be marked
AND visualization SHALL aid debugging

#### Scenario: State history tracking

GIVEN workflow executes with state changes
WHEN accessing LangGraph state history
THEN initial state SHALL be recorded
AND intermediate states SHALL be captured (if checkpointing enabled)
AND final state SHALL be accessible
AND history SHALL enable debugging

---

### Requirement: Performance

The system SHALL execute pipeline efficiently.

#### Scenario: Single-node overhead

GIVEN pipeline has only one node
WHEN measuring execution time
THEN LangGraph overhead SHALL be minimal (<100ms)
AND total time SHALL be dominated by MinerU polling
AND memory usage SHALL be proportional to state size

#### Scenario: State serialization efficiency

GIVEN state is passed through LangGraph
WHEN state is serialized/deserialized
THEN Pydantic serialization SHALL be fast
AND nested dataclasses SHALL serialize correctly
AND no data loss SHALL occur

---

### Requirement: Extensibility

The system SHALL support future multi-node workflows.

#### Scenario: Adding Phase 4 nodes

GIVEN Phase 4 adds LLM and validation nodes
WHEN extending workflow graph
THEN additional nodes SHALL be added after "mindmap"
AND conditional edges SHALL route based on state
AND existing "mindmap" node SHALL remain unchanged
AND state schema SHALL not require breaking changes

#### Scenario: Conditional branching support

GIVEN future phases need decision logic
WHEN adding conditional edges
THEN LangGraph SHALL support edge functions
AND edges SHALL inspect state fields
AND workflow SHALL branch based on conditions
AND current single-node design SHALL be compatible

---

### Requirement: Module Organization

The system SHALL organize pipeline code clearly.

#### Scenario: Module structure

GIVEN pipeline code is in pipelines/pdf_to_mindmap.py
WHEN module is imported
THEN it SHALL export `run_pipeline` function
AND it SHALL import MindmapState from agents.state
AND it SHALL import MindmapAgent from agents.mindmap_agent
AND imports SHALL be cleanly organized

#### Scenario: Separation of concerns

GIVEN pipeline handles graph wiring only
WHEN reviewing pipeline code
THEN workflow orchestration SHALL be in MindmapAgent
AND pipeline SHALL only define graph structure
AND pipeline SHALL not contain business logic
AND separation SHALL enable unit testing

---

### Requirement: Documentation

The system SHALL document pipeline usage and structure.

#### Scenario: Module docstring

GIVEN developers need to understand pipeline
WHEN reading pipelines/pdf_to_mindmap.py docstring
THEN it SHALL describe workflow purpose
AND it SHALL explain single-node architecture
AND it SHALL note future extensibility
AND it SHALL provide usage example

#### Scenario: Function docstring

GIVEN run_pipeline is main entry point
WHEN reading run_pipeline docstring
THEN it SHALL document pdf_source parameter
AND it SHALL document return type (MindmapState)
AND it SHALL list possible exceptions
AND it SHALL provide invocation example

#### Scenario: Usage example

GIVEN developers need integration guidance
WHEN reading module documentation
THEN it SHALL show example:
```python
from paperreader.pipelines.pdf_to_mindmap import run_pipeline

state = run_pipeline("https://example.com/paper.pdf")
if state.validation_report:
    print(f"Error: {state.validation_report}")
else:
    print(f"Mindmap: {state.mindmap_mermaid_raw}")
```
