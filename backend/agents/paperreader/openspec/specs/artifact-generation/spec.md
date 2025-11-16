# artifact-generation Specification

## Purpose
TBD - created by archiving change implement-cli-acceptance-testing. Update Purpose after archive.
## Requirements
### Requirement: Mermaid File Generation

The system SHALL write Mermaid mindmap syntax to output file.

#### Scenario: Write Mermaid file

GIVEN successful pipeline execution with mindmap_mermaid_valid
WHEN generating output files
THEN system SHALL write state.mindmap_mermaid_valid to `mindmap.mmd`
AND file SHALL contain plain text Mermaid syntax
AND file SHALL use UTF-8 encoding
AND file SHALL include SourceID markers in node labels

#### Scenario: Mermaid file format

GIVEN valid Mermaid content
WHEN writing mindmap.mmd
THEN file SHALL start with `mindmap` keyword
AND file SHALL use 2-space indentation
AND each node SHALL include SourceID list in format `[Px.By]`
AND file SHALL be directly viewable in Mermaid editor

#### Scenario: Empty or invalid Mermaid

GIVEN state.mindmap_mermaid_valid is None or empty
WHEN generating Mermaid file
THEN system SHALL NOT create mindmap.mmd
AND system SHALL log warning about missing Mermaid
AND system SHALL still create other output files

---

### Requirement: JSON Mindmap Generation

The system SHALL write nested JSON mindmap structure with traceability.

#### Scenario: Write JSON file

GIVEN successful pipeline execution with mindmap_json
WHEN generating output files
THEN system SHALL write state.mindmap_json to `mindmap.json`
AND file SHALL use JSON format with 2-space indentation
AND file SHALL include full nested structure
AND each node SHALL include sourceId, sourceText, page fields

#### Scenario: JSON node structure

GIVEN mindmap node in JSON output
WHEN formatting node
THEN node SHALL include field `label: str`
AND node SHALL include field `sourceId: List[str]`
AND node SHALL include field `sourceText: Optional[str]`
AND node SHALL include field `page: Optional[int]`
AND node SHALL include field `children: List[Node]`

#### Scenario: JSON validation

GIVEN generated mindmap.json
WHEN validating JSON
THEN file SHALL be valid JSON (parseable by json.load)
AND all SourceIDs SHALL be non-empty strings
AND all labels SHALL be non-empty strings
AND children arrays SHALL not contain null values

---

### Requirement: Source Map Generation

The system SHALL optionally write source mapping dictionary for debugging.

#### Scenario: Write source map file

GIVEN successful pipeline execution with source_map
WHEN generating output files
THEN system SHALL write state.source_map to `source_map.json`
AND file SHALL use JSON format with 2-space indentation
AND file SHALL contain flat SourceID-to-text mapping

#### Scenario: Source map structure

GIVEN source map entry
WHEN formatting entry
THEN key SHALL be SourceID format `P{page}.B{block}`
AND value SHALL be object with fields:
  - text: str (original content)
  - page: int (1-indexed)
  - bbox: List[float] (if available)
  - type: str (block type: text, image, table)

#### Scenario: Source map size optimization

GIVEN source_map file may be large (>100KB)
WHEN deciding whether to write
THEN system SHALL always write source_map.json in Phase 5
AND future enhancement MAY add --include-source-map flag
AND file MAY be compressed with gzip if >1MB

---

### Requirement: Validation Report Generation

The system SHALL write validation report when errors occur.

#### Scenario: Write validation report on error

GIVEN pipeline execution failed with validation_report
WHEN generating output files
THEN system SHALL write validation_report.json
AND file SHALL contain error details from state.validation_report

#### Scenario: Validation report structure

GIVEN validation report
WHEN formatting report
THEN report SHALL include fields:
  - error_type: str (e.g., "MinerUAuthError")
  - message: str (error description)
  - timestamp: str (ISO 8601 format)
  - task_id: Optional[str] (MinerU task ID)
  - batch_id: Optional[str] (MinerU batch ID)
  - retry_count: int (number of retries attempted)
  - step_failed: str (which pipeline step failed)

#### Scenario: No validation report on success

GIVEN pipeline execution succeeded without errors
WHEN generating output files
THEN system SHALL NOT create validation_report.json
AND absence of file indicates successful execution

