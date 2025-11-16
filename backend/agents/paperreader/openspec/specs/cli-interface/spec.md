# cli-interface Specification

## Purpose
TBD - created by archiving change implement-cli-acceptance-testing. Update Purpose after archive.
## Requirements
### Requirement: PDF Input Argument

The CLI SHALL accept PDF input from URL or local file path.

#### Scenario: Accept PDF URL

GIVEN user wants to process PDF from URL
WHEN running `demo.py --pdf https://example.com/paper.pdf`
THEN CLI SHALL accept http/https URLs
AND CLI SHALL validate URL scheme before processing
AND CLI SHALL pass URL to `run_pipeline()`

#### Scenario: Accept local file path

GIVEN user wants to process local PDF file
WHEN running `demo.py --pdf /path/to/paper.pdf`
THEN CLI SHALL accept absolute and relative file paths
AND CLI SHALL validate file existence before processing
AND CLI SHALL validate file has .pdf extension
AND CLI SHALL pass file path to `run_pipeline()`

#### Scenario: Missing PDF argument

GIVEN user runs CLI without --pdf argument
WHEN executing demo.py
THEN CLI SHALL display error message "Error: --pdf argument is required"
AND CLI SHALL display usage help
AND CLI SHALL exit with code 2 (user input error)

---

### Requirement: Output Directory Configuration

The CLI SHALL support configurable output directory with timestamp-based default.

#### Scenario: Default output directory

GIVEN user does not specify output directory
WHEN running CLI with --pdf argument
THEN CLI SHALL create directory `artifacts/<timestamp>`
WHERE timestamp format is `YYYY-MM-DD_HH-MM-SS`
AND CLI SHALL create directory if it does not exist
AND CLI SHALL write all output files to this directory

#### Scenario: Custom output directory

GIVEN user specifies --output-dir /custom/path
WHEN running CLI
THEN CLI SHALL use specified directory
AND CLI SHALL create directory if it does not exist
AND CLI SHALL raise error if directory not writable

#### Scenario: Output directory collision

GIVEN output directory already exists with files
WHEN running CLI
THEN CLI SHALL prompt user to confirm overwrite
OR CLI SHALL append numeric suffix to directory name

---

### Requirement: LLM Configuration Overrides

The CLI SHALL allow temporary override of LLM configuration parameters.

#### Scenario: Override LLM base URL

GIVEN user specifies --llm-base-url https://custom-api.com
WHEN initializing pipeline
THEN CLI SHALL use custom base URL instead of .env value
AND CLI SHALL pass override to LLMService initialization
AND CLI SHALL log configuration override

#### Scenario: Override LLM API key

GIVEN user specifies --llm-api-key custom-key-123
WHEN initializing pipeline
THEN CLI SHALL use custom API key instead of .env value
AND CLI SHALL mask key in logs (show only last 4 chars)
AND CLI SHALL pass override to LLMService initialization

#### Scenario: Override LLM model name

GIVEN user specifies --model gpt-4
WHEN initializing pipeline
THEN CLI SHALL use specified model instead of default
AND CLI SHALL pass model name to LLMService

#### Scenario: Priority order for configuration

GIVEN configuration from .env and CLI arguments
WHEN initializing services
THEN CLI arguments SHALL take precedence over .env values
AND .env values SHALL take precedence over defaults
AND precedence order SHALL be: CLI > .env > defaults

---

### Requirement: Dry-Run Mode

The CLI SHALL support dry-run mode for validation without API calls.

#### Scenario: Enable dry-run mode

GIVEN user specifies --dry-run flag
WHEN executing CLI
THEN CLI SHALL validate all inputs locally
AND CLI SHALL NOT make MinerU API calls
AND CLI SHALL NOT make LLM API calls
AND CLI SHALL print validation results
AND CLI SHALL exit with code 0 if validation passes

#### Scenario: Dry-run validation checks

GIVEN dry-run mode enabled
WHEN validating inputs
THEN CLI SHALL check file existence (local files)
AND CLI SHALL check file size <200MB (local files)
AND CLI SHALL estimate page count <600 pages (local files)
AND CLI SHALL validate URL format (URLs)
AND CLI SHALL check MINERU_TOKEN is set
AND CLI SHALL check LLM_API_KEY is set
AND CLI SHALL check output directory is writable

