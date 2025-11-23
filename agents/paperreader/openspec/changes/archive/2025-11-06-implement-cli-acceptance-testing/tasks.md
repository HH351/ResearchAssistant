# Implementation Tasks: implement-cli-acceptance-testing

## Task Order

Tasks are ordered by dependencies and logical implementation sequence.

---

## Phase 1: Foundation (Tasks 1-4)

### Task 1: Enhance CLI Argument Parser
**Priority**: High
**Dependencies**: None
**Spec**: cli-interface (Requirements: PDF Input Argument, Output Directory Configuration, LLM Configuration Overrides, Dry-Run Mode, Logging Configuration)

**Deliverables**:
- Update `demo.py` with new argparse arguments:
  - `--pdf <path_or_url>` (required)
  - `--output-dir <dir>` (optional, default: `artifacts/<timestamp>`)
  - `--llm-base-url <url>` (optional)
  - `--llm-api-key <key>` (optional)
  - `--model <name>` (optional)
  - `--dry-run` (flag)
  - `--verbose` (flag)
  - `--quiet` (flag)
- Add `--help` and `--version` enhancements
- Implement argument validation logic

**Acceptance Criteria**:
- All argument combinations parse correctly
- Invalid combinations display clear error messages
- Help text includes usage examples
- Version command displays "PaperReader {version}"

---

### Task 2: Configuration Override System
**Priority**: High
**Dependencies**: Task 1
**Spec**: cli-interface (Requirement: LLM Configuration Overrides)

**Deliverables**:
- Implement configuration merge logic (CLI args > .env > defaults)
- Create temporary Settings object for overrides
- Add configuration validation and masking for sensitive values
- Update logging to show configuration source (CLI/env/default)

**Acceptance Criteria**:
- CLI arguments override .env values
- API keys masked in logs (last 4 chars only)
- Configuration validation catches invalid URLs/missing values
- Test priority order: CLI > .env > defaults

---

### Task 3: Dry-Run Validation Mode
**Priority**: Medium
**Dependencies**: Task 1, Task 2
**Spec**: cli-interface (Requirement: Dry-Run Mode)

**Deliverables**:
- Implement local validation checks:
  - File existence and readability (local files)
  - File size <200MB (local files)
  - Page count estimation <600 pages (local files)
  - URL format validation (http/https only)
  - Configuration completeness (tokens set)
  - Output directory writability
- Create validation report formatter
- Exit with code 0 (success) or 2 (validation error)

**Acceptance Criteria**:
- All validation checks execute without API calls
- Clear error messages for each failure type
- Successful dry-run completes in <5 seconds
- Test with both URL and local file inputs

---

### Task 4: Output Directory Management
**Priority**: High
**Dependencies**: Task 1
**Spec**: artifact-generation (Requirement: Output Directory Management)

**Deliverables**:
- Implement timestamp-based directory naming (`YYYY-MM-DD_HH-MM-SS`)
- Create directory with parents=True and permissions 0755
- Validate directory writability before execution
- Handle directory collision (overwrite warning or numeric suffix)

**Acceptance Criteria**:
- Default directory format matches `artifacts/2025-11-06_10-30-45`
- Custom `--output-dir` respects user path
- Permission errors display friendly messages
- Existing files logged with overwrite warning

---

## Phase 2: Error Handling (Tasks 5-7)

### Task 5: Error Message Formatting System
**Priority**: High
**Dependencies**: None
**Spec**: error-messages (Requirements: Error Message Structure, Error Code Mapping, Diagnostic Information Inclusion)

**Deliverables**:
- Create `utils/error_formatting.py` module
- Implement error message templates for all categories:
  - MinerU errors (auth, quota, service, limits)
  - LLM errors (auth, token limit, rate limit, timeout, malformed)
  - Network errors (timeout, connection refused, DNS, SSL)
  - File errors (not found, permissions, invalid PDF, disk space)
  - Validation errors (Mermaid syntax, SourceID mismatch, empty mindmap)
