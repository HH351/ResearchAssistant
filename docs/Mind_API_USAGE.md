# PaperReader API Usage Guide

This document describes how to use the PaperReader FastAPI HTTP service for PDF-to-mindmap conversion.

## Quick Start

### 1. Install Dependencies

```bash
pip install fastapi uvicorn
```

### 2. Configure Environment

Copy `.env.example` to `.env` and update your credentials:

```bash
cp .env.example .env
```

Edit `.env` and add your API keys:
```ini
MINERU_TOKEN=your-mineru-api-token
OPENAI_API_KEY=your-llm-api-key
```

### 3. Start the API Service

```bash
python run_api.py
```

The service will start on `http://0.0.0.0:8000` (or the host/port configured in your `.env`).

## API Endpoints

### Submit PDF File (Upload)

**POST** `/api/v1/mindmap/upload`

Upload a PDF file for mindmap generation.

**Request:**
```bash
curl -X POST \
  -F "file=@/path/to/paper.pdf" \
  http://localhost:8000/api/v1/mindmap/upload
```

**Response (202 Accepted):**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "pending",
  "message": "File uploaded successfully. Use GET /api/v1/tasks/{task_id} to check status."
}
```

**Constraints:**
- File must be PDF format (`Content-Type: application/pdf`)
- Maximum file size: 50MB

**Error Responses:**
- `413 Payload Too Large`: File exceeds size limit
- `422 Unprocessable Entity`: Invalid file type

### Submit PDF URL

**POST** `/api/v1/mindmap/url`

Submit a PDF URL for remote processing.

**Request:**
```bash
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com/paper.pdf"}' \
  http://localhost:8000/api/v1/mindmap/url
```

**Response (202 Accepted):**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "pending",
  "message": "URL submitted successfully. Use GET /api/v1/tasks/{task_id} to check status."
}
```

**Error Responses:**
- `400 Bad Request`: Invalid URL or URL not accessible

### Check Task Status

**GET** `/api/v1/tasks/{task_id}`

Check the status of a submitted task and retrieve results.

**Request:**
```bash
curl http://localhost:8000/api/v1/tasks/550e8400-e29b-41d4-a716-446655440000
```

**Basic Response (default):**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "created_at": "2025-11-11T10:00:00",
  "completed_at": "2025-11-11T10:02:30",
  "message": "Processing completed successfully",
  "mindmap_summary": {
    "node_count": 45,
    "max_depth": 4,
    "has_validation_errors": false
  },
  "validation_summary": {
    "is_valid": true,
    "error_count": 0,
    "warning_count": 1
  }
}
```

> ℹ️  Basic mode intentionally omits the large payload fields (`mindmap_json`, `source_map`,
> `validation_report`, `pdf_metadata`) so polling stays light-weight. Use `?detail=full`
> once the task completes to fetch the full artifacts.

**Detailed Response (with `?detail=full`):**

```bash
curl http://localhost:8000/api/v1/tasks/550e8400-e29b-41d4-a716-446655440000?detail=full
```

**Response includes additional fields:**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "created_at": "2025-11-11T10:00:00",
  "completed_at": "2025-11-11T10:02:30",
  "message": "Processing completed successfully",
  "mindmap_summary": {
    "node_count": 41,
    "max_depth": 4,
    "has_validation_errors": false
  },
  "validation_summary": {
    "is_valid": true,
    "error_count": 0,
    "warning_count": 1
  },
  "mindmap_json": {
    "label": "Understanding Transformer Efficiency",
    "sourceId": ["P1.B1", "P8.B4"],
    "level": 0,
    "sourceText": "Abstract: This paper introduces...\nWe evaluate on...",
    "sourceMarkers": ["P1.B1", "P1.B2", "P2.B1", "P8.B4"],
    "bbox": {
      "1": [[50, 60, 540, 140]],
      "2": [[48, 70, 538, 160]]
    },
    "pages": [1, 2],
    "children": [
      {
        "label": "1. Introduction",
        "sourceId": ["P1.B1", "P2.B4"],
        "level": 1,
        "sourceText": "Deep learning adoption has exploded...",
        "sourceMarkers": ["P1.B1", "P1.B2", "P2.B4"],
        "bbox": {
          "1": [[52, 160, 540, 360]],
          "2": [[52, 70, 530, 120]]
        },
        "pages": [1, 2],
        "children": [
          {
            "label": "1.1 Motivation",
            "sourceId": ["P2.B1", "P2.B4"],
            "level": 2,
            "sourceText": "Scaling transformers remains expensive...",
            "sourceMarkers": ["P2.B1", "P2.B2", "P2.B3", "P2.B4"],
            "bbox": {
              "2": [[60, 70, 520, 220]]
            },
            "pages": [2],
            "children": []
          }
        ]
      },
      {
        "label": "2. Methods",
        "sourceId": ["P3.B1", "P5.B6"],
        "level": 1,
        "sourceText": "We propose a sparsity-aware routing module...",
        "sourceMarkers": ["P3.B1", "P4.B2", "P5.B6"],
        "bbox": {
          "3": [[55, 80, 535, 700]],
          "4": [[55, 90, 535, 720]],
          "5": [[55, 70, 535, 360]]
        },
        "pages": [3, 4, 5],
        "children": [
          {
            "label": "2.1 Routing Strategy",
            "sourceId": ["P4.B1", "P4.B5"],
            "level": 2,
            "sourceText": "Routing uses token importance estimated by...",
            "sourceMarkers": ["P4.B1", "P4.B2", "P4.B3", "P4.B4", "P4.B5"],
            "bbox": {
              "4": [[70, 120, 520, 640]]
            },
            "pages": [4],
            "children": []
          }
        ]
      }
    ]
  },
  "source_map": {
    "P1.B1": {
      "text": "Introduction to efficient transformers.",
      "page": 1,
      "type": "text",
      "bbox": [48, 160, 540, 200]
    },
    "P2.B4": {
      "text": "We analyze compute/memory trade-offs.",
      "page": 2,
      "type": "text",
      "bbox": [50, 210, 520, 250]
    },
    "P4.B3": {
      "text": "Routing decisions are differentiable...",
      "page": 4,
      "type": "text",
      "bbox": [60, 310, 515, 360]
    }
  },
  "validation_report": {
    "is_valid": true,
    "errors": [],
    "warnings": [
      {
        "code": "overlap",
        "message": "Two nodes reference the same span",
        "node": "2. Methods → 2.1 Routing Strategy"
      }
    ],
    "checks": {
      "schema": "passed",
      "sourceId_span": "passed",
      "orphan_nodes": "passed"
    }
  },
  "pdf_metadata": {
    "page_count": 12,
    "backend": "mineru-layout-parser",
    "version": "v1.0.0",
    "pages": [
      {
        "page_idx": 0,
        "page_size": [595, 842],
        "block_count": 4,
        "block_types": {
          "text": 3,
          "image": 1
        }
      },
      {
        "page_idx": 1,
        "page_size": [595, 842],
        "block_count": 5,
        "block_types": {
          "text": 5
        }
      }
    ]
  }
}
```