#### Scenario: Dry-run error reporting

GIVEN dry-run mode detects validation error
WHEN validation fails
THEN CLI SHALL report specific failure reason
AND CLI SHALL provide fix suggestion
AND CLI SHALL exit with code 2

---

### Requirement: Pipeline Invocation

The CLI SHALL invoke pipeline and handle results appropriately.

#### Scenario: Successful pipeline execution

GIVEN valid PDF input and configuration
WHEN calling `run_pipeline(pdf_source)`
THEN CLI SHALL capture returned MindmapState
AND CLI SHALL check state.validation_report for errors
AND IF validation_report is None THEN proceed to output generation
AND IF validation_report is set THEN display error and exit

#### Scenario: Pipeline exception handling

GIVEN pipeline raises exception during execution
WHEN exception occurs
THEN CLI SHALL catch exception
AND CLI SHALL display friendly error message
AND CLI SHALL log full traceback at DEBUG level
AND CLI SHALL write validation_report.json with error details
AND CLI SHALL exit with code 1

#### Scenario: Keyboard interrupt handling

GIVEN user presses Ctrl+C during execution
WHEN KeyboardInterrupt raised
THEN CLI SHALL display "Operation cancelled by user"
AND CLI SHALL perform cleanup (delete partial files)
AND CLI SHALL exit with code 130 (standard SIGINT code)

---

### Requirement: Console Output Display

The CLI SHALL display workflow results in human-readable format.

#### Scenario: Success output display

GIVEN pipeline execution succeeded
WHEN displaying results
THEN CLI SHALL print paper title (extracted or filename)
AND CLI SHALL print total mindmap node count
AND CLI SHALL print output directory path
AND CLI SHALL print list of generated files

#### Scenario: Success output format

GIVEN successful execution
WHEN formatting console output
THEN output SHALL follow template:
```
✅ PDF processing complete

Paper: {title}
Nodes: {node_count}

Output files:
  📄 {output_dir}/mindmap.mmd
  📊 {output_dir}/mindmap.json
  📋 {output_dir}/source_map.json
  ℹ️  {output_dir}/metadata.json
```

#### Scenario: Error output display

GIVEN pipeline execution failed
WHEN displaying error
THEN CLI SHALL print friendly error message
AND CLI SHALL include diagnostic information (task_id, trace_id)
AND CLI SHALL suggest troubleshooting steps
AND CLI SHALL print validation_report.json path for details

---

### Requirement: Command-Line Argument Parsing

The CLI SHALL parse and validate command-line arguments with clear help text.

#### Scenario: Display help text

GIVEN user runs `demo.py --help`
WHEN displaying help
THEN CLI SHALL show description of purpose
AND CLI SHALL list all available arguments with descriptions
AND CLI SHALL provide usage examples
AND CLI SHALL include examples for URL and file input

#### Scenario: Display version

GIVEN user runs `demo.py --version`
WHEN displaying version
THEN CLI SHALL print "PaperReader {version}"
AND CLI SHALL exit with code 0

#### Scenario: Invalid argument combination

GIVEN user provides conflicting arguments
WHEN parsing arguments
THEN CLI SHALL detect conflict
AND CLI SHALL display clear error message
AND CLI SHALL exit with code 2

---

### Requirement: Logging Configuration

The CLI SHALL configure logging appropriately for user vs developer needs.

#### Scenario: Default logging level

GIVEN user runs CLI without --verbose flag
WHEN initializing logging
THEN CLI SHALL set level to INFO for console output
AND CLI SHALL log WARNING and ERROR to console
AND CLI SHALL log INFO to file in output directory

#### Scenario: Verbose logging mode

GIVEN user specifies --verbose flag
WHEN initializing logging
THEN CLI SHALL set level to DEBUG
AND CLI SHALL display detailed workflow steps
AND CLI SHALL include HTTP request/response details

#### Scenario: Quiet mode

GIVEN user specifies --quiet flag
WHEN initializing logging
THEN CLI SHALL suppress INFO messages
AND CLI SHALL only display WARNING and ERROR
AND CLI SHALL still write full logs to file

