# Capability: Logging Infrastructure

## Overview

Establish standardized logging configuration for consistent debugging and monitoring across all modules.

## ADDED Requirements

### Requirement: Configure logging format
**ID**: `log-format-standard`

The system SHALL use a standardized logging format across all modules.

#### Scenario: Standard log message format
**Given** any module uses logging
**When** log message is emitted
**Then** it SHALL follow format:
```
%(asctime)s [%(levelname)s] %(name)s - %(message)s
```

**Example output**:
```
2024-01-15 10:30:45,123 [INFO] paperreader.services.mineru - Task created: xyz-789
2024-01-15 10:30:50,456 [WARNING] paperreader.pipelines.mindmap - Retry attempt 1/3
```

**Implementation Notes**:
- `asctime`: Timestamp with milliseconds
- `levelname`: DEBUG, INFO, WARNING, ERROR, CRITICAL
- `name`: Module path (e.g., `paperreader.services.mineru`)
- `message`: Actual log content

### Requirement: Provide logging setup function
**ID**: `log-setup-function`

The system SHALL provide centralized logging initialization.

#### Scenario: Initialize logging on application startup
**Given** application needs logging
**When** calling setup function
**Then** it SHALL configure:
- Log format (standardized format)
- Log level (default INFO, configurable)
- Output destination (console/stderr)

**Implementation Notes**:
```python
# paperreader/utils/logging_config.py
import logging

def setup_logging(level: str = "INFO") -> None:
    """Initialize logging with standard format.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        force=True  # Override any existing config
    )
```

#### Scenario: Configure log level from environment
**Given** environment variable `LOG_LEVEL=DEBUG`
**When** application starts
**Then** it SHALL set logging to DEBUG level

**Implementation Notes**:
- Add `log_level: str = "INFO"` to Settings
- Pass to `setup_logging(settings.log_level)`

### Requirement: Use module-level loggers
**ID**: `log-module-loggers`

The system SHALL use module-specific loggers for proper attribution.

#### Scenario: Create logger in each module
**Given** any Python module in the project
**When** module needs logging
**Then** it SHALL create logger:
```python
import logging

logger = logging.getLogger(__name__)

# Usage
logger.info("Processing PDF")
logger.warning("Retry attempt %d", attempt)
logger.error("Failed to parse: %s", error)
```

**Implementation Notes**:
- Always use `__name__` for logger name
- Creates hierarchical logger: `paperreader.services.mineru`
- Allows filtering by module or package

#### Scenario: Avoid root logger
**Given** module uses logging
**When** importing logging module
**Then** it SHALL NOT use:
```python
# WRONG - uses root logger
import logging
logging.info("message")  # BAD

# RIGHT - uses module logger
logger = logging.getLogger(__name__)
logger.info("message")  # GOOD
```

### Requirement: Log at appropriate levels
**ID**: `log-level-usage`

The system SHALL use log levels consistently according to severity.

#### Scenario: DEBUG level for detailed information
**Given** need for detailed debugging information
**When** logging implementation details
**Then** use `logger.debug()` for:
- HTTP request/response details
- Function entry/exit with parameters
- Loop iterations and intermediate values

**Examples**:
```python
logger.debug("Polling task %s, attempt %d", task_id, attempt)
logger.debug("Received response: %s", response.json())
```

#### Scenario: INFO level for normal operations
**Given** normal application flow
**When** logging significant events
**Then** use `logger.info()` for:
- Task creation/completion
- File downloads
- Configuration loading
- Major workflow steps

**Examples**:
```python
logger.info("Task created: %s", task_id)
logger.info("Downloaded result ZIP to %s", zip_path)
```

#### Scenario: WARNING level for recoverable issues
**Given** unexpected but recoverable situation
**When** logging potential problems
**Then** use `logger.warning()` for:
- Retry attempts
- Deprecated features
- Missing optional configuration
- Approaching limits

**Examples**:
```python
logger.warning("Retry attempt %d/%d after error", attempt, max_retries)
logger.warning("Approaching daily quota: %d pages remaining", remaining)
```

#### Scenario: ERROR level for failures
**Given** operation failed
**When** logging errors
**Then** use `logger.error()` for:
- Unrecoverable errors
- API failures after retries
- Invalid configuration
- Exceptions (with traceback)

**Examples**:
```python
logger.error("Failed to create task: %s", error, exc_info=True)
logger.error("Invalid MINERU_TOKEN: %s", token_error)
```

### Requirement: Support structured logging context
**ID**: `log-structured-context`

The system SHALL support adding context to log messages.

#### Scenario: Log with exception traceback
**Given** exception occurs
**When** logging error
**Then** include traceback:
```python
try:
    result = parse_pdf(url)
except MinerUError as e:
    logger.error("Parse failed: %s", e, exc_info=True)
```

**Implementation Notes**:
- `exc_info=True` includes full traceback
- Use for unexpected exceptions, not expected errors

#### Scenario: Log with request context
**Given** HTTP request made
**When** logging request details
**Then** include relevant context:
```python
logger.info(
    "Task created: task_id=%s, trace_id=%s, url=%s",
    task_id, trace_id, url
)
```

**Implementation Notes**:
- Use f-strings or % formatting (not str.format)
- Include identifiers for correlation (task_id, trace_id)

### Requirement: Initialize logging on startup
**ID**: `log-startup-init`

The system SHALL initialize logging before any operations.

#### Scenario: Call setup_logging in main entry point
**Given** application starts
**When** `demo.py` or main module runs
**Then** it SHALL call `setup_logging()` before other operations:
```python
from paperreader.utils.logging_config import setup_logging
from paperreader.config import settings

def main():
    setup_logging(settings.log_level)
    logger = logging.getLogger(__name__)
    logger.info("Application started")
    # ... rest of application
```

## Related Capabilities

- **configuration-system**: Uses `settings.log_level` for configuration
- **dependency-management**: Uses stdlib logging (no external deps)
- **project-structure**: Logging module in utils package