- Add HTTP status code mapping (400, 401, 403, 404, 429, 500, 503)
- Add MinerU error code mapping (A0202, -60005, -60010, -60011)
- Implement diagnostic information masking (API keys, tokens)

**Acceptance Criteria**:
- All error messages follow template: error type + explanation + fix suggestions + diagnostic info
- Tone is helpful and professional (no blame language)
- Messages are concise (<200 words)
- Sensitive information masked (last 4 chars only)
- Unit tests for all error types

---

### Task 6: Contextual Help Links
**Priority**: Low
**Dependencies**: Task 5
**Spec**: error-messages (Requirement: Contextual Help Links)

**Deliverables**:
- Add documentation link mapping for common errors
- Implement clickable URL formatting for modern terminals
- Add links to error message templates:
  - Auth errors → Token setup documentation
  - Quota errors → Pricing/limits page
  - Configuration errors → Configuration guide
  - API errors → API status page

**Acceptance Criteria**:
- Links are specific to error type (not generic homepage)
- URLs are stable and unlikely to change
- Links render correctly in common terminals

---

### Task 7: Pipeline Exception Handling
**Priority**: High
**Dependencies**: Task 5
**Spec**: cli-interface (Requirement: Pipeline Invocation)

**Deliverables**:
- Wrap `run_pipeline()` call with exception handlers
- Map exceptions to friendly error messages
- Handle KeyboardInterrupt (Ctrl+C) gracefully
- Log full traceback at DEBUG level
- Exit with appropriate codes (0=success, 1=error, 2=user input, 130=interrupt)

**Acceptance Criteria**:
- All exceptions caught and formatted
- User sees friendly message, not stack trace
- Logs contain full technical details
- Cleanup triggered on interrupt (delete partial files)
- Test all exception types

---

## Phase 3: Output Generation (Tasks 8-12)

### Task 8: Mermaid File Writer
**Priority**: High
**Dependencies**: Task 4
**Spec**: artifact-generation (Requirements: Mermaid File Generation, Output File Encoding, Atomic File Writes)

**Deliverables**:
- Create `utils/output_writers.py` module
- Implement Mermaid file writer:
  - Write `state.mindmap_mermaid_valid` to `mindmap.mmd`
  - Use UTF-8 encoding with Unix newlines
  - Atomic write pattern (temp file → rename)
  - Skip if `mindmap_mermaid_valid` is None/empty
- Add error handling for write failures

**Acceptance Criteria**:
- Output file is valid Mermaid syntax
- File includes SourceID markers in format `[Px.By]`
- Uses 2-space indentation
- File is directly viewable in Mermaid editor
- Test atomic write (no corruption on failure)

---

### Task 9: JSON Mindmap Writer
**Priority**: High
**Dependencies**: Task 4
**Spec**: artifact-generation (Requirements: JSON Mindmap Generation, Output File Encoding, Atomic File Writes)

**Deliverables**:
- Implement JSON mindmap writer:
  - Write `state.mindmap_json` to `mindmap.json`
  - Use 2-space indentation, UTF-8 encoding
  - Validate structure: label, sourceId, sourceText, page, children
  - Atomic write pattern
- Add JSON validation checks

**Acceptance Criteria**:
- Output is valid JSON (parseable by json.load)
- All SourceIDs are non-empty strings
- All labels are non-empty strings
- Children arrays contain no null values
- Nested structure matches Mermaid hierarchy

---

### Task 10: Source Map Writer
**Priority**: Medium
**Dependencies**: Task 4
**Spec**: artifact-generation (Requirements: Source Map Generation, Output File Encoding)

**Deliverables**:
- Implement source map writer:
  - Write `state.source_map` to `source_map.json`
  - Flat structure: SourceID → {text, page, bbox, type}
  - Use 2-space indentation, UTF-8 encoding
  - Optional: gzip compression if >1MB

