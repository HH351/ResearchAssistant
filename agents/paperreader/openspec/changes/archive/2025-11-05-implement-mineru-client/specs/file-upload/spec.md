# Capability: Local File Upload and Batch Processing

**Change ID**: `implement-mineru-client`
**Capability**: `file-upload`

## Overview

Enable parsing of local PDF files by uploading them to presigned S3 URLs and processing as batches. This workflow SHALL support files not accessible via public URLs.

## ADDED Requirements

### Requirement: Presigned URL Request
The client SHALL provide an `apply_upload_urls()` method that accepts a list of file metadata dictionaries, sends POST request to `/api/v4/file-urls/batch` endpoint, unwraps response wrapper, and returns dict with batch_id and file_urls array.

#### Scenario: Request presigned URLs for single file
**Given**: User has a local PDF file under 200MB
**When**: Client calls `apply_upload_urls([{"filename": "paper.pdf", "file_size": 1234567}])`
**Then**:
- Method SHALL return dict with 'batch_id' and 'file_urls' keys
- file_urls SHALL be an array containing presigned S3 URLs

### Requirement: File Upload to S3
The client SHALL provide an `upload_file()` method that accepts presigned URL and local file path, uploads file bytes using PUT request with Content-Type application/pdf, SHALL complete upload before presigned URL expires, and raises MinerUServiceError on upload failure.

#### Scenario: Upload file to presigned URL
**Given**: Valid presigned URL and readable local PDF file
**When**: Client calls `upload_file(presigned_url, Path("paper.pdf"))`
**Then**:
- File bytes SHALL be uploaded via PUT request
- HTTP status SHALL be 200 OK
- No exception SHALL be raised on success

#### Scenario: Upload timeout
**Given**: Slow network connection
**When**: File upload exceeds configured timeout
**Then**:
- Upload SHALL be cancelled
- MinerUServiceError SHALL be raised with timeout details
- Partial upload SHALL NOT create batch task

### Requirement: Batch Task Creation
The client SHALL provide a `create_extract_batch()` method that accepts batch_id and processing parameters, sends POST request to `/api/v4/extract/task/batch` endpoint, unwraps response wrapper, and returns batch_id for polling.

#### Scenario: Create batch after file upload
**Given**: Files successfully uploaded to presigned URLs
**When**: Client calls `create_extract_batch(batch_id, {"is_ocr": False})`
**Then**:
- Batch extract task SHALL be created via /api/v4/extract/task/batch endpoint
- Method SHALL unwrap response and return batch_id from data

### Requirement: Batch Status Polling
The client SHALL provide a `poll_batch()` method that accepts batch_id, timeout (default 600s), initial_interval (default 10s), polls batch status using exponential backoff, SHALL NOT exceed 30s maximum interval, unwraps response wrapper, checks extract_result array for all files' state, and returns batch data when all files have terminal state.

#### Scenario: Poll batch until completion
**Given**: Batch task created with multiple files
**When**: Client calls `poll_batch(batch_id, timeout=600)`
**Then**:
- Polling SHALL use exponential backoff starting at 10s
- Method SHALL check all entries in extract_result array
- Each result SHALL have file_name, state, full_zip_url (when done), err_msg fields
- Method SHALL return batch data when all files reach terminal state (done/failed)

### Requirement: File Size Validation
The client SHALL validate that each file is ≤ 200MB before requesting upload URLs, total batch does not exceed quota limits, and file paths exist and are readable.

#### Scenario: Reject oversized file
**Given**: Local PDF file is 250MB (exceeds 200MB limit)
**When**: Client attempts to request upload URL
**Then**:
- ValueError SHALL be raised before API call
- Error message SHALL indicate size limit
- No API quota SHALL be consumed
