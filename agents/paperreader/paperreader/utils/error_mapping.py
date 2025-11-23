"""Error mapping and troubleshooting for user-friendly error messages."""
import logging
from typing import Any

logger = logging.getLogger(__name__)


# Documentation URLs (Task 6: Contextual help links)
DOCS_BASE_URL = "https://github.com/your-org/paperreader"  # TODO: Update with actual URL
DOCS_URLS = {
    "configuration": f"{DOCS_BASE_URL}/blob/main/README.md#configuration",
    "installation": f"{DOCS_BASE_URL}/blob/main/README.md#installation",
    "troubleshooting": f"{DOCS_BASE_URL}/blob/main/docs/troubleshooting.md",
    "mineru_setup": f"{DOCS_BASE_URL}/blob/main/docs/mineru_setup.md",
    "llm_providers": f"{DOCS_BASE_URL}/blob/main/docs/llm_providers.md",
    "output_format": f"{DOCS_BASE_URL}/blob/main/docs/output_format.md",
    "api_limits": f"{DOCS_BASE_URL}/blob/main/docs/api_limits.md",
    "issues": f"{DOCS_BASE_URL}/issues",
}

# External service URLs
EXTERNAL_URLS = {
    "mineru_dashboard": "https://mineru.net/dashboard",
    "mineru_settings": "https://mineru.net/settings",
    "mineru_status": "https://status.mineru.net",
}


# MinerU API Error Codes (from mineru_api.md)
MINERU_ERROR_MESSAGES = {
    "MinerUAuthError": {
        "message": "MinerU authentication failed",
        "troubleshooting": [
            "Check your MINERU_TOKEN in .env file",
            f"Verify token is active at {EXTERNAL_URLS['mineru_settings']}",
            "Ensure token has not expired",
            "Try generating a new API token",
            f"See setup guide: {DOCS_URLS['mineru_setup']}",
        ],
    },
    "MinerUQuotaExceeded": {
        "message": "MinerU quota exceeded",
        "troubleshooting": [
            f"Check daily quota at {EXTERNAL_URLS['mineru_dashboard']}",
            "High-priority quota: 2000 pages/day",
            "Wait until quota resets at midnight UTC",
            "Consider upgrading account tier",
            f"See API limits: {DOCS_URLS['api_limits']}",
        ],
    },
    "MinerUFileTooLarge": {
        "message": "PDF file exceeds size limit",
        "troubleshooting": [
            "File size limit: 200MB per file",
            "Page limit: 600 pages per file",
            "Try compressing PDF or splitting into smaller files",
            "Use --dry-run to check file limits before processing",
            f"See API limits: {DOCS_URLS['api_limits']}",
        ],
    },
    "MinerUTaskTimeout": {
        "message": "MinerU processing timed out",
        "troubleshooting": [
            "Default timeout: 600 seconds (10 minutes)",
            "Large PDFs may exceed timeout limit",
            "Try processing smaller sections separately",
            f"Check MinerU service status at {EXTERNAL_URLS['mineru_status']}",
            f"See troubleshooting: {DOCS_URLS['troubleshooting']}",
        ],
    },
    "MinerUTaskFailed": {
        "message": "MinerU processing failed",
        "troubleshooting": [
            "PDF may be corrupted or password-protected",
            "Verify PDF opens correctly in PDF viewer",
            "Try re-downloading PDF from source",
            f"Check MinerU status: {EXTERNAL_URLS['mineru_status']}",
            f"See troubleshooting: {DOCS_URLS['troubleshooting']}",
        ],
    },
    "MinerUNetworkError": {
        "message": "Network connection to MinerU API failed",
        "troubleshooting": [
            "Check internet connection",
            "Verify firewall is not blocking API requests",
            "Try again in a few minutes",
            f"Check MinerU service status at {EXTERNAL_URLS['mineru_status']}",
            f"See troubleshooting: {DOCS_URLS['troubleshooting']}",
        ],
    },
}