---

### Requirement: Metadata File Generation

The system SHALL write workflow metadata for reproducibility.

#### Scenario: Write metadata file

GIVEN pipeline execution completed (success or failure)
WHEN generating output files
THEN system SHALL write metadata.json
AND file SHALL contain workflow execution details

#### Scenario: Metadata structure

GIVEN metadata content
WHEN formatting metadata
THEN file SHALL include fields:
  - pdf_source: str (input PDF path or URL)
  - timestamp: str (execution start time, ISO 8601)
  - timestamp_completed: str (execution end time)
  - duration_seconds: float (total execution time)
  - model: str (LLM model used)
  - llm_base_url: str (LLM endpoint used)
  - task_id: Optional[str] (MinerU task ID)
  - batch_id: Optional[str] (MinerU batch ID)
  - node_count: int (total mindmap nodes)
  - success: bool (workflow succeeded)
  - error_summary: Optional[str] (brief error if failed)

#### Scenario: Metadata for reproducibility

GIVEN user wants to reproduce workflow run
WHEN reading metadata.json
THEN file SHALL contain all parameters needed to reproduce run
AND file SHALL indicate exact LLM model and endpoint used
AND file SHALL include timestamps for debugging

---

### Requirement: Output Directory Management

The system SHALL manage output directory creation and validation.

#### Scenario: Create output directory

GIVEN output directory does not exist
WHEN initializing output generation
THEN system SHALL create directory with parents=True
AND system SHALL set appropriate permissions (0755)
AND system SHALL log directory creation

#### Scenario: Validate directory writability

GIVEN output directory exists
WHEN validating before output
THEN system SHALL check write permission
AND IF not writable THEN raise PermissionError
AND error message SHALL suggest fix (chmod, different location)

#### Scenario: Handle directory collision

GIVEN output directory already contains files
WHEN generating output
THEN system SHALL overwrite existing files
AND system SHALL log warning about overwrite
AND system SHALL preserve files not generated by current run

---

### Requirement: File Write Error Handling

The system SHALL handle file write errors gracefully.

#### Scenario: Disk space error

GIVEN insufficient disk space
WHEN writing output file
THEN system SHALL catch OSError
AND system SHALL display friendly error "Insufficient disk space"
AND system SHALL suggest cleanup or different output directory
AND system SHALL cleanup partial files

#### Scenario: Permission denied error

GIVEN output directory not writable
WHEN writing output file
THEN system SHALL catch PermissionError
AND system SHALL display friendly error
AND system SHALL suggest running with appropriate permissions
AND system SHALL NOT create partial files

#### Scenario: Partial write recovery

GIVEN file write interrupted (KeyboardInterrupt, crash)
WHEN cleanup triggered
THEN system SHALL delete incomplete files
AND system SHALL preserve metadata.json with error marker
AND next run SHALL not be affected by partial files

---

### Requirement: Output File Encoding

The system SHALL use consistent UTF-8 encoding for all text output.

#### Scenario: UTF-8 encoding for all files

GIVEN generating any output file
WHEN writing file
THEN system SHALL use UTF-8 encoding explicitly
AND system SHALL handle Unicode characters correctly
AND system SHALL not corrupt non-ASCII characters (Chinese, math symbols)

#### Scenario: Newline handling

GIVEN writing text files
WHEN determining line endings
THEN system SHALL use Unix-style newlines (\\n)
AND system SHALL NOT convert to platform-specific (\\r\\n on Windows)
AND files SHALL be consistent across platforms

---

### Requirement: Atomic File Writes

The system SHALL write files atomically to prevent corruption.

#### Scenario: Atomic write pattern

GIVEN writing output file
WHEN performing write operation
THEN system SHALL write to temporary file first
AND system SHALL rename temporary file to final name
AND rename SHALL be atomic on POSIX systems
AND partial writes SHALL not corrupt output directory

#### Scenario: Temporary file cleanup

GIVEN atomic write using temporary file
WHEN write succeeds
THEN system SHALL delete temporary file after rename
AND temporary file SHALL have .tmp suffix

#### Scenario: Write failure cleanup

GIVEN atomic write fails
WHEN exception occurs
THEN system SHALL delete temporary file
AND system SHALL NOT leave .tmp files in output directory
AND system SHALL log cleanup action

