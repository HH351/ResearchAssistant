# Proposal: implement-cli-acceptance-testing

## Summary

Implement Phase 5 of the PDF to Mindmap pipeline: CLI interface enhancements, artifact output generation, and manual acceptance testing infrastructure. This change provides the user-facing interface for running the complete pipeline and validates the end-to-end workflow.

## Problem

Phases 0-4 have implemented the complete PDF to Mindmap pipeline, but there is currently no practical way for users to:
- Run the pipeline with a simple command-line interface
- Get structured output files (Mermaid, JSON, validation reports) for analysis
- Validate that mindmap nodes correctly trace back to source PDF content
- Override LLM configuration for testing different providers
- Troubleshoot errors with clear, actionable error messages

The current `demo.py` only validates configuration but does not process PDFs.

## Goals

1. **CLI Interface**: Enhance `demo.py` to accept PDF inputs and optional parameters
2. **Artifact Generation**: Write structured output files to an artifacts directory
3. **Error Reporting**: Provide friendly error messages with actionable guidance
4. **Manual Validation**: Enable human verification of mindmap quality and traceability
5. **Documentation**: Update README with usage examples and output format reference

## Non-Goals

- Web UI or REST API (future enhancement)
- Batch processing of multiple PDFs (future enhancement)
- Interactive mode or progress bars (future enhancement)
- Advanced visualization of mindmaps (use external tools like Mermaid Live Editor)

## Proposed Changes

### 1. CLI Command Interface (cli-interface spec)

Enhance `demo.py` with:
- `--pdf <path_or_url>` (required): Input PDF source
- `--output-dir <dir>` (optional): Output directory, default `artifacts/<timestamp>`
- `--llm-base-url <url>` (optional): Override LLM base URL from config
- `--llm-api-key <key>` (optional): Override LLM API key from config
- `--model <name>` (optional): Override LLM model name
- `--dry-run` (optional): Validate inputs without calling external APIs

The script should:
- Auto-detect local file vs URL based on `--pdf` argument
- Initialize logging and configuration
- Call `run_pipeline(pdf_source)` with overridden config if provided
- Handle errors gracefully with friendly messages

### 2. Artifact Output (artifact-generation spec)

Write output files to `<output-dir>/`:
- `mindmap.mmd`: Raw Mermaid mindmap syntax
- `mindmap.json`: Nested JSON structure with traceability fields
- `source_map.json`: SourceID → original text mapping (optional, for debugging)
- `validation_report.json`: Error/retry details if workflow failed
- `metadata.json`: Workflow metadata (timestamps, PDF source, model used)

Console output should display:
- Paper title (extracted from first page or filename)
- Total node count
- Error summary (if validation_report present)
- Output directory path

### 3. Error Handling (error-messages spec)

Provide friendly error messages for common failures:
- **MinerU Auth Error (401)**: "Authentication failed. Check MINERU_TOKEN in .env"
- **MinerU Quota Error (403)**: "Daily quota exceeded. Check your MinerU dashboard"
- **MinerU Service Error (500+)**: "MinerU service error. Try again later"
- **LLM Auth Error (401)**: "LLM authentication failed. Check LLM_API_KEY"
- **LLM Token Limit (400)**: "PDF too large for model context. Try smaller paper or higher-limit model"
- **Network Timeout**: "Request timeout. Check network connection"

Include diagnostic info:
- `task_id` / `batch_id` from MinerU
- `trace_id` if available
- File size / page count for file limit errors

### 4. README Documentation (readme-updates spec)

Update README.md with:
- **Usage Examples**: Real commands for processing PDFs
- **Output Structure**: Explain each output file format
- **Error Troubleshooting**: Common errors and solutions
- **Manual Validation**: How to verify mindmap quality
- **Example Output**: Sample mindmap.json snippet with traceability

## Dependencies

- Requires Phases 0-4 completed (all currently complete)
- Requires `run_pipeline()` function from `pipelines/pdf_to_mindmap.py`
- Requires `MindmapState` with all fields populated

## Testing Strategy

### Automated Tests
- Unit test CLI argument parsing
- Unit test output file generation
- Unit test error message formatting
- Integration test with mocked pipeline (validate file writes)

### Manual Acceptance Testing
1. Run with URL: `python demo.py --pdf https://example.com/paper.pdf`
2. Run with local file: `python demo.py --pdf /path/to/paper.pdf`
3. Verify Mermaid syntax with `mmdc --check artifacts/<timestamp>/mindmap.mmd`
4. Compare mindmap.json nodes with source_map.json to validate traceability
5. Test error scenarios: invalid token, missing PDF, network failure
6. Test LLM override: `--llm-base-url`, `--llm-api-key` parameters

### Validation Checklist (from phase5_cli_acceptance.md)
- [ ] `python demo.py --pdf <url>` runs successfully and generates output files
- [ ] Mermaid file passes `mmdc --check` validation
- [ ] JSON structure has no empty nodes, all SourceIDs are non-empty lists
- [ ] README includes example output and explanations
- [ ] CLI parameter priority: command-line args > environment variables
- [ ] Both local file and URL workflows tested and verified
- [ ] Dry-run mode provides clear output without API calls

## Open Questions

1. Should we support `--output-format` to choose between Mermaid/JSON/both?
   - **Resolution**: Output both by default, can add format selection later

2. Should we extract paper title from PDF metadata or first page content?
   - **Resolution**: Use first page text block as title, fallback to filename

3. Should `--dry-run` mode validate file existence and size limits?
   - **Resolution**: Yes, check file size <200MB and <600 pages for local files

4. Should we support progress output for large PDFs?
   - **Resolution**: Log polling progress at INFO level, no fancy progress bars in Phase 5

## Timeline

- CLI interface enhancement: 2 hours
- Artifact generation logic: 2 hours
- Error handling and messages: 1 hour
- README documentation: 1 hour
- Manual testing and validation: 2 hours
- **Total**: 8 hours

## Success Metrics

- Users can process a PDF with a single command
- All output files are generated and valid
- Error messages provide clear next steps
- Manual validation confirms mindmap nodes trace to correct PDF content
- README is sufficient for new users to run the tool independently
