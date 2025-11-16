# Capability: Result Download and Extraction

**Change ID**: `implement-mineru-client`
**Capability**: `result-download`

## Overview

Enable efficient download and extraction of MinerU parsing results packaged as ZIP files. The client SHALL stream downloads to handle large files and validate ZIP integrity before extraction.

## ADDED Requirements

### Requirement: Streaming Download
The client SHALL download ZIP files using streaming: use requests with stream=True to avoid loading entire file in memory, write chunks to disk progressively (8KB chunk size), and support files up to several hundred MB without memory issues.

#### Scenario: Download large ZIP file
**Given**: Task completed with 150MB result ZIP
**When**: Client downloads with streaming
**Then**:
- Download SHALL use chunked transfer
- Memory usage SHALL remain constant (not proportional to file size)
- File SHALL be written to disk progressively

### Requirement: ZIP Validation
The client SHALL validate downloaded files before extraction: verify file is valid ZIP format using zipfile.is_zipfile(), raise MinerUServiceError if file is corrupted or not a ZIP, and prevent extraction of malformed archives.

#### Scenario: Detect corrupted ZIP
**Given**: Network interruption corrupts downloaded ZIP
**When**: Client attempts to extract file
**Then**:
- zipfile.is_zipfile() SHALL return False
- MinerUServiceError SHALL be raised with "not a valid ZIP" message
- No partial extraction SHALL occur

### Requirement: Safe Extraction
The client SHALL extract ZIP contents safely: extract to configured download directory, create unique subdirectory per task/batch to avoid conflicts, include task_id or batch_id in directory name for traceability, and handle nested directory structures in ZIP.

#### Scenario: Extract to unique directory
**Given**: Multiple tasks completing with results
**When**: Each result is extracted
**Then**:
- Each extraction SHALL use unique directory name
- Directory names SHALL include task_id or batch_id
- No file conflicts SHALL occur between extractions

### Requirement: Cleanup
The client SHALL manage disk space: delete ZIP file after successful extraction, keep extracted directory for JSON parsing, log extraction location for debugging, and optionally clean up old extractions (future enhancement).

#### Scenario: Clean up after extraction
**Given**: ZIP file successfully extracted
**When**: Extraction completes
**Then**:
- ZIP file SHALL be deleted
- Extracted directory SHALL remain
- Extraction path SHALL be logged

### Requirement: JSON Retrieval
The client SHALL provide a method to extract JSON from results: search extracted directory recursively for .json files, raise MinerUServiceError if no JSON found, parse and return JSON as Python dict, and handle UTF-8 encoding properly.

#### Scenario: Extract JSON from results
**Given**: Task completed with state="done" and ZIP extracted
**When**: Client calls get_extract_json(task_data)
**Then**:
- Method SHALL verify state="done" before processing
- Method SHALL use full_zip_url from task_data for download
- Method SHALL locate JSON file in extracted directory (recursive search)
- JSON SHALL be parsed as Python dict
- UTF-8 encoding SHALL be handled correctly

#### Scenario: Handle missing JSON
**Given**: ZIP extracted but contains no JSON files
**When**: Client calls get_extract_json()
**Then**:
- MinerUServiceError SHALL be raised
- Error message SHALL include "No JSON file found"
- Error message SHALL include extraction directory path