# LLM API Error Codes
LLM_ERROR_MESSAGES = {
    "LLMAuthError": {
        "message": "LLM API authentication failed",
        "troubleshooting": [
            "Check your LLM_API_KEY in .env file",
            "Verify API key is valid for your provider",
            "Check API key has not expired",
            "Try using --llm-api-key to provide key directly",
            f"See LLM provider guide: {DOCS_URLS['llm_providers']}",
        ],
    },
    "LLMQuotaExceeded": {
        "message": "LLM API quota or rate limit exceeded",
        "troubleshooting": [
            "Check API usage dashboard at your provider",
            "Wait a few minutes and try again",
            "Consider upgrading API tier",
            "Try using a different model with --model flag",
            f"See troubleshooting: {DOCS_URLS['troubleshooting']}",
        ],
    },
    "LLMTimeout": {
        "message": "LLM API request timed out",
        "troubleshooting": [
            "Default timeout: 120 seconds",
            "Large PDFs may take longer to process",
            "Try again in a few minutes",
            "Check LLM provider status page",
            f"See troubleshooting: {DOCS_URLS['troubleshooting']}",
        ],
    },
    "LLMNetworkError": {
        "message": "Network connection to LLM API failed",
        "troubleshooting": [
            "Check internet connection",
            "Verify LLM_BASE_URL is correct in .env",
            "Try using --llm-base-url to override base URL",
            "Check firewall is not blocking API requests",
            f"See configuration: {DOCS_URLS['configuration']}",
        ],
    },
    "LLMInvalidResponse": {
        "message": "LLM returned invalid or malformed response",
        "troubleshooting": [
            "Model may not support required output format",
            "Try using a more capable model with --model flag",
            "Check --verbose logs for raw response",
            f"Report issue at {DOCS_URLS['issues']}",
            f"See troubleshooting: {DOCS_URLS['troubleshooting']}",
        ],
    },
}


# Validation Error Messages
VALIDATION_ERROR_MESSAGES = {
    "MermaidSyntaxError": {
        "message": "Generated mindmap has invalid Mermaid syntax",
        "troubleshooting": [
            "LLM may have generated malformed Mermaid code",
            "Try running again (LLM output is non-deterministic)",
            "Try using a more capable model with --model flag",
            "Check --verbose logs for raw Mermaid output",
            f"See output format: {DOCS_URLS['output_format']}",
        ],
    },
    "SourceIDMissing": {
        "message": "Mindmap nodes missing required source references",
        "troubleshooting": [
            "LLM failed to include [Px.By] markers in output",
            "Try running again with different LLM seed",
            "Try using a more capable model with --model flag",
            "Check --verbose logs to see which nodes are missing sources",
            f"See troubleshooting: {DOCS_URLS['troubleshooting']}",
        ],
    },
    "JSONStructureInvalid": {
        "message": "Mindmap JSON structure is invalid",
        "troubleshooting": [
            "Check validation_report.json for specific errors",
            "Mindmap must have label, sourceId, and children fields",
            "All sourceId values must be non-empty strings",
            "Children must be valid array of node objects",
            f"See output format: {DOCS_URLS['output_format']}",
        ],
    },
}


# Configuration Error Messages
CONFIG_ERROR_MESSAGES = {
    "MissingAPIToken": {
        "message": "Required API token not configured",
        "troubleshooting": [
            "Copy .env.example to .env",
            f"Set MINERU_TOKEN from {EXTERNAL_URLS['mineru_settings']}",
            "Set LLM_API_KEY from your LLM provider",
            "Run 'python demo.py --validate' to check configuration",
            f"See installation guide: {DOCS_URLS['installation']}",
        ],
    },
    "InvalidConfiguration": {
        "message": "Configuration validation failed",
        "troubleshooting": [
            "Check .env file exists and has correct format",
            "Verify all required variables are set",
            "Run 'python demo.py --validate' to check configuration",
            "See .env.example for template",
            f"See configuration guide: {DOCS_URLS['configuration']}",
        ],
    },
}


