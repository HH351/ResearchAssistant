# Capability: Project Structure

## Overview

Establish proper Python package structure with necessary directories, __init__.py files, and version control configuration.

## ADDED Requirements

### Requirement: Create package structure
**ID**: `struct-package-layout`

The system SHALL organize code as a proper Python package.

#### Scenario: Top-level package directory
**Given** project root exists
**When** creating package structure
**Then** it SHALL create:
```
paperreader/
├── __init__.py          # Package marker
├── config.py            # Configuration
├── demo.py              # CLI entry point (or in root)
├── agents/
│   └── __init__.py
├── pipelines/
│   └── __init__.py
├── services/
│   └── __init__.py
├── parsers/
│   └── __init__.py
└── utils/
    ├── __init__.py
    └── logging_config.py
```

**Implementation Notes**:
- Each directory with Python code needs `__init__.py`
- Enables imports like `from paperreader.config import settings`

#### Scenario: Package initialization file
**Given** `paperreader/__init__.py` exists
**When** defining package metadata
**Then** it SHALL include:
```python
"""PaperReader: Academic paper reading and analysis."""

__version__ = "0.1.0"
```

**Implementation Notes**:
- Keep `__init__.py` minimal for Phase 0
- May import key classes in future phases

### Requirement: Create data directories
**ID**: `struct-data-directories`

The system SHALL create necessary directories for runtime data.

#### Scenario: Download and upload directories
**Given** application needs to store files
**When** initializing environment
**Then** it SHALL create:
- `data/downloads/` - For MinerU result ZIPs and extracted files
- `data/uploads/` - For temporary file staging before upload

**And** set appropriate permissions (read/write for owner)

**Implementation Notes**:
```python
from pathlib import Path

def ensure_directories():
    """Create necessary directories if they don't exist."""
    Path("data/downloads").mkdir(parents=True, exist_ok=True)
    Path("data/uploads").mkdir(parents=True, exist_ok=True)
```

#### Scenario: Call directory creation on startup
**Given** application starts
**When** configuration initializes
**Then** it SHALL ensure data directories exist

**Implementation Notes**:
- Call in `main()` or Settings initialization
- Handle permission errors gracefully with clear message

### Requirement: Configure version control exclusions
**ID**: `struct-gitignore`

The system SHALL exclude sensitive and generated files from version control.

#### Scenario: Core gitignore entries
**Given** git repository exists
**When** creating/updating `.gitignore`
**Then** it SHALL include:
```
# Environment and secrets
.env
.env.local
*.env.backup

# Python artifacts
__pycache__/
*.py[cod]
*$py.class
*.so
.Python

# Virtual environments
.venv/
venv/
ENV/
env/

# IDE
.vscode/
.idea/
*.swp
*.swo

# Testing
.pytest_cache/
.coverage
htmlcov/
*.cover

# Data directories
data/downloads/
data/uploads/
artifacts/

# Distribution
build/
dist/
*.egg-info/
```

**Implementation Notes**:
- Commit `.env.example`, never `.env`
- Exclude all data directories to prevent large file commits

### Requirement: Implement minimal CLI entry point
**ID**: `struct-cli-entry`

The system SHALL provide a runnable entry point for validation.

#### Scenario: Create demo.py with help command
**Given** user wants to verify installation
**When** running `python demo.py --help`
**Then** it SHALL display usage information:
```
usage: demo.py [-h] [--version]

PaperReader: Academic paper analysis with traceable mindmaps

options:
  -h, --help     show this help message and exit
  --version      show program's version number and exit
```

**Implementation Notes**:
```python
#!/usr/bin/env python3
"""PaperReader CLI demo."""
import argparse
import logging

from paperreader.config import settings
from paperreader.utils.logging_config import setup_logging

logger = logging.getLogger(__name__)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="PaperReader: Academic paper analysis"
    )
    parser.add_argument("--version", action="version", version="0.1.0")
    args = parser.parse_args()

    setup_logging(settings.log_level)
    logger.info("PaperReader initialized successfully")
    logger.info("Configuration loaded from environment")
    print("✓ Setup complete. Configuration and logging working.")


if __name__ == "__main__":
    main()
```

#### Scenario: Validate configuration on startup
**Given** demo.py runs
**When** loading configuration
**Then** it SHALL:
- Load settings from environment
- Initialize logging
- Print success message
- Exit with code 0

**And** if configuration invalid, exit with clear error

### Requirement: Support package installation
**ID**: `struct-installable-package`

The system SHALL be installable as a Python package.

#### Scenario: Import after installation
**Given** user ran `pip install -e .`
**When** importing in Python
**Then** imports SHALL work:
```python
from paperreader.config import settings
from paperreader.utils.logging_config import setup_logging
import paperreader
```

**Implementation Notes**:
- Requires proper package structure with `__init__.py` files
- pyproject.toml must specify package discovery

### Requirement: Document project structure
**ID**: `struct-documentation`

The system SHALL document the project organization.

#### Scenario: Explain directory structure
**Given** new developer joins project
**When** reading documentation
**Then** it SHALL explain:
- `agents/` - Agent implementations (future)
- `pipelines/` - LangGraph workflows (future)
- `services/` - External service wrappers (future)
- `parsers/` - Data structures and format conversion (future)
- `utils/` - Shared utilities (logging, helpers)
- `config.py` - Centralized configuration
- `demo.py` - CLI entry point
- `tests/` - Test suite
- `doc/` - Documentation

**Implementation Notes**:
- Add to README.md or CONTRIBUTING.md
- Update as structure evolves in later phases

## Related Capabilities

- **dependency-management**: Package structure enables pip installation
- **configuration-system**: Config module in package root
- **logging-infrastructure**: Logging module in utils package