**Task Status Values:**
- `pending`: Task queued, waiting to be processed
- `processing`: PDF is being converted to mindmap
- `completed`: Processing finished successfully
- `failed`: Processing failed with error

**Error Responses:**
- `404 Not Found`: Task ID does not exist or has expired

## Task Retention

Tasks and their results are kept for 24 hours, after which they are automatically deleted. Make sure to retrieve your results within this timeframe.

## Configuration

API service behavior can be configured via environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `API_HOST` | `0.0.0.0` | Host address to bind the service |
| `API_PORT` | `8000` | Port to bind the service |
| `API_MAX_FILE_SIZE` | `52428800` | Maximum upload file size in bytes (50MB) |
| `API_TASK_RETENTION_HOURS` | `24` | How long to keep task results |

## Complete Example

```python
import requests
import time

API_URL = "http://localhost:8000/api/v1"

# 1. Submit PDF
with open("paper.pdf", "rb") as f:
    response = requests.post(
        f"{API_URL}/mindmap/upload",
        files={"file": f}
    )

task = response.json()
task_id = task["task_id"]
print(f"Task submitted: {task_id}")

# 2. Poll for completion
while True:
    response = requests.get(f"{API_URL}/tasks/{task_id}")
    status = response.json()

    if status["status"] == "completed":
        print("Processing complete!")
        # Fetch the detailed payload (mindmap_json, source_map, etc.)
        full_results = requests.get(
            f"{API_URL}/tasks/{task_id}", params={"detail": "full"}
        ).json()
        mindmap = full_results["mindmap_json"]
        print(f"Generated mindmap with {full_results['mindmap_summary']['node_count']} nodes")
        break
    elif status["status"] == "failed":
        print(f"Processing failed: {status.get('message')}")
        break
    else:
        print(f"Status: {status['status']}")
        time.sleep(5)  # Wait 5 seconds before polling again

# 3. Get detailed results
response = requests.get(f"{API_URL}/tasks/{task_id}?detail=full")
full_results = response.json()
print(f"Full mindmap: {full_results['mindmap_json']}")
```

## Notes

- PDF processing is asynchronous. Always check task status using the returned `task_id`.
- The `[Px.By]` markers in mindmap nodes provide source traceability to the original PDF.
- Processing time varies based on PDF size (typically 1-5 minutes for standard papers).
- Rate limits and quotas are determined by your MinerU API token.

## CLI Interface Still Available

The HTTP API is additive - the original CLI interface remains functional:

```bash
python demo.py --pdf https://example.com/paper.pdf
```

See `README.md` for CLI usage details.
