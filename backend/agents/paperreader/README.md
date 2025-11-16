# PaperReader

Academic paper reading and analysis with traceable mindmaps powered by MinerU and LangGraph.

## Overview

PaperReader is a Python application that converts academic PDFs into traceable mindmaps, enabling intelligent paper analysis with source-level citation tracking. Each mindmap node includes precise references back to the original PDF content via `[Px.By]` markers.

### Key Features

- **PDF to Mindmap Conversion**: Transform academic papers into visual mindmaps
- **Source Traceability**: Every mindmap node links back to specific PDF locations
- **MinerU Integration**: Advanced PDF parsing with OCR and formula recognition
- **LangGraph Workflows**: Extensible multi-agent architecture for various analysis tasks
- **LLM-Powered Analysis**: Intelligent content understanding and summarization

## Installation

### Prerequisites

- Python 3.10 or higher
- pip or poetry for package management

### Install from Source

```bash
# Clone the repository
git clone <repository-url>
cd paperreader

# Install the package in editable mode
pip install -e .

# For development (includes testing tools)
pip install -e ".[dev]"
```

## Configuration

### Environment Setup

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` and configure the required settings:
   ```ini
   # MinerU API Token (get from https://mineru.net/settings)
   MINERU_TOKEN=your-mineru-api-token-here

   # LLM Provider Configuration
   LLM_API_KEY=your-llm-api-key-here
   LLM_BASE_URL=https://openrouter.ai/api/v1
   LLM_MODEL=gpt-4o-mini
   ```

### Configuration Options

| Variable | Description | Default |
|----------|-------------|---------|
| `MINERU_TOKEN` | MinerU API authentication token | **Required** |
| `LLM_API_KEY` | LLM provider API key | **Required** |
| `LLM_BASE_URL` | LLM API endpoint | `https://openrouter.ai/api/v1` |
| `LLM_MODEL` | LLM model name | `gpt-4o-mini` |
| `DOWNLOAD_DIR` | Directory for downloaded results | `data/downloads` |
| `UPLOAD_TEMP_DIR` | Temporary directory for uploads | `data/uploads` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `REQUEST_TIMEOUT` | HTTP request timeout (seconds) | `30` |
| `POLL_MAX_RETRY` | Maximum polling retry attempts | `40` |

### Validate Configuration

```bash
python demo.py --validate
```

This will check that all required credentials are set and data directories can be created.

## Usage

### Command Line Interface (Phase 5 Complete)

The CLI provides a complete end-to-end workflow for PDF to mindmap conversion:

#### Basic Usage

```bash
# Process PDF from URL
python demo.py --pdf https://arxiv.org/pdf/1706.03762.pdf

# Process local PDF file
python demo.py --pdf /path/to/paper.pdf

# Custom output directory
python demo.py --pdf paper.pdf --output-dir ./results

# Show version
python demo.py --version

# Show help
python demo.py --help
```

#### Validation and Dry-Run

```bash
# Validate configuration (checks API tokens and directories)
python demo.py --validate

# Dry-run validation (validates PDF source and configuration without API calls)
python demo.py --pdf https://example.com/paper.pdf --dry-run
```

#### LLM Configuration Overrides

```bash
# Override LLM provider and model
python demo.py --pdf paper.pdf \
  --llm-base-url https://api.openai.com/v1 \
  --llm-api-key sk-... \
  --model gpt-4

# Use custom OpenRouter model
python demo.py --pdf paper.pdf \
  --llm-base-url https://openrouter.ai/api/v1 \
  --model anthropic/claude-3-sonnet
```

#### Logging Options

```bash
# Verbose output (DEBUG level)
python demo.py --pdf paper.pdf --verbose

# Quiet mode (WARNING+ only)
python demo.py --pdf paper.pdf --quiet
```

#### Output Files

After successful processing, the CLI generates these files in `artifacts/<timestamp>/`:

| File | Description |
|------|-------------|
| `mindmap.mmd` | Mermaid mindmap syntax for visualization |
| `mindmap.json` | Nested JSON tree with `label`, `sourceId`, and `children` |
| `source_map.json` | Maps `[Px.By]` IDs to PDF locations (page, bbox) |
| `metadata.json` | Processing metadata (duration, model, node count, success) |
| `validation_report.json` | Error details with troubleshooting steps (only on failure) |

**Example Output**:

```bash
🚀 Processing PDF: https://arxiv.org/pdf/1706.03762.pdf
   Output: artifacts/2025-11-06_10-30-45

✅ PDF processing complete

Paper: Attention Is All You Need
Nodes: 15

Output files:
  📄 mindmap.mmd          Mermaid mindmap diagram
  📊 mindmap.json         Nested JSON tree structure
  🗺️  source_map.json     Source ID → PDF location mapping
  📋 metadata.json        Processing metadata

Completed in 45.67 seconds
```

### MinerU Client API (Phase 1 Complete)

The MinerU client provides direct access to PDF parsing capabilities:

```python
from paperreader.services.mineru import MinerUClient

# Initialize client (reads MINERU_TOKEN from .env)
client = MinerUClient()

# Parse PDF from URL
task_id = client.create_extract_task({"url": "https://example.com/paper.pdf"})
result = client.poll_task(task_id, timeout=300)
json_data = client.get_extract_json(result)

# Parse local PDF file
upload_data = client.apply_upload_urls([
    {"filename": "paper.pdf", "file_size": 1234567}
])
client.upload_file(upload_data["file_urls"][0], Path("paper.pdf"))
batch_id = client.create_extract_batch(upload_data["batch_id"], {"is_ocr": False})
results = client.poll_batch(batch_id, timeout=600)
```

See `paperreader/services/mineru.py` for full API documentation.

### Parsing & Traceability API (Phase 2 Complete)

Phase 2 provides structured PDF parsing, STTF generation, and source traceability:

```python
from paperreader.parsers.pdf_structures import parse_pdf_to_dataclass, fix_block_indexes
from paperreader.parsers.sttf_builder import build_sttf_full_text
from paperreader.utils.traceability import build_source_map, attach_original_text

# Step 1: Parse MinerU JSON to dataclasses
raw_json = client.get_extract_json(result)  # From Phase 1 MinerU client
root = parse_pdf_to_dataclass(raw_json)
root = fix_block_indexes(root)  # Fix inconsistent block indexes

# Step 2: Generate STTF with source markers
sttf_text = build_sttf_full_text(root)
# Output: "[P1.B1] Introduction to neural networks\n\n[P1.B2] Deep learning..."

# Step 3: Build source map for traceability
source_map = build_source_map(root)
# Output: {"P1.B1": {"text": "Introduction...", "page": 1, "bbox": [100, 100, 500, 150], "type": "text"}}

# Step 4: Enrich mindmap with source text (for Phase 3+)
mindmap_tree = {
    "label": "Introduction",
    "sourceId": ["P1.B1", "P1.B2"],
    "children": []
}
enriched_tree = attach_original_text(mindmap_tree, source_map)
# Adds "sourceText" field to each node with concatenated source content
```

**Key Features**:
- Type-safe dataclass parsing with `@dataclass_json`
- Sequential block index fixing for reliable SourceID generation
- STTF format with `[Px.By]` markers for LLM input
- O(1) source map lookup for mindmap enrichment
- Support for text, image, table, and equation blocks

See `paperreader/parsers/` and `paperreader/utils/traceability.py` for detailed API documentation.

### Agent Pipeline API (Phase 3 Complete)

Phase 3 provides a unified LangGraph workflow orchestrating the complete PDF to Mindmap pipeline:

```python
from paperreader.pipelines.pdf_to_mindmap import run_pipeline
from paperreader.agents.state import MindmapState

# Process PDF from URL - single function call
state = run_pipeline("https://example.com/paper.pdf")

# Check for errors
if state.validation_report:
    print(f"Error: {state.validation_report}")
else:
    # Access workflow outputs
    print(f"STTF text: {state.sttf_full_text}")
    print(f"Source map keys: {list(state.source_map.keys())}")
    print(f"Mindmap (stub): {state.mindmap_mermaid_raw}")

# Process local PDF file
state = run_pipeline("/path/to/paper.pdf")
```

**Workflow Steps**:
1. **Step 1**: PDF submission to MinerU (URL or file upload)
2. **Step 2**: MinerU polling with exponential backoff (5s → 30s max)
3. **Step 3**: JSON parsing to Root dataclass with fixed indexes
4. **Step 4**: STTF generation with `[Px.By]` markers
5. **Step 5**: LLM placeholder (real LLM integration in Phase 4)

**Error Handling**:
- Non-retryable errors: `MinerUAuthError`, `MinerUQuotaError`, `MinerUParsingError`
- Retryable errors: `MinerUServiceError` (max 3 retries with backoff)
- All errors captured in `state.validation_report`

**Advanced Usage**:
```python
from paperreader.agents.mindmap_agent import MindmapAgent
from paperreader.services.mineru import MinerUClient

# Direct agent access with custom dependencies
client = MinerUClient()
agent = MindmapAgent(mineru_client=client)

# Run workflow with initial state
initial_state = MindmapState(pdf_source="https://example.com/paper.pdf")
final_state = agent.run(initial_state)
```

