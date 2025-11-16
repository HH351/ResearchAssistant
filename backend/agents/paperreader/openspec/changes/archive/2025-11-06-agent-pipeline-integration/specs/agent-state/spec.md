# agent-state Specification

## Purpose
Delta spec for agent-pipeline-integration change.
Define Pydantic-based state model tracking workflow progress through Phase 1-4.

## ADDED Requirements

### Requirement: State Model Definition

The system SHALL define a Pydantic `BaseModel` tracking all workflow stages.

#### Scenario: Input fields

GIVEN a new workflow invocation
WHEN initializing MindmapState
THEN it SHALL have field `pdf_source: str` for URL or file path
AND it SHALL have field `retries: int` initialized to 0
AND both fields SHALL be required

#### Scenario: Phase 1 tracking fields

GIVEN MinerU API workflow in progress
WHEN updating state after submission
THEN it SHALL have optional field `task_id: Optional[str]` for URL workflow
AND it SHALL have optional field `batch_id: Optional[str]` for file workflow
AND both SHALL default to None
AND both SHALL support string or None values

#### Scenario: Phase 1 result fields

GIVEN MinerU polling completed successfully
WHEN updating state with results
THEN it SHALL have optional field `root_raw: Optional[dict]` for raw JSON
AND it SHALL have optional field `root: Optional[Root]` for parsed dataclass
AND both SHALL default to None
AND `root` SHALL use Phase 2 `Root` dataclass type

#### Scenario: Phase 2 output fields

GIVEN STTF generation completed
WHEN updating state with Phase 2 outputs
THEN it SHALL have optional field `sttf_full_text: Optional[str]`
AND it SHALL have optional field `source_map: Optional[Dict[str, Dict]]`
AND both SHALL default to None
AND `source_map` SHALL use string keys and dict values

#### Scenario: Phase 4 placeholder fields

GIVEN Phase 4 LLM workflow (future)
WHEN defining state schema
THEN it SHALL have optional field `mindmap_mermaid_raw: Optional[str]`
AND it SHALL have optional field `mindmap_mermaid_valid: Optional[str]`
AND it SHALL have optional field `mindmap_json: Optional[dict]`
AND all SHALL default to None
AND all SHALL support Phase 4 integration without state changes

#### Scenario: Error tracking fields

GIVEN errors can occur at any workflow step
WHEN defining error tracking
THEN it SHALL have optional field `validation_report: Optional[str]`
AND it SHALL have field `retries: int` with default value 0
AND `validation_report` SHALL accumulate error messages
AND `retries` SHALL increment on retryable failures

---

### Requirement: Type Safety and Validation

The system SHALL enforce type safety through Pydantic validation.

#### Scenario: Field type validation

GIVEN state fields have type annotations
WHEN assigning values to state fields
THEN Pydantic SHALL validate type compatibility
AND mismatched types SHALL raise ValidationError
AND error messages SHALL identify the invalid field

#### Scenario: Optional field handling

GIVEN optional fields with default None
WHEN accessing unset optional fields
THEN they SHALL return None
AND no KeyError SHALL be raised
AND code SHALL check for None before use

#### Scenario: Nested type validation

GIVEN `root` field references Root dataclass
WHEN assigning parsed dataclass
THEN Pydantic SHALL validate nested structure
AND invalid Root instances SHALL raise ValidationError

---

### Requirement: Serialization Support

The system SHALL support JSON serialization for debugging and logging.

#### Scenario: State to dict conversion

GIVEN a MindmapState instance with populated fields
WHEN calling `.dict()` or `.model_dump()`
THEN it SHALL return a dictionary
AND all fields SHALL be serialized
AND nested dataclasses SHALL be converted to dicts
AND the result SHALL be JSON-serializable

#### Scenario: State from dict construction

GIVEN a dictionary matching state schema
WHEN constructing MindmapState from dict
THEN Pydantic SHALL deserialize all fields
AND optional fields SHALL handle missing keys
AND the result SHALL be a valid state instance

#### Scenario: Logging support

GIVEN state needs to be logged for debugging
WHEN converting state to string or JSON
THEN sensitive data SHALL be excluded (API tokens)
AND large fields SHALL be truncatable (root_raw)
AND the output SHALL be human-readable

---

### Requirement: LangGraph Integration

The system SHALL integrate with LangGraph StateGraph.

#### Scenario: StateGraph compatibility

GIVEN LangGraph requires state type specification
WHEN defining StateGraph with MindmapState
THEN `StateGraph(MindmapState)` SHALL succeed
AND state SHALL be passed to node functions
AND node functions SHALL return updated state

#### Scenario: State immutability pattern

GIVEN agent functions receive state
WHEN updating state fields
THEN updates SHALL create new state or modify in-place
AND LangGraph SHALL track state changes
AND state history SHALL be accessible for debugging

---

### Requirement: Extensibility

The system SHALL support future state fields without breaking changes.

#### Scenario: Adding new fields

GIVEN future phases add new requirements
WHEN adding optional fields to MindmapState
THEN existing workflows SHALL continue to work
AND new fields SHALL have default values
AND old state dicts SHALL deserialize successfully

#### Scenario: Phase 4 integration readiness

GIVEN Phase 4 adds LLM and validation logic
WHEN Phase 4 populates mindmap_mermaid_* fields
THEN no state schema changes SHALL be required
AND Phase 3 tests SHALL pass without modification

---

### Requirement: Documentation

The system SHALL document all state fields with docstrings.

#### Scenario: Field documentation

GIVEN each state field has a purpose
WHEN inspecting MindmapState class
THEN each field SHALL have a docstring
AND docstring SHALL describe field purpose and type
AND docstring SHALL indicate which phase uses it

#### Scenario: State schema overview

GIVEN developers need to understand state structure
WHEN reading agents/state.py module docstring
THEN it SHALL provide workflow overview
AND it SHALL describe state progression
AND it SHALL link to design document
