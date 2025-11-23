# Design: implement-cli-acceptance-testing

## Architectural Overview

Phase 5 adds a user-facing CLI layer on top of the existing pipeline infrastructure. This layer handles:
1. Input validation and argument parsing
2. Configuration overrides
3. Pipeline invocation
4. Output artifact generation
5. Error presentation

The design maintains separation of concerns:
- `demo.py`: User interface, argument parsing, output formatting
- `pipelines/pdf_to_mindmap.py`: Workflow orchestration (unchanged)
- `agents/mindmap_agent.py`: Business logic (unchanged)

## Key Design Decisions

### 1. CLI Argument Structure

**Decision**: Use explicit `--pdf` flag for PDF input, not positional argument

**Rationale**:
- Makes intent clear: `--pdf paper.pdf` vs ambiguous `paper.pdf`
- Allows future addition of other positional arguments (e.g., templates)
- Consistent with modern CLI conventions (kubectl, docker, etc.)

**Alternatives Considered**:
- Positional argument: Less explicit, harder to extend
- Subcommands (`demo.py process --pdf`): Overkill for Phase 5 scope

### 2. Output Directory Structure

**Decision**: Default to `artifacts/<timestamp>` with overridable `--output-dir`

**Rationale**:
- Timestamp prevents overwriting previous runs
- `artifacts/` is git-ignored, keeps workspace clean
- Users can specify custom location for automation

**Structure**:
```
artifacts/
└── 2025-11-06_10-30-45/
    ├── mindmap.mmd
    ├── mindmap.json
    ├── source_map.json
    ├── validation_report.json  (if errors occurred)
    └── metadata.json
```

**Alternatives Considered**:
- Single `artifacts/latest/` with overwrite: Loses history, risky
- Flat structure in project root: Clutters workspace
- Hash-based naming: Less human-readable

### 3. Configuration Override Mechanism

**Decision**: CLI arguments > environment variables, create temporary Settings object

**Rationale**:
- Standard precedence: most specific (CLI) wins over general (env)
- Allows testing different LLM providers without changing .env
- Temporary Settings object ensures no side effects

**Implementation**:
```python
# Merge CLI overrides into config
if args.llm_base_url or args.llm_api_key:
    from paperreader.config import Settings
    override_settings = Settings(
        llm_base_url=args.llm_base_url or settings.llm_base_url,
        llm_api_key=args.llm_api_key or settings.llm_api_key,
        llm_model=args.model or settings.llm_model,
    )
    # Pass to pipeline/agent initialization
```

**Alternatives Considered**:
- Modify global settings: Side effects, not thread-safe
- Config file per run: Too heavyweight for temporary overrides
- Environment variable injection: Works but less explicit

### 4. Error Message Design

**Decision**: 3-tier error reporting: friendly message + diagnostic info + full traceback in logs

**User-facing (stdout)**:
```
❌ Error: MinerU authentication failed

Check your MINERU_TOKEN in .env file.
Get a token at: https://mineru.net/settings

Task ID: task_abc123 (for support)
```

**Diagnostic (validation_report.json)**:
```json
{
  "error_type": "MinerUAuthError",
  "message": "Invalid token",
  "task_id": "task_abc123",
  "timestamp": "2025-11-06T10:30:45Z",
  "retry_count": 0
}
```

**Technical (logs)**:
```
ERROR [paperreader.services.mineru] MinerU API request failed
  Status: 401 Unauthorized
  URL: https://www.mineru.net/api/v4/extract/task
  Headers: Authorization=Bearer ***abc123
  Body: {"code": "A0202", "msg": "token error"}
  Traceback: [full stack trace]
```

**Rationale**:
- Users see actionable guidance, not stack traces
- Support teams get diagnostic info from validation_report.json
- Developers get full details in logs
- Separates concerns: UX vs debugging vs troubleshooting

### 5. Dry-Run Mode Implementation

**Decision**: Validate inputs locally without calling external APIs

**Checks performed**:
- File existence and readability (local files)
- File size <200MB and <600 pages (MinerU limits)
- URL format validation (http/https)
- Configuration completeness (tokens set)
- Output directory writable

**Does NOT**:
- Make actual MinerU/LLM API calls
- Validate token authenticity (would require API call)
- Parse PDF content

**Rationale**:
- Fast feedback for common mistakes (missing file, bad URL)
- No API quota consumption
- Useful for CI/CD validation
- Avoids false positives (token validation requires API call)

**Alternatives Considered**:
- Full validation including token test: Slow, consumes quota
- No dry-run mode: Users waste time on preventable errors
- Validate only config: Misses input-specific issues

### 6. Output File Format Decisions

