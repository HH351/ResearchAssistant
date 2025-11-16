# Capability: Dependency Management

## Overview

Establish Python package configuration with versioned dependencies installable via standard pip tooling.

## ADDED Requirements

### Requirement: Define project metadata
**ID**: `dep-project-metadata`

The system SHALL define project metadata in `pyproject.toml` following PEP 621 standards.

#### Scenario: Basic project information
**Given** a new Python project
**When** creating `pyproject.toml`
**Then** it SHALL include:
- `name = "paperreader"`
- `version = "0.1.0"`
- `description = "Academic paper reading and analysis with traceable mindmaps"`
- `requires-python = ">=3.10"`
- `authors` with name and email

**Implementation Notes**:
- Follow PEP 621 format for modern Python packaging
- Version follows semantic versioning (MAJOR.MINOR.PATCH)

### Requirement: Specify core dependencies
**ID**: `dep-core-dependencies`

The system SHALL declare all required runtime dependencies with version constraints.

#### Scenario: Core dependencies for PDF to mindmap workflow
**Given** the project requires external libraries
**When** defining dependencies in `pyproject.toml`
**Then** `dependencies` array SHALL include:
- `langgraph >= 0.2.0` - State-based workflow orchestration
- `pydantic >= 2.0.0` - Configuration and data validation
- `pydantic-settings >= 2.0.0` - Environment variable loading
- `httpx >= 0.27.0` - Async HTTP client (for future use)
- `requests >= 2.31.0` - Synchronous HTTP client
- `python-dotenv >= 1.0.0` - .env file loading
- `dataclasses-json >= 0.6.0` - Dataclass serialization

**Implementation Notes**:
- Use minimum version constraints (`>=`) for flexibility
- Pin major versions to avoid breaking changes
- Include comments for non-obvious dependencies

#### Scenario: Development dependencies
**Given** the project needs testing and code quality tools
**When** defining dev dependencies
**Then** `project.optional-dependencies.dev` SHALL include:
- `pytest >= 8.0.0` - Testing framework
- `pytest-cov >= 4.1.0` - Coverage reporting
- `ruff >= 0.3.0` - Fast linter (optional)
- `black >= 24.0.0` - Code formatter (optional)
- `mypy >= 1.8.0` - Type checker (optional)
- `responses >= 0.25.0` - HTTP mocking for tests

**Implementation Notes**:
- Separate dev dependencies for optional installation
- Install via `pip install -e ".[dev]"`

### Requirement: Enable editable installation
**ID**: `dep-editable-install`

The system SHALL support editable installation for development workflow.

#### Scenario: Install in development mode
**Given** developer has cloned the repository
**When** running `pip install -e .` from project root
**Then** installation SHALL:
- Install all dependencies from `pyproject.toml`
- Make `paperreader` package importable
- Allow code changes without reinstallation

**Implementation Notes**:
- Requires `[build-system]` section in pyproject.toml
- Use `setuptools` as build backend (simple, widely supported)

#### Scenario: Install with development dependencies
**Given** developer wants testing and linting tools
**When** running `pip install -e ".[dev]"`
**Then** installation SHALL include both runtime and dev dependencies

### Requirement: Configure build system
**ID**: `dep-build-system`

The system SHALL configure build backend for package installation.

#### Scenario: Specify build backend
**Given** pyproject.toml defines project
**When** pip processes the file
**Then** `[build-system]` section SHALL specify:
```toml
[build-system]
requires = ["setuptools>=68.0", "wheel"]
build-backend = "setuptools.build_meta"
```

**Implementation Notes**:
- Setuptools is most compatible with pip workflows
- Modern setuptools supports PEP 621 pyproject.toml

### Requirement: Document installation process
**ID**: `dep-installation-docs`

The system SHALL provide clear installation instructions.

#### Scenario: Document prerequisite and installation steps
**Given** a new developer joins the project
**When** reading setup instructions
**Then** documentation SHALL include:
1. Python 3.10+ prerequisite
2. Clone repository command
3. Create virtual environment (optional but recommended)
4. Run `pip install -e .` or `pip install -e ".[dev]"`
5. Verify installation with `python -m paperreader.demo --help`

**Implementation Notes**:
- Add to README.md or doc/setup.md
- Include troubleshooting for common issues

## Related Capabilities

- **configuration-system**: Uses pydantic-settings from dependencies
- **logging-infrastructure**: No external logging dependencies (uses stdlib)
- **project-structure**: Defines package structure for imports
