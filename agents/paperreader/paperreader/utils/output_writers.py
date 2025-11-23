"""Output file writers with atomic write patterns and error handling."""
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def atomic_write(file_path: Path, content: str, encoding: str = "utf-8") -> None:
    """Write file atomically using temp file + rename pattern.

    Args:
        file_path: Target file path
        content: Content to write
        encoding: File encoding (default: utf-8)

    Raises:
        OSError: If write or rename fails
        PermissionError: If insufficient permissions
    """
    temp_path = file_path.with_suffix(file_path.suffix + ".tmp")

    try:
        # Write to temporary file with Unix newlines
        with open(temp_path, "w", encoding=encoding, newline="\n") as f:
            f.write(content)

        # Atomic rename (POSIX guarantees atomicity)
        temp_path.replace(file_path)

        logger.debug("Atomically wrote file: %s", file_path)

    except Exception as e:
        # Clean up temporary file on failure
        if temp_path.exists():
            try:
                temp_path.unlink()
                logger.debug("Cleaned up temporary file: %s", temp_path)
            except Exception as cleanup_error:
                logger.warning("Failed to cleanup temp file: %s", cleanup_error)
        raise


def write_mermaid_file(output_dir: Path, mindmap_mermaid: str | None) -> bool:
    """Write Mermaid mindmap file.

    Args:
        output_dir: Output directory path
        mindmap_mermaid: Mermaid mindmap syntax string

    Returns:
        True if file written successfully, False if skipped (None/empty content)

    Raises:
        OSError: If write fails
        PermissionError: If insufficient permissions
    """
    if not mindmap_mermaid or not mindmap_mermaid.strip():
        logger.warning("Skipping Mermaid file: mindmap_mermaid_valid is None or empty")
        return False

    output_path = output_dir / "mindmap.mmd"

    try:
        atomic_write(output_path, mindmap_mermaid)
        logger.info("Wrote Mermaid file: %s (%d bytes)", output_path, len(mindmap_mermaid))
        return True

    except PermissionError as e:
        logger.error("Permission denied writing Mermaid file: %s", output_path)
        raise PermissionError(
            f"Cannot write Mermaid file: {output_path}\n"
            f"  Reason: Permission denied\n"
            f"  Fix: Check directory permissions or use different output directory"
        ) from e

    except OSError as e:
        logger.error("Failed to write Mermaid file: %s", e)
        raise OSError(
            f"Cannot write Mermaid file: {output_path}\n"
            f"  Reason: {e}\n"
            f"  Fix: Check disk space and file system permissions"
        ) from e


def validate_mindmap_node(node: dict, path: str = "root") -> list[str]:
    """Validate mindmap node structure recursively with 2-element sourceId span.

    Args:
        node: Mindmap node dictionary
        path: Current node path for error reporting

    Returns:
        List of validation error messages (empty if valid)
    """
    import re
    
    errors = []

    # Check required fields
    if "label" not in node:
        errors.append(f"{path}: Missing required field 'label'")
    elif not isinstance(node["label"], str) or not node["label"].strip():
        errors.append(f"{path}: 'label' must be non-empty string")

    # Validate sourceId as 2-element span [Start, End]
    if "sourceId" not in node:
        errors.append(f"{path}: Missing required field 'sourceId'")
    elif not isinstance(node["sourceId"], list):
        errors.append(f"{path}: 'sourceId' must be a list")
    elif len(node["sourceId"]) != 2:
        errors.append(f"{path}: 'sourceId' must be a 2-element array [Start, End], got {len(node['sourceId'])} elements")
    else:
        # Validate both elements are valid SourceID markers
        pattern = re.compile(r"^P(\d+)\.B(\d+)$")
        start_marker, end_marker = node["sourceId"]
        
        if not isinstance(start_marker, str) or not pattern.match(start_marker):
            errors.append(f"{path}: sourceId[0] (Start) must match pattern 'P\\d+.B\\d+', got: {start_marker}")
        if not isinstance(end_marker, str) or not pattern.match(end_marker):
            errors.append(f"{path}: sourceId[1] (End) must match pattern 'P\\d+.B\\d+', got: {end_marker}")
        
        # Validate span order: Start <= End
        if pattern.match(start_marker) and pattern.match(end_marker):
            start_match = pattern.match(start_marker)
            end_match = pattern.match(end_marker)
            start_page, start_block = int(start_match.group(1)), int(start_match.group(2))
            end_page, end_block = int(end_match.group(1)), int(end_match.group(2))
            
            if start_page > end_page:
                errors.append(f"{path}: sourceId Start marker {start_marker} is after End marker {end_marker} (page order)")
            elif start_page == end_page and start_block > end_block:
                errors.append(f"{path}: sourceId Start marker {start_marker} is after End marker {end_marker} (block order)")

    # Check optional fields have correct types
    if "sourceText" in node and node["sourceText"] is not None:
        if not isinstance(node["sourceText"], str):
            errors.append(f"{path}: 'sourceText' must be string or None")

    if "page" in node and node["page"] is not None:
        if not isinstance(node["page"], int):
            errors.append(f"{path}: 'page' must be integer or None")

    # Check children array
    if "children" not in node:
        errors.append(f"{path}: Missing required field 'children'")
    elif not isinstance(node["children"], list):
        errors.append(f"{path}: 'children' must be a list")
    elif None in node["children"]:
        errors.append(f"{path}: 'children' array contains null values")
    else:
        # Recursively validate children
        for i, child in enumerate(node["children"]):
            if not isinstance(child, dict):
                errors.append(f"{path}.children[{i}]: Child must be a dict")
            else:
                child_path = f"{path}.children[{i}]({child.get('label', '?')})"
                errors.extend(validate_mindmap_node(child, child_path))

    return errors