See `paperreader/agents/` and `paperreader/pipelines/` for detailed API documentation.

### Python API (Future Phases)

```python
from paperreader import PaperReader

# Initialize reader
reader = PaperReader()

# Process PDF from URL
result = reader.process_url("https://arxiv.org/pdf/2301.00000.pdf")

# Process local PDF file
result = reader.process_file("/path/to/paper.pdf")

# Access traceable mindmap
print(result.mindmap_json)
```

## Development

### Project Structure

```
paperreader/
├── agents/                    # Phase 3: LangGraph agent implementations
│   ├── state.py               # Pydantic state model for workflow tracking
│   └── mindmap_agent.py       # MindmapAgent orchestrating PDF to Mindmap workflow
├── pipelines/                 # Phase 3: State-based workflow definitions
│   └── pdf_to_mindmap.py      # LangGraph StateGraph for mindmap workflow
├── services/                  # External service wrappers (MinerU, LLM)
│   └── mineru.py              # Phase 1: MinerU API client
├── parsers/                   # Phase 2: Data structures and parsing logic
│   ├── pdf_structures.py      # Dataclass definitions and JSON parsing
│   └── sttf_builder.py        # STTF generation with [Px.By] markers
├── utils/                     # Logging and utility functions
│   ├── logging_setup.py       # Phase 0: Logging configuration
│   └── traceability.py        # Phase 2: Source mapping utilities
└── config.py                  # Phase 0: Centralized configuration

tests/                         # Test suite
├── test_config.py             # Configuration tests
├── test_logging.py            # Logging tests
├── test_mineru_client.py      # MinerU client success path tests
├── test_mineru_errors.py      # MinerU client exception tests
├── test_parsers.py            # Phase 2: Parsing and traceability tests
├── test_state.py              # Phase 3: MindmapState validation tests
├── test_mindmap_agent.py      # Phase 3: MindmapAgent unit tests
├── test_pipeline.py           # Phase 3: Pipeline integration tests
└── fixtures/                  # Test data and fixtures
    └── sample_mineru.json     # Phase 2: Sample MinerU JSON for tests

doc/                           # Documentation
└── phases/                    # Phase implementation guides
```

### Running Tests

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_config.py

# Run with coverage
pytest --cov=paperreader tests/

# Run with verbose output
pytest -v tests/
```

### Code Quality

```bash
# Format code
black paperreader/

# Check linting
ruff check paperreader/

# Type checking
mypy paperreader/
```

## Development Phases

The project follows a 5-phase implementation plan:

- **Phase 0** (✅ Complete): Environment setup, configuration, logging
- **Phase 1** (✅ Complete): MinerU API integration (URL + file upload workflows)
- **Phase 2** (✅ Complete): Parsing & traceability (dataclasses, STTF, source mapping)
- **Phase 3** (✅ Complete): MindmapAgent + LangGraph pipeline (workflow orchestration)
- **Phase 4** (✅ Complete): LLM prompting & Mermaid validation (mindmap generation)
- **Phase 5** (✅ Complete): CLI interface & acceptance testing (82 tests passing)

**Testing Summary**:
- Unit tests: 69 tests (output writers, title extraction, console formatting, error mapping)
- Integration tests: 13 tests (end-to-end CLI workflows with mocked pipeline)
- Manual acceptance: Validated --validate, --dry-run, --help, error handling

See `doc/phases/` for detailed phase documentation.

## STTF Format

STTF (Source-Tagged Text Format) enables traceability between mindmap nodes and PDF source locations:

```
[P5.B1] Introduction to neural networks
[P5.B2] Deep learning has revolutionized...
[P6.B1] Architecture details are shown in Figure 2.
```

Where:
- `Px` = Page number (0-indexed internally, 1-indexed for display)
- `By` = Block number within that page
- Example: `[P5.B1]` = Page 5, Block 1

## License

MIT License - see LICENSE file for details.

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes with tests
4. Submit a pull request

## Support

- **Documentation**: See `doc/` directory for detailed guides
- **Issues**: Report bugs and feature requests via GitHub issues
- **MinerU API**: https://mineru.net/docs
- **LangGraph**: https://langchain-ai.github.io/langgraph/

## Acknowledgments

- **MinerU**: PDF parsing and OCR capabilities
- **LangGraph**: Multi-agent workflow orchestration
- **OpenRouter**: LLM API access
