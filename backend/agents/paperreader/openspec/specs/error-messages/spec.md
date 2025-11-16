# error-messages Specification

## Purpose
TBD - created by archiving change implement-cli-acceptance-testing. Update Purpose after archive.
## Requirements
### Requirement: MinerU Error Message Formatting

The system SHALL provide friendly error messages for MinerU API failures.

#### Scenario: MinerU authentication error

GIVEN MinerUAuthError raised (401 Unauthorized)
WHEN formatting error message
THEN message SHALL say "MinerU authentication failed"
AND message SHALL include "Check your MINERU_TOKEN in .env file"
AND message SHALL include link to "https://mineru.net/settings"
AND message SHALL include task_id if available
AND message SHALL NOT expose full token value

#### Scenario: MinerU quota exceeded error

GIVEN MinerUQuotaError raised (403 Forbidden or specific quota code)
WHEN formatting error message
THEN message SHALL say "Daily quota exceeded"
AND message SHALL include "Check your MinerU dashboard for limits"
AND message SHALL include current date for context
AND message SHALL suggest waiting until quota reset

#### Scenario: MinerU service error

GIVEN MinerUServiceError raised (500+ server errors)
WHEN formatting error message
THEN message SHALL say "MinerU service temporarily unavailable"
AND message SHALL include HTTP status code
AND message SHALL suggest "Try again in a few minutes"
AND message SHALL include task_id for support reference
AND message SHALL note that retry was attempted if applicable

#### Scenario: MinerU file size limit error

GIVEN PDF exceeds 200MB size limit
WHEN formatting error message
THEN message SHALL say "PDF file too large"
AND message SHALL include actual file size
AND message SHALL include limit "200MB"
AND message SHALL suggest compressing PDF or splitting pages

#### Scenario: MinerU page count limit error

GIVEN PDF exceeds 600 pages
WHEN formatting error message
THEN message SHALL say "PDF has too many pages"
AND message SHALL include actual page count
AND message SHALL include limit "600 pages"
AND message SHALL suggest splitting PDF into sections

---

### Requirement: LLM Error Message Formatting

The system SHALL provide friendly error messages for LLM API failures.

#### Scenario: LLM authentication error

GIVEN LLM API returns 401 Unauthorized
WHEN formatting error message
THEN message SHALL say "LLM authentication failed"
AND message SHALL include "Check your LLM_API_KEY in .env file"
AND message SHALL include LLM provider name from base URL
AND message SHALL suggest verifying API key validity
AND message SHALL NOT expose full API key

#### Scenario: LLM token limit error

GIVEN LLM API returns 400 with token limit exceeded
WHEN formatting error message
THEN message SHALL say "PDF content exceeds model context limit"
AND message SHALL include estimated token count if available
AND message SHALL suggest using model with larger context window
AND message SHALL list alternative models (e.g., gpt-4-32k)
AND message SHALL suggest trying shorter/simpler paper

#### Scenario: LLM rate limit error

GIVEN LLM API returns 429 Too Many Requests
WHEN formatting error message
THEN message SHALL say "Rate limit exceeded"
AND message SHALL include retry-after time if available
AND message SHALL note that automatic retry was attempted
AND message SHALL suggest waiting before retry

#### Scenario: LLM timeout error

GIVEN LLM API request times out
WHEN formatting error message
THEN message SHALL say "LLM request timed out"
AND message SHALL include timeout duration (e.g., "300 seconds")
AND message SHALL suggest checking network connection
AND message SHALL suggest increasing REQUEST_TIMEOUT in config

#### Scenario: LLM malformed response error

GIVEN LLM returns invalid Mermaid syntax
WHEN formatting error message
THEN message SHALL say "LLM generated invalid mindmap"
AND message SHALL include validation error details
AND message SHALL note retry count
AND message SHALL suggest trying different model or prompt

---

### Requirement: Network Error Message Formatting

The system SHALL provide friendly error messages for network failures.

#### Scenario: Connection timeout

GIVEN request times out before response
WHEN formatting error message
THEN message SHALL say "Connection timed out"
AND message SHALL include endpoint that timed out
AND message SHALL suggest checking network connection
AND message SHALL suggest checking firewall settings

#### Scenario: Connection refused

GIVEN server refuses connection
WHEN formatting error message
THEN message SHALL say "Could not connect to server"
AND message SHALL include server hostname
AND message SHALL suggest checking URL is correct
AND message SHALL suggest checking server is running

#### Scenario: DNS resolution failure

GIVEN hostname cannot be resolved
WHEN formatting error message
THEN message SHALL say "Cannot resolve hostname"
AND message SHALL include hostname that failed
AND message SHALL suggest checking spelling of URL
AND message SHALL suggest checking DNS/internet connection

#### Scenario: SSL certificate error

GIVEN SSL certificate validation fails
WHEN formatting error message
THEN message SHALL say "SSL certificate verification failed"
AND message SHALL include hostname
AND message SHALL warn about security implications
AND message SHALL NOT suggest disabling verification

---

### Requirement: File Error Message Formatting

The system SHALL provide friendly error messages for file operation failures.

#### Scenario: File not found error

GIVEN local PDF file does not exist
WHEN formatting error message
THEN message SHALL say "PDF file not found"
AND message SHALL include full file path attempted
AND message SHALL suggest checking path spelling
AND message SHALL suggest using absolute path

#### Scenario: Permission denied error

GIVEN file exists but not readable
WHEN formatting error message
THEN message SHALL say "Permission denied reading file"
AND message SHALL include file path
AND message SHALL suggest checking file permissions
AND message SHALL provide example chmod command if on Unix