**Acceptance Criteria**:
- All SourceIDs use format `P{page}.B{block}`
- Each entry includes text, page, type fields
- bbox included if available
- File size optimization considered

---

### Task 11: Metadata File Writer
**Priority**: High
**Dependencies**: Task 4
**Spec**: artifact-generation (Requirements: Metadata File Generation, Output File Encoding)

**Deliverables**:
- Implement metadata writer:
  - Always write `metadata.json` (success or failure)
  - Include: pdf_source, timestamp, timestamp_completed, duration_seconds, model, llm_base_url, task_id, batch_id, node_count, success, error_summary
  - ISO 8601 timestamps (UTC)
  - Mask sensitive info in llm_base_url

**Acceptance Criteria**:
- Metadata includes all reproducibility information
- Timestamps are ISO 8601 format
- Duration calculated accurately
- Error summary present if workflow failed
- Test with both success and error scenarios

---

### Task 12: Validation Report Writer
**Priority**: Medium
**Dependencies**: Task 4, Task 5
**Spec**: artifact-generation (Requirements: Validation Report Generation, Output File Encoding)

**Deliverables**:
- Implement validation report writer:
  - Write `state.validation_report` to `validation_report.json`
  - Only create file if validation_report is not None
  - Include: error_type, message, timestamp, task_id, batch_id, retry_count, step_failed
  - ISO 8601 timestamps

**Acceptance Criteria**:
- File only created on error (absence = success)
- Report includes diagnostic information
- Timestamps in ISO 8601 format
- Clear indication of which step failed

---

## Phase 4: Console Output (Tasks 13-14)

### Task 13: Title Extraction Utility
**Priority**: Medium
**Dependencies**: None
**Spec**: cli-interface (Requirement: Console Output Display)

**Deliverables**:
- Create `utils/title_extraction.py`
- Implement title extraction logic:
  - Read first text block from page 0 (`state.root.pdf_info[0]`)
  - Extract first line text, limit to 100 characters
  - Fallback to filename if no text found
  - Handle None/empty root gracefully

**Acceptance Criteria**:
- Returns non-empty title string
- Truncates long titles to 100 chars
- Filename fallback works correctly
- Test with various PDF structures

---

### Task 14: Console Output Formatter
**Priority**: High
**Dependencies**: Task 13, Task 8-12
**Spec**: cli-interface (Requirement: Console Output Display)

**Deliverables**:
- Implement success output formatter:
  - Display: ✅ emoji, paper title, node count, output directory path, file list
  - Follow template from design.md
- Implement error output formatter:
  - Display: ❌ emoji, friendly error message, diagnostic info, troubleshooting steps, validation_report.json path
- Add file existence indicators (📄, 📊, 📋, ℹ️)

**Acceptance Criteria**:
- Success output matches template exactly
- Error output includes actionable guidance
- File list shows only generated files
- Output is readable and well-formatted
- Test with both success and error scenarios

---

## Phase 5: Integration & Testing (Tasks 15-18)

### Task 15: Main CLI Integration
**Priority**: High
**Dependencies**: All previous tasks
**Spec**: cli-interface (Requirements: Pipeline Invocation, Command-Line Argument Parsing)

**Deliverables**:
- Update `demo.py` main() function:
  - Parse arguments
  - Apply configuration overrides
  - Initialize logging
  - Handle dry-run mode
  - Call `run_pipeline(pdf_source)`
  - Check `state.validation_report`
  - Generate output files
  - Display console output
  - Exit with appropriate code
- Add comprehensive error handling

**Acceptance Criteria**:
- CLI runs end-to-end for both URL and local file
- All argument combinations work correctly
- Error handling catches all exception types
- Exit codes are appropriate (0/1/2/130)
- Logging configuration respects --verbose/--quiet

---

### Task 16: Unit Tests
**Priority**: High
**Dependencies**: Task 15
**Spec**: All specs