def write_json_mindmap(output_dir: Path, mindmap_json: dict | None) -> bool:
    """Write JSON mindmap file with validation.

    Args:
        output_dir: Output directory path
        mindmap_json: Mindmap JSON structure (nested dict)

    Returns:
        True if file written successfully, False if skipped (None data)

    Raises:
        ValueError: If mindmap structure validation fails
        OSError: If write fails
        PermissionError: If insufficient permissions
    """
    if mindmap_json is None:
        logger.warning("Skipping JSON mindmap: mindmap_json is None")
        return False

    # Validate mindmap structure
    validation_errors = validate_mindmap_node(mindmap_json)
    if validation_errors:
        error_msg = "\n".join(f"  - {err}" for err in validation_errors)
        logger.error("Mindmap JSON validation failed:\n%s", error_msg)
        raise ValueError(
            f"Invalid mindmap JSON structure:\n{error_msg}\n"
            f"  Fix: Ensure all nodes have label, sourceId, and children fields"
        )

    # Write validated JSON
    return write_json_file(output_dir, "mindmap.json", mindmap_json, indent=2)


def write_json_file(
    output_dir: Path, filename: str, data: Any, indent: int = 2
) -> bool:
    """Write JSON file with atomic write pattern.

    Args:
        output_dir: Output directory path
        filename: JSON filename (e.g., "mindmap.json")
        data: Data to serialize as JSON
        indent: JSON indentation spaces (default: 2)

    Returns:
        True if file written successfully, False if skipped (None data)

    Raises:
        OSError: If write fails
        PermissionError: If insufficient permissions
        TypeError: If data is not JSON serializable
    """
    if data is None:
        logger.warning("Skipping JSON file %s: data is None", filename)
        return False

    output_path = output_dir / filename

    try:
        # Serialize with 2-space indentation and Unix newlines
        json_content = json.dumps(data, indent=indent, ensure_ascii=False)

        atomic_write(output_path, json_content)
        logger.info("Wrote JSON file: %s (%d bytes)", output_path, len(json_content))
        return True

    except TypeError as e:
        logger.error("Data is not JSON serializable for %s: %s", filename, e)
        raise TypeError(
            f"Cannot serialize data for {filename}\n"
            f"  Reason: {e}\n"
            f"  Fix: Ensure all objects are JSON serializable (dict, list, str, int, float, bool, None)"
        ) from e

    except PermissionError as e:
        logger.error("Permission denied writing JSON file: %s", output_path)
        raise PermissionError(
            f"Cannot write JSON file: {output_path}\n"
            f"  Reason: Permission denied\n"
            f"  Fix: Check directory permissions or use different output directory"
        ) from e

    except OSError as e:
        logger.error("Failed to write JSON file: %s", e)
        raise OSError(
            f"Cannot write JSON file: {output_path}\n"
            f"  Reason: {e}\n"
            f"  Fix: Check disk space and file system permissions"
        ) from e


def write_source_map(output_dir: Path, source_map: dict | None) -> bool:
    """Write source map file (SourceID → text mapping).

    Args:
        output_dir: Output directory path
        source_map: Flat dictionary mapping SourceID to source details

    Returns:
        True if file written successfully, False if skipped (None data)

    Raises:
        OSError: If write fails
        PermissionError: If insufficient permissions
    """
    if source_map is None:
        logger.warning("Skipping source map: source_map is None")
        return False

    return write_json_file(output_dir, "source_map.json", source_map, indent=2)


def write_metadata(
    output_dir: Path,
    pdf_source: str,
    timestamp_start: str,
    duration_seconds: float,
    model: str,
    llm_base_url: str,
    node_count: int,
    success: bool,
    task_id: str | None = None,
    batch_id: str | None = None,
    error_summary: str | None = None,
) -> bool:
    """Write metadata file for workflow reproducibility.

    Args:
        output_dir: Output directory path
        pdf_source: Input PDF path or URL
        timestamp_start: Execution start time (ISO 8601)
        duration_seconds: Total execution time
        model: LLM model name used
        llm_base_url: LLM endpoint used
        node_count: Total mindmap nodes generated
        success: Whether workflow succeeded
        task_id: Optional MinerU task ID
        batch_id: Optional MinerU batch ID
        error_summary: Optional brief error description (if failed)

    Returns:
        True if file written successfully

    Raises:
        OSError: If write fails
        PermissionError: If insufficient permissions
    """
    # Generate completion timestamp
    timestamp_completed = datetime.utcnow().isoformat() + "Z"

    metadata = {
        "pdf_source": pdf_source,
        "timestamp": timestamp_start,
        "timestamp_completed": timestamp_completed,
        "duration_seconds": round(duration_seconds, 2),
        "model": model,
        "llm_base_url": llm_base_url,
        "node_count": node_count,
        "success": success,
    }

    # Add optional fields
    if task_id:
        metadata["task_id"] = task_id
    if batch_id:
        metadata["batch_id"] = batch_id
    if error_summary:
        metadata["error_summary"] = error_summary

    return write_json_file(output_dir, "metadata.json", metadata, indent=2)


def write_validation_report(
    output_dir: Path, validation_report: dict | None
) -> bool:
    """Write validation report file (only on error).

    Args:
        output_dir: Output directory path
        validation_report: Validation error details

    Returns:
        True if file written successfully, False if skipped (None data)

    Raises:
        OSError: If write fails
        PermissionError: If insufficient permissions
    """
    if validation_report is None:
        logger.info("No validation report to write (workflow succeeded)")
        return False

    return write_json_file(output_dir, "validation_report.json", validation_report, indent=2)
