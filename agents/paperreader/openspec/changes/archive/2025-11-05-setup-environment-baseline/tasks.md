# Tasks: Setup Environment Baseline (Phase 0)

## Task Overview

This document outlines implementation tasks for Phase 0: Environment and Configuration Baseline. Tasks establish the foundational infrastructure required for all subsequent development phases.

**Estimated Total Effort**: 2-3 hours
**Dependencies**: None (this is the foundation)

---

## 1. Create Package Structure

**Effort**: 20 minutes
**Dependencies**: None

### Actions
- [ ] Create directory structure:
  ```bash
  mkdir -p paperreader/{agents,pipelines,services,parsers,utils}
  mkdir -p data/{downloads,uploads}
  mkdir -p tests/fixtures
  ```
- [ ] Create `__init__.py` files:
  ```bash
  touch paperreader/__init__.py
  touch paperreader/{agents,pipelines,services,parsers,utils}/__init__.py
  touch tests/__init__.py
  ```
- [ ] Add version to `paperreader/__init__.py`:
  ```python
  """PaperReader: Academic paper reading and analysis."""

  __version__ = "0.1.0"
  ```

### Validation
- [ ] Directory structure matches planned layout
- [ ] All `__init__.py` files created
- [ ] Can run `ls paperreader/` and see subdirectories

---

## 2. Create pyproject.toml

**Effort**: 30 minutes
**Dependencies**: Task #1 (package structure)

### Actions
- [ ] Create `pyproject.toml` in project root:
```toml
[build-system]
requires = ["setuptools>=68.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "paperreader"
version = "0.1.0"
description = "Academic paper reading and analysis with traceable mindmaps"
readme = "README.md"
requires-python = ">=3.10"
license = {text = "MIT"}
authors = [
    {name = "Your Name", email = "your.email@example.com"}
]

dependencies = [
    "langgraph>=0.2.0",
    "pydantic>=2.0.0",
    "pydantic-settings>=2.0.0",
    "httpx>=0.27.0",
    "requests>=2.31.0",
    "python-dotenv>=1.0.0",
    "dataclasses-json>=0.6.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-cov>=4.1.0",
    "responses>=0.25.0",
    "ruff>=0.3.0",
    "black>=24.0.0",
    "mypy>=1.8.0",
]

[project.scripts]
paperreader = "paperreader.demo:main"

[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py"]
addopts = "-v --tb=short"

[tool.ruff]
line-length = 100
target-version = "py310"

[tool.black]
line-length = 100
target-version = ["py310"]
```

- [ ] Update author name and email

### Validation
- [ ] File created successfully
- [ ] Valid TOML syntax (no parse errors)
- [ ] All required sections present

---

## 3. Implement Configuration System

**Effort**: 45 minutes
**Dependencies**: Task #2 (pyproject.toml with pydantic deps)

### Actions
- [ ] Create `paperreader/config.py`:
```python
"""Configuration management for PaperReader."""
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # MinerU API Configuration
    mineru_token: str = Field(
        default="",
        description="MinerU API authentication token",
    )

    # LLM Configuration
    llm_api_key: str = Field(
        default="",
        description="LLM provider API key",
    )
    llm_base_url: str = Field(
        default="https://openrouter.ai/api/v1",
        description="LLM API base URL",
    )
    llm_model: str = Field(
        default="gpt-4o-mini",
        description="LLM model name",
    )

    # HTTP & Polling Configuration
    request_timeout: int = Field(
        default=30,
        description="HTTP request timeout in seconds",
    )
    poll_max_retry: int = Field(
        default=40,
        description="Maximum polling retry attempts",
    )

    # Directory Configuration
    download_dir: str = Field(
        default="data/downloads",
        description="Directory for downloaded results",
    )
    upload_temp_dir: str = Field(
        default="data/uploads",
        description="Temporary directory for file uploads",
    )

    # Logging Configuration
    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR)",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    def ensure_directories(self) -> None:
        """Create data directories if they don't exist."""
        Path(self.download_dir).mkdir(parents=True, exist_ok=True)
        Path(self.upload_temp_dir).mkdir(parents=True, exist_ok=True)


# Global settings instance
settings = Settings()
```

### Validation
- [ ] File created successfully
- [ ] Imports work without errors
- [ ] Can instantiate Settings: `from paperreader.config import settings`

---

## 4. Create Environment Template

**Effort**: 15 minutes
**Dependencies**: Task #3 (config.py defines fields)

