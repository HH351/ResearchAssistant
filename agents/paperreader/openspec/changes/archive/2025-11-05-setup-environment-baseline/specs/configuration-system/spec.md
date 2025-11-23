# Capability: Configuration System

## Overview

Provide centralized configuration management with environment variable loading, secure credential handling, and runtime settings.

## ADDED Requirements

### Requirement: Define settings schema
**ID**: `config-settings-schema`

The system SHALL define a typed configuration schema using Pydantic.

#### Scenario: Core configuration fields
**Given** the application needs runtime configuration
**When** defining Settings class in `config.py`
**Then** it SHALL include fields:
- `mineru_token: str` - MinerU API authentication token
- `llm_api_key: str` - LLM provider API key
- `llm_base_url: str` - LLM API base URL (default: OpenRouter)
- `llm_model: str` - Model name (default: "gpt-4o-mini")
- `request_timeout: int` - HTTP request timeout in seconds (default: 30)
- `poll_max_retry: int` - Maximum polling attempts (default: 40)
- `download_dir: str` - Result download directory (default: "data/downloads")
- `upload_temp_dir: str` - Temporary upload directory (default: "data/uploads")

**Implementation Notes**:
```python
from pydantic import Field
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    mineru_token: str = Field(default="", description="MinerU API token")
    llm_api_key: str = Field(default="", description="LLM provider API key")
    # ... other fields
```

#### Scenario: Optional and required fields
**Given** some settings are required, others have defaults
**When** loading configuration
**Then**:
- Required fields: `mineru_token`, `llm_api_key` (raise error if missing)
- Optional fields: All others have sensible defaults

**Implementation Notes**:
- Use empty string as default for secrets to detect missing config
- Validate non-empty in application startup, not in Settings itself

### Requirement: Load from environment variables
**ID**: `config-env-variables`

The system SHALL load configuration from environment variables.

#### Scenario: Environment variable naming convention
**Given** Settings class defines `mineru_token` field
**When** loading from environment
**Then** it SHALL read from `MINERU_TOKEN` environment variable

**And** convert field name to uppercase with underscores

**Implementation Notes**:
- Pydantic Settings automatically handles this mapping
- No custom code needed for basic env var loading

#### Scenario: Load from .env file
**Given** `.env` file exists in project root
**When** Settings initializes
**Then** it SHALL:
- Load variables from `.env` file
- Override with actual environment variables if set
- Follow precedence: environment > .env > defaults

**Implementation Notes**:
```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )
```

### Requirement: Provide configuration template
**ID**: `config-env-template`

The system SHALL provide `.env.example` template for developer setup.

#### Scenario: Template includes all required variables
**Given** new developer cloning repository
**When** reviewing `.env.example`
**Then** it SHALL include:
```ini
# MinerU API Configuration
MINERU_TOKEN=your-mineru-api-token-here

# LLM Provider Configuration
LLM_API_KEY=your-llm-api-key-here
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=gpt-4o-mini

# Directory Configuration
UPLOAD_TEMP_DIR=data/uploads
DOWNLOAD_DIR=data/downloads
```

**And** include comments explaining each variable

**Implementation Notes**:
- Never commit actual `.env` file
- Template uses placeholder values clearly marked as needing replacement

### Requirement: Secure credential handling
**ID**: `config-credentials-security`

The system SHALL handle credentials securely without exposing them in version control.

#### Scenario: Exclude sensitive files from git
**Given** project uses `.env` for credentials
**When** configuring version control
**Then** `.gitignore` SHALL include:
```
.env
*.env.local
data/downloads/
data/uploads/
__pycache__/
*.pyc
.pytest_cache/
```

**Implementation Notes**:
- Always commit `.env.example`, never `.env`
- Include data directories to avoid committing downloaded files

#### Scenario: Mask credentials in logs
**Given** logging includes configuration information
**When** logging Settings object
**Then** it SHALL mask sensitive fields (tokens, API keys)

**Implementation Notes**:
- Custom `__repr__` or logging filter to mask secrets
- Show only last 4 characters: `MINERU_TOKEN=***xyz`

### Requirement: Validate configuration on startup
**ID**: `config-validation-startup`

The system SHALL validate critical configuration before running tasks.

#### Scenario: Detect missing required configuration
**Given** application starts without `MINERU_TOKEN`
**When** attempting to use MinerU client
**Then** it SHALL:
- Raise clear error: "MINERU_TOKEN not configured"
- Provide guidance: "Set MINERU_TOKEN environment variable or add to .env"
- Exit gracefully without cryptic errors

**Implementation Notes**:
- Validate in application entry point, not during Settings instantiation
- Allow Settings to load with empty strings for help/version commands

#### Scenario: Validate directory paths
**Given** configuration specifies `download_dir` and `upload_temp_dir`
**When** application starts
**Then** it SHALL:
- Create directories if they don't exist
- Verify write permissions
- Raise error if unable to create or write

### Requirement: Provide singleton configuration instance
**ID**: `config-singleton`

The system SHALL provide global access to configuration via singleton pattern.

#### Scenario: Access configuration from any module
**Given** multiple modules need configuration
**When** importing from `config.py`
**Then** they SHALL access shared instance:
```python
from paperreader.config import settings

# Use in any module
token = settings.mineru_token
```

**Implementation Notes**:
- Instantiate Settings at module level: `settings = Settings()`
- Lazy loading not needed for simple CLI application

## Related Capabilities

- **dependency-management**: Requires pydantic-settings package
- **logging-infrastructure**: Uses config for log level
- **project-structure**: Config loaded from package root