# File System Error Messages
FILESYSTEM_ERROR_MESSAGES = {
    "FileNotFound": {
        "message": "PDF file not found",
        "troubleshooting": [
            "Verify file path is correct",
            "Check file has not been moved or deleted",
            "Use absolute path or path relative to current directory",
            "Use --dry-run to validate file before processing",
            f"See troubleshooting: {DOCS_URLS['troubleshooting']}",
        ],
    },
    "FileNotReadable": {
        "message": "PDF file exists but cannot be read",
        "troubleshooting": [
            "Check file permissions (chmod +r)",
            "Verify file is not locked by another process",
            "Try opening file in PDF viewer to verify it's valid",
            "File may be corrupted - try re-downloading",
            f"See troubleshooting: {DOCS_URLS['troubleshooting']}",
        ],
    },
    "DirectoryNotWritable": {
        "message": "Output directory is not writable",
        "troubleshooting": [
            "Check directory permissions (chmod 755)",
            "Verify parent directories exist",
            "Try using --output-dir with different location",
            "Check available disk space",
            f"See troubleshooting: {DOCS_URLS['troubleshooting']}",
        ],
    },
}


def map_error_to_message(
    error: Exception | dict[str, Any],
    default_message: str | None = None,
) -> tuple[str, list[str]]:
    """Map error to user-friendly message and troubleshooting steps.

    Args:
        error: Exception object or validation_report dict
        default_message: Optional default message if no mapping found

    Returns:
        Tuple of (error_message, troubleshooting_steps)

    Example:
        >>> error = MinerUAuthError("Invalid token")
        >>> message, steps = map_error_to_message(error)
        >>> print(message)
        MinerU authentication failed
        >>> print(steps[0])
        Check your MINERU_TOKEN in .env file
    """
    # Handle validation_report dict
    if isinstance(error, dict):
        error_type = error.get("error_type", "UnknownError")
    else:
        error_type = type(error).__name__

    # Search all error message dictionaries
    all_error_dicts = [
        MINERU_ERROR_MESSAGES,
        LLM_ERROR_MESSAGES,
        VALIDATION_ERROR_MESSAGES,
        CONFIG_ERROR_MESSAGES,
        FILESYSTEM_ERROR_MESSAGES,
    ]

    for error_dict in all_error_dicts:
        if error_type in error_dict:
            mapping = error_dict[error_type]
            return mapping["message"], mapping["troubleshooting"]

    # No mapping found - use default or generic message
    if default_message:
        message = default_message
    else:
        message = f"{error_type}: {str(error)}"

    generic_troubleshooting = [
        "Check logs with --verbose flag for detailed error information",
        "Verify all configuration in .env file",
        "Try running with --dry-run to validate inputs",
        f"See troubleshooting guide: {DOCS_URLS['troubleshooting']}",
        f"Report issue at {DOCS_URLS['issues']}",
    ]

    logger.warning("No error mapping found for: %s", error_type)
    return message, generic_troubleshooting


def get_diagnostic_info(
    validation_report: dict[str, Any] | None,
    state_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract diagnostic information from validation report and state.

    Args:
        validation_report: Validation report dict from MindmapState
        state_data: Optional additional state data (task_id, batch_id, etc.)

    Returns:
        Dict of diagnostic information for error display

    Example:
        >>> report = {"error_type": "MinerUAuthError", "timestamp": "2025-11-06T10:30:45Z"}
        >>> state = {"task_id": "abc123", "batch_id": "xyz789"}
        >>> info = get_diagnostic_info(report, state)
        >>> info["task_id"]
        'abc123'
    """
    diagnostic = {}

    if validation_report:
        if "task_id" in validation_report:
            diagnostic["task_id"] = validation_report["task_id"]
        if "batch_id" in validation_report:
            diagnostic["batch_id"] = validation_report["batch_id"]
        if "timestamp" in validation_report:
            diagnostic["timestamp"] = validation_report["timestamp"]
        if "step_failed" in validation_report:
            diagnostic["step_failed"] = validation_report["step_failed"]
        if "retry_count" in validation_report:
            diagnostic["retry_count"] = validation_report["retry_count"]

    if state_data:
        # Merge additional state data
        diagnostic.update(state_data)

    return diagnostic


def format_validation_error(validation_report: dict[str, Any]) -> str:
    """Format validation error for logging and display.

    Args:
        validation_report: Validation report dict from MindmapState

    Returns:
        Formatted error message string

    Example:
        >>> report = {"error_type": "MinerUAuthError", "message": "Invalid token"}
        >>> print(format_validation_error(report))
        MinerUAuthError: Invalid token
    """
    error_type = validation_report.get("error_type", "UnknownError")
    message = validation_report.get("message", "No error message")

    return f"{error_type}: {message}"