### Actions
- [ ] Create `.env.example` in project root:
```ini
# MinerU API Configuration
# Obtain token from: https://mineru.net/settings
MINERU_TOKEN=your-mineru-api-token-here

# LLM Provider Configuration
# Example providers: OpenRouter, OpenAI, Anthropic
LLM_API_KEY=your-llm-api-key-here
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=gpt-4o-mini

# Directory Configuration (optional, has defaults)
DOWNLOAD_DIR=data/downloads
UPLOAD_TEMP_DIR=data/uploads

# Logging Configuration (optional)
LOG_LEVEL=INFO
```

- [ ] Add instructions to copy template:
```bash
# Copy template and edit with your credentials
cp .env.example .env
# Edit .env with your actual tokens
```

### Validation
- [ ] Template file created
- [ ] All fields from Settings included
- [ ] Comments explain how to obtain credentials
- [ ] Placeholder values clearly marked

---

## 5. Implement Logging Infrastructure

**Effort**: 20 minutes
**Dependencies**: Task #1 (package structure with utils/)

### Actions
- [ ] Create `paperreader/utils/logging_config.py`:
```python
"""Logging configuration for PaperReader."""
import logging


def setup_logging(level: str = "INFO") -> None:
    """Initialize logging with standard format.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
               Defaults to INFO.

    Example:
        >>> setup_logging("DEBUG")
        >>> logger = logging.getLogger(__name__)
        >>> logger.debug("Debug message")
    """
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        force=True,  # Override any existing configuration
    )
```

- [ ] Verify imports work:
```python
from paperreader.utils.logging_config import setup_logging
```

### Validation
- [ ] File created successfully
- [ ] Imports work without errors
- [ ] Test logging setup:
```python
setup_logging("INFO")
import logging
logger = logging.getLogger(__name__)
logger.info("Test message")
```

---

## 6. Implement CLI Entry Point

**Effort**: 30 minutes
**Dependencies**: Tasks #3, #5 (config and logging)

### Actions
- [ ] Update `demo.py` in project root (or `paperreader/demo.py`):
```python
#!/usr/bin/env python3
"""PaperReader CLI demo and validation."""
import argparse
import logging
import sys

from paperreader import __version__
from paperreader.config import settings
from paperreader.utils.logging_config import setup_logging

logger = logging.getLogger(__name__)


def validate_config() -> bool:
    """Validate critical configuration.

    Returns:
        True if configuration is valid, False otherwise.
    """
    issues = []

    if not settings.mineru_token:
        issues.append("MINERU_TOKEN not configured")

    if not settings.llm_api_key:
        issues.append("LLM_API_KEY not configured")

    if issues:
        logger.error("Configuration validation failed:")
        for issue in issues:
            logger.error("  - %s", issue)
        logger.info("Set environment variables or create .env file")
        logger.info("See .env.example for template")
        return False

    return True


def main() -> int:
    """Main entry point.

    Returns:
        Exit code (0 for success, 1 for error).
    """
    parser = argparse.ArgumentParser(
        description="PaperReader: Academic paper analysis with traceable mindmaps",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"PaperReader {__version__}",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate configuration and exit",
    )
    args = parser.parse_args()

    # Initialize logging
    setup_logging(settings.log_level)

    logger.info("PaperReader v%s", __version__)
    logger.info("Configuration loaded from environment")

    # Create data directories
    try:
        settings.ensure_directories()
        logger.info("Data directories verified")
    except Exception as e:
        logger.error("Failed to create directories: %s", e)
        return 1

    # Validate configuration if requested
    if args.validate or True:  # Always validate in Phase 0
        if not validate_config():
            return 1

        print("✓ Environment setup complete")
        print("✓ Configuration loaded successfully")
        print("✓ Logging initialized")
        print("✓ Data directories created")
        print()
        print("Configuration:")
        print(f"  MinerU Token: {'***' + settings.mineru_token[-4:] if settings.mineru_token else 'NOT SET'}")
        print(f"  LLM API Key: {'***' + settings.llm_api_key[-4:] if settings.llm_api_key else 'NOT SET'}")
        print(f"  LLM Base URL: {settings.llm_base_url}")
        print(f"  LLM Model: {settings.llm_model}")
        print(f"  Log Level: {settings.log_level}")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] Make executable: `chmod +x demo.py`

### Validation
- [ ] `python demo.py --help` shows usage
- [ ] `python demo.py --version` shows version
- [ ] `python demo.py` validates configuration
- [ ] Error messages clear when config missing

---

## 7. Update .gitignore

**Effort**: 10 minutes
**Dependencies**: None (can run in parallel)

### Actions
- [ ] Create or update `.gitignore`:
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
paperreader/  # If it's a venv, not the package

# IDE
.vscode/
.idea/
*.swp
*.swo
.DS_Store

# Testing
.pytest_cache/
.coverage
htmlcov/
*.cover
.hypothesis/

# Data directories
data/downloads/
data/uploads/
artifacts/

# Distribution
build/
dist/
*.egg-info/
.eggs/

# Documentation builds
doc/_build/
docs/_build/

# OpenSpec (optional, keep proposals)
# openspec/changes/*/artifacts/
```