**Deliverables**:
- Write unit tests:
  - `tests/test_cli_argument_parsing.py`: Argument parser validation
  - `tests/test_output_writers.py`: File generation with mocked state
  - `tests/test_error_formatting.py`: Error message templates
  - `tests/test_title_extraction.py`: Title extraction logic
  - `tests/test_config_overrides.py`: Configuration merge logic
- Mock external dependencies (pipeline, file system)

**Acceptance Criteria**:
- All unit tests pass
- Code coverage >80% for new code
- Tests run in <10 seconds
- No external API calls in tests

---

### Task 17: Integration Tests
**Priority**: High
**Dependencies**: Task 15
**Spec**: All specs

**Deliverables**:
- Write integration tests:
  - `tests/test_cli_integration.py`: End-to-end CLI flow with mocked pipeline
  - Test success path (URL input, local file input)
  - Test error paths (invalid token, missing file, quota exceeded)
  - Test dry-run mode
  - Test configuration overrides
  - Verify output file generation

**Acceptance Criteria**:
- All integration tests pass
- Tests verify file structure and content
- Both success and error scenarios covered
- Test output directory cleanup

---

### Task 18: Manual Acceptance Testing
**Priority**: High
**Dependencies**: Task 15
**Spec**: All specs, phase5_cli_acceptance.md checklist

**Deliverables**:
- Execute manual validation workflow from phase5_cli_acceptance.md:
  1. Test with PDF URL: `python demo.py --pdf https://example.com/paper.pdf`
  2. Test with local file: `python demo.py --pdf /path/to/paper.pdf`
  3. Verify Mermaid syntax: `mmdc --check artifacts/<timestamp>/mindmap.mmd`
  4. Validate traceability: Compare mindmap.json nodes with source_map.json
  5. Test error scenarios: invalid token, missing PDF, network failure
  6. Test LLM overrides: `--llm-base-url`, `--llm-api-key` parameters
  7. Test dry-run mode: `--dry-run` flag
  8. Verify both URL and local file workflows
  9. Confirm CLI argument priority: CLI > .env
  10. Check README examples work as documented

**Acceptance Criteria**:
- All checklist items pass ✓
- Mermaid syntax validation succeeds
- SourceID traceability verified manually
- Error messages are friendly and actionable
- Documentation examples work correctly
- No empty nodes or invalid SourceIDs in output

---

## Phase 6: Documentation (Task 19)

### Task 19: README Updates
**Priority**: Medium
**Dependencies**: Task 15
**Spec**: (Implied from proposal, not explicit spec created)

**Deliverables**:
- Update README.md with:
  - **Usage Examples**: Commands for processing PDFs (URL and local file)
  - **Output Structure**: Explanation of each output file format
  - **Error Troubleshooting**: Common errors and solutions
  - **Manual Validation**: How to verify mindmap quality and traceability
  - **Example Output**: Sample mindmap.json snippet showing traceability
- Add examples for configuration overrides
- Document dry-run mode usage

**Acceptance Criteria**:
- README includes working examples for all CLI arguments
- Output file formats clearly documented
- Troubleshooting section covers common scenarios
- Examples match actual CLI behavior
- Documentation is clear and beginner-friendly

---

## Task Summary

**Total Tasks**: 19
**High Priority**: 11 tasks
**Medium Priority**: 6 tasks
**Low Priority**: 2 tasks

**Estimated Timeline**: 8 hours (per proposal)
- Phase 1 (Foundation): 2 hours
- Phase 2 (Error Handling): 1 hour
- Phase 3 (Output Generation): 2 hours
- Phase 4 (Console Output): 0.5 hours
- Phase 5 (Integration & Testing): 2 hours
- Phase 6 (Documentation): 0.5 hours

**Critical Path**: Tasks 1 → 2 → 4 → 8-12 → 13-14 → 15 → 16-18 → 19
