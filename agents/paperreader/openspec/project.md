# Project Context

## Purpose

**PaperReader** is a Python application for intelligent academic paper reading and analysis. The project features an extensible multi-agent architecture designed to support various paper understanding tasks.

### Current Features

- **PDF to Traceable Mindmap**: Converts academic PDFs into traceable mindmaps using a single-agent LangGraph workflow
  - Parses PDFs via MinerU API with precise location tracking
  - Generates STTF (Source-Tagged Text Format) with `[Px.By]` markers for traceability
  - Creates Mermaid mindmaps preserving source references
  - Validates and converts to nested JSON with full source traceability

### Future Capabilities

- Q&A over paper content with source citations
- Technical term explanation and glossary generation
- Multi-paper comparison and synthesis
- Paper summarization at various granularities
- Citation network analysis

## Tech Stack

### Core Technologies
- **Python 3.8+** - Primary language
- **LangGraph** - State-based workflow orchestration
- **dataclasses + dataclasses-json** - Data structure definitions

### External Services
- **MinerU API** - PDF parsing with location tracking
- **LLM Providers** - OpenRouter/OpenAI compatible APIs for mindmap generation
- **Mermaid** - Mindmap visualization format

### Development Tools
- **pytest** - Testing framework
- **ruff** - Fast linting (optional)
- **black** - Code formatting (optional)
- **mypy** - Type checking (optional)

## Project Conventions

### Code Style

- **Naming**:
  - `snake_case` for functions, variables, modules
  - `PascalCase` for classes
  - `UPPER_CASE` for constants
- **Data Structures**: Use `@dataclass` with `@dataclass_json` for API response parsing
- **Logging**: Module-level loggers via `logging.getLogger(__name__)` with standardized format
- **Type Hints**: Encouraged for public APIs and complex functions

### Architecture Patterns

- **Single Agent Design**: Keep workflow logic in single agent classes (e.g., `MindmapAgent.run(state)`) - avoid premature multi-agent complexity
- **State-Based Flow**: LangGraph state contains all workflow context (`pdf_source`, `task_id`, `sttf_full_text`, `mindmap_json`, etc.)
- **Service Layer**: External APIs wrapped in service classes (`services/mineru_client.py`, `services/llm_client.py`)
- **Validation Gates**: Always validate intermediate outputs (Mermaid syntax, SourceID completeness) before proceeding
- **Extensibility**: New agents added to `agents/` integrate into LangGraph pipeline without disrupting existing functionality
- **Configuration**: Centralized in `config.py` with environment variable overrides

### Code Organization

```
paperreader/
├── agents/           # Agent implementations (mindmap_agent.py)
├── pipelines/        # LangGraph StateGraph workflows
├── services/         # External service wrappers (reusable)
├── parsers/          # Data structures, STTF generation, format parsing
├── utils/            # Traceability, helpers (reusable utilities)
├── config.py         # Centralized configuration
└── demo.py           # CLI entry point
```

### Testing Strategy

- **Unit Tests**: Mock external services (MinerU, LLM) to test logic in isolation
- **Integration Tests**: Use fixture data (`tests/fixtures/sample_mineru.json`) for pipeline validation
- **Manual Validation**: Human verification that mindmap nodes correctly trace to source PDF sections
- **Coverage**: Use `pytest --cov=paperreader tests/` for coverage reports

### Git Workflow

- **Branching**: Feature branches from main (`feature/<feature-name>`)
- **Commits**: Descriptive messages following conventional format (feat, fix, refactor, docs)
- **Testing**: Run `pytest` before commits to ensure tests pass

## Domain Context

### STTF Format (Source-Tagged Text Format)

STTF tags each content block with `[Px.By]` markers:
- `Px` = page number (0-indexed in dataclass, 1-indexed in display)
- `By` = block number within that page
- Example: `[P5.B1]` refers to page 5, block 1

These markers enable **bidirectional mapping** between mindmap nodes and source PDF locations for full traceability.

### MinerU API Integration

- **Two Workflows**:
  1. URL-based parsing (direct PDF URL submission)
  2. Local file upload (with pre-signed S3 URLs)
- **Polling Strategy**: Exponential backoff (5s → 30s max) when checking task status
- **Error Handling**: Map MinerU error codes to appropriate retry/abort logic
- **Limits**:
  - Single file: ≤200MB, ≤600 pages
  - Daily quota: 2000 pages (high-priority)

### Development Phases

The project follows a 5-phase implementation plan documented in `doc/phases/`:
- **Phase 0**: Environment setup, configuration, logging
- **Phase 1**: MinerU API integration
- **Phase 2**: Parsing & traceability
- **Phase 3**: MindmapAgent + LangGraph pipeline
- **Phase 4**: LLM prompting & Mermaid validation
- **Phase 5**: CLI interface & acceptance testing

## Important Constraints

### Technical Constraints
- **MinerU Limits**: 200MB/600 pages per file, 2000 pages/day quota
- **LLM Token Limits**: STTF generation must be complete (no truncation) but use markers for compression
- **Validation Requirements**: All Mermaid syntax and SourceID references must validate before JSON conversion
- **Index Fixing**: MinerU block indexes may be inconsistent - must fix during parsing

### Design Principles
- **Avoid Complexity**: No multi-agent systems until proven necessary
- **Avoid Redundancy**: Reuse existing code structures rather than creating duplicates
- **Avoid Optional Paths**: Remove unnecessary execution branches for clarity
- **Avoid Premature Abstraction**: Implement features as needed, not speculatively
- **No Fallback Mechanisms**: Unless explicitly required

## External Dependencies

### MinerU API
- **Service**: PDF parsing with location tracking
- **Authentication**: Token-based (via `MINERU_TOKEN` env var)
- **Configuration**: Base URL, timeout, retry limits in `config.py`
- **Documentation**: See `doc/mineru_api.md`

### LLM Providers
- **Supported**: OpenRouter, OpenAI-compatible APIs
- **Authentication**: API key via `LLM_API_KEY` env var
- **Configuration**:
  - Base URL: `LLM_BASE_URL`
  - Model: `LLM_MODEL` (default: `gpt-4o-mini`)
  - Max tokens: `LLM_MAX_TOKENS`
- **Usage**: Mindmap generation from STTF text

### Environment Variables
Required configuration in `.env` (see `.env.example`):
```ini
MINERU_TOKEN=your-mineru-api-token
LLM_API_KEY=your-llm-api-key
LLM_BASE_URL=https://api.your-llm-provider.com
LLM_MODEL=gpt-4o-mini
UPLOAD_TEMP_DIR=data/uploads
```