### Validation
- [ ] File created/updated
- [ ] `.env` is excluded
- [ ] Data directories excluded
- [ ] Python artifacts excluded

---

## 8. Install and Test

**Effort**: 20 minutes
**Dependencies**: Tasks #1-7 (all previous tasks)

### Actions
- [ ] Install in editable mode:
```bash
pip install -e .
```

- [ ] Install with dev dependencies:
```bash
pip install -e ".[dev]"
```

- [ ] Verify installation:
```bash
python -c "import paperreader; print(paperreader.__version__)"
python -c "from paperreader.config import settings; print(settings)"
python -c "from paperreader.utils.logging_config import setup_logging"
```

- [ ] Test CLI:
```bash
python demo.py --version
python demo.py --help
python demo.py --validate  # Should fail without .env
```

- [ ] Create `.env` from template and test again:
```bash
cp .env.example .env
# Edit .env with placeholder tokens
python demo.py --validate  # Should succeed
```

### Validation
- [ ] Installation completes without errors
- [ ] All imports work
- [ ] CLI runs and shows help
- [ ] Configuration validation works
- [ ] Data directories created automatically

---

## 9. Write Basic Tests

**Effort**: 30 minutes
**Dependencies**: Task #8 (installation working)

### Actions
- [ ] Create `tests/test_config.py`:
```python
"""Tests for configuration system."""
import os
from pathlib import Path
import pytest
from paperreader.config import Settings


def test_settings_defaults():
    """Test Settings has sensible defaults."""
    settings = Settings(_env_file=None)  # Don't load .env
    assert settings.llm_base_url == "https://openrouter.ai/api/v1"
    assert settings.llm_model == "gpt-4o-mini"
    assert settings.log_level == "INFO"


def test_settings_from_env(monkeypatch):
    """Test Settings loads from environment variables."""
    monkeypatch.setenv("MINERU_TOKEN", "test-token-123")
    monkeypatch.setenv("LLM_API_KEY", "test-llm-key")

    settings = Settings(_env_file=None)
    assert settings.mineru_token == "test-token-123"
    assert settings.llm_api_key == "test-llm-key"


def test_ensure_directories(tmp_path, monkeypatch):
    """Test directory creation."""
    download_dir = tmp_path / "downloads"
    upload_dir = tmp_path / "uploads"

    monkeypatch.setattr(Settings, "download_dir", str(download_dir))
    monkeypatch.setattr(Settings, "upload_temp_dir", str(upload_dir))

    settings = Settings(_env_file=None)
    settings.download_dir = str(download_dir)
    settings.upload_temp_dir = str(upload_dir)
    settings.ensure_directories()

    assert download_dir.exists()
    assert upload_dir.exists()
```

- [ ] Create `tests/test_logging.py`:
```python
"""Tests for logging configuration."""
import logging
from paperreader.utils.logging_config import setup_logging


def test_setup_logging_default():
    """Test logging setup with default level."""
    setup_logging()
    logger = logging.getLogger("test")
    assert logger.isEnabledFor(logging.INFO)


def test_setup_logging_debug():
    """Test logging setup with DEBUG level."""
    setup_logging("DEBUG")
    logger = logging.getLogger("test")
    assert logger.isEnabledFor(logging.DEBUG)
```

- [ ] Run tests:
```bash
pytest tests/ -v
```

### Validation
- [ ] Tests written and passing
- [ ] Coverage for config and logging
- [ ] `pytest` command works

---

## 10. Documentation

**Effort**: 20 minutes
**Dependencies**: Tasks #1-9 (everything complete)