#### Scenario: Invalid PDF format error

GIVEN file is not valid PDF format
WHEN formatting error message
THEN message SHALL say "File is not a valid PDF"
AND message SHALL include file path
AND message SHALL suggest checking file extension
AND message SHALL suggest trying to open file in PDF viewer first

#### Scenario: Disk space error

GIVEN insufficient disk space for output
WHEN formatting error message
THEN message SHALL say "Insufficient disk space"
AND message SHALL include output directory path
AND message SHALL suggest clearing space or using different location
AND message SHALL include required space estimate if available

---

### Requirement: Validation Error Message Formatting

The system SHALL provide friendly error messages for validation failures.

#### Scenario: Mermaid syntax error

GIVEN Mermaid validator detects syntax error
WHEN formatting error message
THEN message SHALL say "Invalid Mermaid syntax in mindmap"
AND message SHALL include line number where error occurred
AND message SHALL include snippet of problematic text
AND message SHALL suggest what syntax rule was violated

#### Scenario: SourceID mismatch error

GIVEN mindmap references non-existent SourceID
WHEN formatting error message
THEN message SHALL say "Mindmap node references invalid source"
AND message SHALL include invalid SourceID
AND message SHALL include node label for context
AND message SHALL note this may indicate LLM hallucination

#### Scenario: Empty mindmap error

GIVEN LLM generates mindmap with no nodes
WHEN formatting error message
THEN message SHALL say "LLM generated empty mindmap"
AND message SHALL suggest PDF may not have extractable content
AND message SHALL suggest trying different PDF or model

---

### Requirement: Error Message Structure

The system SHALL follow consistent structure for all error messages.

#### Scenario: Error message template

GIVEN any error occurs
WHEN formatting error message
THEN message SHALL follow structure:
  1. ❌ Error type (one line summary)
  2. Detailed explanation (1-2 sentences)
  3. Fix suggestions (bulleted list)
  4. Diagnostic info (IDs, codes, etc.)

#### Scenario: Error message tone

GIVEN formatting error message
WHEN choosing language
THEN tone SHALL be helpful and professional
AND tone SHALL avoid technical jargon where possible
AND tone SHALL provide actionable next steps
AND tone SHALL NOT blame user for error

#### Scenario: Error message length

GIVEN formatting error message
WHEN determining length
THEN message SHALL be concise (< 200 words)
AND message SHALL prioritize most relevant information
AND message SHALL not include full stack traces
AND technical details SHALL be in logs, not console

---

### Requirement: Diagnostic Information Inclusion

The system SHALL include diagnostic information for troubleshooting.

#### Scenario: Include task/batch IDs

GIVEN error occurred during MinerU operation
WHEN formatting error message
THEN message SHALL include task_id if available
AND message SHALL include batch_id if available
AND IDs SHALL be clearly labeled "Task ID:" / "Batch ID:"
AND message SHALL note IDs are useful for support

#### Scenario: Include timestamp

GIVEN any error message
WHEN formatting message
THEN message SHALL include ISO 8601 timestamp
AND timestamp SHALL use UTC timezone
AND timestamp SHALL help correlate with logs

#### Scenario: Include model configuration

GIVEN error occurred during LLM operation
WHEN formatting error message
THEN message SHALL include model name used
AND message SHALL include LLM base URL (masked)
AND message SHALL include approximate token count if relevant

#### Scenario: Mask sensitive information

GIVEN error message includes credentials
WHEN formatting message
THEN API keys SHALL show only last 4 characters
AND tokens SHALL show only last 4 characters
AND URLs SHALL show only domain, not query params
AND full sensitive values SHALL only appear in logs

---

### Requirement: Error Code Mapping

The system SHALL map technical error codes to friendly messages.

#### Scenario: HTTP status code mapping

GIVEN HTTP error with status code
WHEN formatting error message
THEN system SHALL map common codes to friendly names:
  - 400 → "Bad request"
  - 401 → "Authentication failed"
  - 403 → "Access forbidden" or "Quota exceeded"
  - 404 → "Resource not found"
  - 429 → "Rate limit exceeded"
  - 500 → "Server error"
  - 503 → "Service unavailable"

#### Scenario: MinerU error code mapping

GIVEN MinerU API returns error code
WHEN formatting error message
THEN system SHALL map codes to friendly messages:
  - A0202 → "Invalid API token"
  - -60005 → "File size exceeds limit"
  - -60010 → "PDF parsing failed"
  - -60011 → "Unsupported PDF format"

#### Scenario: Unknown error code handling

GIVEN error has unknown/unmapped code
WHEN formatting error message
THEN message SHALL include raw error code
AND message SHALL provide generic guidance
AND message SHALL suggest checking logs for details
AND message SHALL include link to documentation if available

---

### Requirement: Contextual Help Links

The system SHALL provide relevant documentation links in error messages.

#### Scenario: Include documentation links

GIVEN error message formatted
WHEN error type has relevant documentation
THEN message SHALL include "See: <URL>" link
AND link SHALL point to specific documentation section
AND link SHALL be clickable in modern terminals

#### Scenario: Link relevance

GIVEN choosing documentation link
WHEN selecting URL
THEN link SHALL be directly relevant to error
AND link SHALL NOT be generic homepage
AND link SHALL be stable URL (not likely to change)

#### Scenario: Examples of contextual links

GIVEN specific error types
WHEN formatting messages
THEN links SHALL include:
  - Auth errors → Token setup documentation
  - Quota errors → Pricing/limits page
  - Configuration errors → Configuration guide
  - API errors → API status page

