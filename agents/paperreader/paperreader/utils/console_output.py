"""Console output formatters for CLI success and error messages."""
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def format_success_output(
    title: str,
    node_count: int,
    output_dir: Path,
    files_written: dict[str, bool],
) -> str:
    """Format success output for console display.

    Args:
        title: Paper title (extracted or filename)
        node_count: Total mindmap nodes generated
        output_dir: Output directory path
        files_written: Dict of filename -> written status

    Returns:
        Formatted success message string

    Example:
        >>> files = {"mindmap.mmd": True, "mindmap.json": True}
        >>> print(format_success_output("Attention Is All You Need", 15, Path("artifacts/2025-11-06_10-30-45"), files))
        ✅ PDF processing complete

        Paper: Attention Is All You Need
        Nodes: 15

        Output files:
          📄 artifacts/2025-11-06_10-30-45/mindmap.mmd
          📊 artifacts/2025-11-06_10-30-45/mindmap.json
          📋 artifacts/2025-11-06_10-30-45/source_map.json
          ℹ️  artifacts/2025-11-06_10-30-45/metadata.json
    """
    # File icons mapping
    file_icons = {
        "mindmap.mmd": "📄",
        "mindmap.json": "📊",
        "source_map.json": "📋",
        "metadata.json": "ℹ️",
        "validation_report.json": "⚠️",
    }

    lines = [
        "✅ PDF processing complete",
        "",
        f"Paper: {title}",
        f"Nodes: {node_count}",
        "",
        "Output files:",
    ]

    # Add files that were actually written
    for filename, written in sorted(files_written.items()):
        if written:
            icon = file_icons.get(filename, "📄")
            lines.append(f"  {icon}  {output_dir / filename}")

    return "\n".join(lines)


def format_error_output(
    error_message: str,
    output_dir: Path | None = None,
    diagnostic_info: dict | None = None,
    troubleshooting: list[str] | None = None,
) -> str:
    """Format error output for console display.

    Args:
        error_message: Friendly error description
        output_dir: Optional output directory (if validation_report.json exists)
        diagnostic_info: Optional dict of diagnostic details (task_id, timestamp, etc.)
        troubleshooting: Optional list of troubleshooting steps

    Returns:
        Formatted error message string

    Example:
        >>> diagnostic = {"task_id": "abc123", "timestamp": "2025-11-06T10:30:45Z"}
        >>> steps = ["Check your MINERU_TOKEN in .env file", "Verify token at https://mineru.net/settings"]
        >>> print(format_error_output("MinerU authentication failed", Path("artifacts/2025-11-06_10-30-45"), diagnostic, steps))
        ❌ Error: MinerU authentication failed

        Diagnostic information:
          task_id: abc123
          timestamp: 2025-11-06T10:30:45Z

        Troubleshooting steps:
          1. Check your MINERU_TOKEN in .env file
          2. Verify token at https://mineru.net/settings

        For detailed error information:
          ⚠️  artifacts/2025-11-06_10-30-45/validation_report.json
    """
    lines = [
        f"❌ Error: {error_message}",
        "",
    ]

    # Add diagnostic information
    if diagnostic_info:
        lines.append("Diagnostic information:")
        for key, value in diagnostic_info.items():
            lines.append(f"  {key}: {value}")
        lines.append("")

    # Add troubleshooting steps
    if troubleshooting:
        lines.append("Troubleshooting steps:")
        for i, step in enumerate(troubleshooting, 1):
            lines.append(f"  {i}. {step}")
        lines.append("")

    # Add validation report path if output directory exists
    if output_dir:
        validation_report = output_dir / "validation_report.json"
        if validation_report.exists():
            lines.append("For detailed error information:")
            lines.append(f"  ⚠️  {validation_report}")

    return "\n".join(lines)


def count_mindmap_nodes(mindmap_json: dict | None) -> int:
    """Count total nodes in mindmap JSON recursively.

    Args:
        mindmap_json: Nested mindmap JSON structure

    Returns:
        Total node count (including root)

    Example:
        >>> mindmap = {"label": "Root", "children": [{"label": "Child", "children": []}]}
        >>> count_mindmap_nodes(mindmap)
        2
    """
    if mindmap_json is None:
        return 0

    count = 1  # Count current node

    # Recursively count children
    if "children" in mindmap_json:
        for child in mindmap_json["children"]:
            count += count_mindmap_nodes(child)

    return count