### Actions
- [ ] Create or update `README.md` with setup section:
```markdown
# PaperReader

Academic paper reading and analysis with traceable mindmaps.

## Setup

### Prerequisites
- Python 3.10 or higher
- MinerU API token ([get one here](https://mineru.net/settings))
- LLM API key (OpenRouter, OpenAI, etc.)

### Installation

1. Clone the repository:
```bash
git clone <repo-url>
cd paperreader
```

2. Create virtual environment (recommended):
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -e .          # Core dependencies
pip install -e ".[dev]"   # With dev tools
```

4. Configure environment:
```bash
cp .env.example .env
# Edit .env with your API tokens
```

5. Validate setup:
```bash
python demo.py --validate
```

### Configuration

Required environment variables:
- `MINERU_TOKEN` - MinerU API token
- `LLM_API_KEY` - LLM provider API key

Optional environment variables:
- `LLM_BASE_URL` - LLM API endpoint (default: OpenRouter)
- `LLM_MODEL` - Model name (default: gpt-4o-mini)
- `LOG_LEVEL` - Logging level (default: INFO)

See `.env.example` for full configuration template.

## Project Structure

```
paperreader/
├── agents/        # Agent implementations (future)
├── pipelines/     # LangGraph workflows (future)
├── services/      # External service wrappers (future)
├── parsers/       # Data structures (future)
├── utils/         # Shared utilities
├── config.py      # Configuration management
└── demo.py        # CLI entry point
```

## Development

Run tests:
```bash
pytest tests/ -v
pytest --cov=paperreader tests/  # With coverage
```

Code quality:
```bash
ruff check .      # Linting
black .           # Formatting
mypy paperreader/ # Type checking
```
```

- [ ] Update `doc/phases/phase0_env_setup.md` status to "Complete"

### Validation
- [ ] README includes setup instructions
- [ ] Instructions tested by following step-by-step
- [ ] Phase 0 documentation updated

---

## 11. Phase 0 Completion Checklist

**Effort**: 10 minutes
**Dependencies**: Task #10 (documentation complete)

### Actions
- [ ] Verify all acceptance criteria from phase0_env_setup.md:
  - [ ] `pip install -e .` succeeds
  - [ ] `python demo.py --help` shows usage
  - [ ] `python demo.py --validate` checks configuration
  - [ ] Settings loads from `.env`
  - [ ] Logging works with standard format
  - [ ] `.gitignore` excludes data directories
  - [ ] Tests pass: `pytest tests/`

- [ ] Commit Phase 0 changes:
```bash
git add .
git commit -m "feat: Phase 0 - Environment and configuration baseline

- Add pyproject.toml with dependencies
- Implement configuration system with Pydantic Settings
- Add logging infrastructure with standard format
- Create package structure with proper imports
- Add CLI entry point with validation
- Include .env.example template
- Add basic tests for config and logging
- Update README with setup instructions"
```

- [ ] Tag completion:
```bash
git tag phase0-complete
```

### Validation
- [ ] All Phase 0 tasks complete
- [ ] All tests passing
- [ ] Documentation updated
- [ ] Ready for Phase 1 (MinerU API client)

---

## Task Dependencies Graph

```mermaid
graph TD
    A[1. Package Structure] --> B[2. pyproject.toml]
    B --> C[3. Config System]
    C --> D[4. .env Template]
    A --> E[5. Logging]
    C --> F[6. CLI Entry Point]
    E --> F
    G[7. .gitignore] -.parallel.-> A
    F --> H[8. Install & Test]
    D --> H
    G --> H
    H --> I[9. Write Tests]
    I --> J[10. Documentation]
    J --> K[11. Completion Checklist]
```

## Parallelization Opportunities

**Can Run in Parallel**:
- Task #7 (.gitignore) can run anytime
- Task #4 (.env template) can run after #3 or alongside other tasks
- Documentation can start earlier and be updated as you go

**Must Run Sequentially**:
- Tasks #1-3 (structure → pyproject → config) - strict dependencies
- Tasks #8-11 (install → test → docs → completion) - validation chain

## Risk Mitigation

**Low-Risk Phase** (mostly file creation, no external dependencies):
- **Task #2** (pyproject.toml): TOML syntax errors
  - *Mitigation*: Validate with `python -c "import tomllib; ..."`
- **Task #8** (Installation): Dependency conflicts
  - *Mitigation*: Use fresh virtual environment, pin major versions

**Blockers**:
- None - Phase 0 has no external dependencies
- May encounter Python version issues if <3.10
  - *Mitigation*: Document requirement clearly, check early