**mindmap.mmd**:
- Plain text Mermaid syntax
- Directly viewable in VSCode Mermaid plugin
- Can be edited and re-validated

**mindmap.json**:
```json
{
  "label": "Introduction",
  "sourceId": ["P1.B1", "P1.B2"],
  "sourceText": "This paper presents...",
  "page": 1,
  "children": [...]
}
```
- Nested structure matches Mermaid hierarchy
- Includes `sourceText` and `page` for traceability
- Can be consumed by visualization tools

**source_map.json** (optional):
```json
{
  "P1.B1": {
    "text": "This paper presents...",
    "page": 1,
    "bbox": [50, 100, 500, 150],
    "type": "text"
  }
}
```
- Flat O(1) lookup for debugging
- Includes bbox for visual alignment
- Large files (can be 100KB+), optional output

**metadata.json**:
```json
{
  "pdf_source": "https://example.com/paper.pdf",
  "timestamp": "2025-11-06T10:30:45Z",
  "model": "gpt-4o-mini",
  "task_id": "task_abc123",
  "node_count": 45,
  "success": true
}
```
- Workflow provenance for reproducibility
- Useful for batch processing analytics
- Small file, always generated

### 7. Title Extraction Strategy

**Decision**: Use first non-empty text block from page 0, fallback to filename

**Rationale**:
- Papers usually have title as first content
- Simple heuristic, works for most cases
- Filename fallback prevents empty titles

**Implementation**:
```python
def extract_title(state: MindmapState) -> str:
    if state.root and state.root.pdf_info:
        first_page = state.root.pdf_info[0]
        for block in first_page.para_blocks:
            if block.type == "text" and block.lines:
                # Take first line's text
                return block.lines[0].get_text()[:100]

    # Fallback to filename
    return Path(state.pdf_source).stem
```

**Alternatives Considered**:
- PDF metadata extraction: Not always present, requires extra library
- Heuristics (largest font, centered text): Complex, error-prone
- LLM extraction: Expensive, slow, unnecessary

## Error Handling Strategy

### Error Categories

1. **User Input Errors** (no retry, exit code 2)
   - Invalid file path
   - Unsupported URL scheme
   - File too large (>200MB)
   - PDF too long (>600 pages)

2. **Configuration Errors** (no retry, exit code 1)
   - Missing API tokens
   - Invalid LLM base URL
   - Output directory not writable

3. **External Service Errors** (conditional retry)
   - MinerU API errors: Retry 3x for 5xx, no retry for 4xx
   - LLM API errors: Retry 3x for 5xx/429, no retry for 401/400
   - Network timeouts: Retry 3x with exponential backoff

4. **Workflow Errors** (no retry, exit code 1)
   - Mermaid validation failure
   - SourceID mismatch
   - Unexpected state

### Error Message Template

```python
def format_error(error_type: str, message: str, **diagnostic_info) -> str:
    templates = {
        "MinerUAuthError": """
❌ Error: MinerU authentication failed

{message}

Fix:
  1. Check your MINERU_TOKEN in .env file
  2. Get a token at: https://mineru.net/settings
  3. Ensure token has not expired

Diagnostic: Task ID = {task_id}
""",
        "LLMAuthError": """
❌ Error: LLM authentication failed

{message}

Fix:
  1. Check your LLM_API_KEY in .env file
  2. Verify API key is valid for {llm_base_url}
  3. Check API key has sufficient credits

Diagnostic: Model = {llm_model}
""",
        # ... more templates
    }

    template = templates.get(error_type, default_template)
    return template.format(message=message, **diagnostic_info)
```

## Testing Strategy

### Unit Tests
- `test_cli_argument_parsing.py`: Validate argparse configuration
- `test_output_generation.py`: Mock state, verify file writes
- `test_error_formatting.py`: Verify friendly error messages

### Integration Tests
- `test_cli_integration.py`: Mock pipeline, test E2E CLI flow
- Test both success and error paths
- Verify output files exist and have correct structure

### Manual Validation Workflow
1. Setup: Valid MinerU + LLM tokens, sample PDF
2. Happy path: Run with URL and local file
3. Error paths: Invalid token, missing file, quota exceeded
4. Override testing: Custom LLM base URL
5. Dry-run: Validate without API calls
6. Traceability: Compare mindmap nodes to source_map

## Future Enhancements (Out of Scope)

1. **Batch Processing**: Process multiple PDFs in one command
2. **Progress Indicators**: Rich terminal UI with progress bars
3. **Interactive Mode**: Step through workflow with confirmations
4. **Web UI**: REST API + React frontend
5. **Result Caching**: Skip MinerU for already-processed PDFs
6. **Export Formats**: PDF annotations, HTML reports, DOCX summaries
