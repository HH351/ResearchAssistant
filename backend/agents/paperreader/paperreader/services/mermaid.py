"""Mermaid mindmap syntax validation service.

This module validates Mermaid mindmap syntax including structure, indentation,
and SourceID marker format before JSON parsing.
"""

import logging
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class MermaidValidationError(Exception):
    """Exception raised for invalid Mermaid syntax.

    Attributes:
        message: Error description
        line_number: Line where error occurred (1-indexed)
        invalid_text: Snippet of invalid text
    """

    def __init__(self, message: str, line_number: Optional[int] = None, invalid_text: Optional[str] = None):
        self.message = message
        self.line_number = line_number
        # Truncate invalid_text to 100 chars to avoid excessive memory/display
        self.invalid_text = invalid_text[:100] if invalid_text and len(invalid_text) > 100 else invalid_text
        super().__init__(self.format_message())

    def format_message(self) -> str:
        """Format error message with context."""
        parts = [self.message]
        if self.line_number is not None:
            parts.append(f"Line {self.line_number}")
        if self.invalid_text:
            # Limit snippet to 80 chars
            snippet = self.invalid_text[:80] if len(self.invalid_text) > 80 else self.invalid_text
            parts.append(f"Text: '{snippet}'")
        return " | ".join(parts)


class MermaidValidator:
    """Mermaid mindmap syntax validator.

    Validates mindmap structure, indentation, and SourceID marker format
    using regex-based checks with optional CLI validation.

    Attributes:
        use_cli: Whether to use mmdc CLI tool if available
        mmdc_available: Whether mmdc command is found on system
    """

    # Regex for SourceID markers: [P1.B1] or [P1.B1, P2.B3, ...]
    SOURCEID_PATTERN = re.compile(r'\[P\d+\.B\d+(?:,\s*P\d+\.B\d+)*\]')

    def __init__(self, use_cli: bool = True):
        """Initialize validator with optional CLI validation.

        Args:
            use_cli: Whether to use mmdc CLI if available (default True)
        """
        self.use_cli = use_cli
        self.mmdc_available = self._check_mmdc_available()

        if self.use_cli and not self.mmdc_available:
            logger.warning("mmdc CLI tool not found. Falling back to regex-only validation")
        elif self.mmdc_available:
            logger.info("mmdc CLI tool available for strict validation")

    def _check_mmdc_available(self) -> bool:
        """Check if mmdc command exists on system.

        Returns:
            True if mmdc command is available
        """
        return shutil.which("mmdc") is not None

    def validate_syntax(self, mermaid_text: str) -> bool:
        """Validate Mermaid mindmap syntax.

        Args:
            mermaid_text: Mermaid mindmap text to validate

        Returns:
            True if validation passes

        Raises:
            MermaidValidationError: If syntax is invalid
        """
        if not mermaid_text or not mermaid_text.strip():
            raise MermaidValidationError("Mermaid text cannot be empty")

        lines = mermaid_text.strip().split('\n')

        # Validate mindmap keyword on first line
        self._validate_mindmap_keyword(lines)

        # Validate indentation structure
        self._validate_indentation(lines)

        # Validate SourceID markers format
        self._validate_sourceid_markers(lines)

        # Validate non-empty content (at least root + one child)
        self._validate_content(lines)

        # Optional CLI validation
        if self.use_cli and self.mmdc_available:
            self._validate_with_cli(mermaid_text)

        logger.info("Mermaid syntax validation passed")
        return True

    def _validate_mindmap_keyword(self, lines: list[str]) -> None:
        """Validate first line contains mindmap keyword.

        Args:
            lines: Split lines of Mermaid text

        Raises:
            MermaidValidationError: If mindmap keyword missing
        """
        # Find first non-empty line
        for i, line in enumerate(lines):
            if line.strip():
                if "mindmap" not in line.lower():
                    raise MermaidValidationError(
                        "First line must contain 'mindmap' keyword",
                        line_number=i + 1,
                        invalid_text=line
                    )
                return

        raise MermaidValidationError("No content found in Mermaid text")

    def _validate_indentation(self, lines: list[str]) -> None:
        """Validate 2-space indentation consistency.

        Args:
            lines: Split lines of Mermaid text

        Raises:
            MermaidValidationError: If indentation is invalid
        """
        previous_depth = None

        for i, line in enumerate(lines[1:], start=2):  # Skip first line (mindmap keyword)
            if not line.strip():
                continue  # Skip empty lines

            # Count leading spaces
            leading_spaces = len(line) - len(line.lstrip(' '))

            # Check for tabs anywhere in leading whitespace (before content)
            leading_whitespace_len = len(line) - len(line.lstrip())
            if '\t' in line[:leading_whitespace_len]:
                raise MermaidValidationError(
                    "Use 2-space indentation, not tabs",
                    line_number=i,
                    invalid_text=line
                )

            # Check for odd number of spaces (must be multiple of 2)
            if leading_spaces % 2 != 0:
                raise MermaidValidationError(
                    f"Indentation must be multiple of 2 spaces, got {leading_spaces} spaces",
                    line_number=i,
                    invalid_text=line
                )

            current_depth = leading_spaces // 2

            # Check for skipped levels
            if previous_depth is not None:
                if current_depth > previous_depth + 1:
                    raise MermaidValidationError(
                        f"Cannot skip indentation levels (previous depth: {previous_depth}, current: {current_depth}). Use 2-space increments.",
                        line_number=i,
                        invalid_text=line
                    )

            previous_depth = current_depth

    def _validate_sourceid_markers(self, lines: list[str]) -> None:
        """Validate SourceID marker format in node labels.

        Args:
            lines: Split lines of Mermaid text

        Raises:
            MermaidValidationError: If SourceID markers are malformed
        """
        for i, line in enumerate(lines[1:], start=2):  # Skip first line
            if not line.strip():
                continue

            # Find potential SourceID markers (anything in brackets)
            bracket_pattern = r'\[([^\]]+)\]'
            matches = re.findall(bracket_pattern, line)

            for match in matches:
                full_marker = f"[{match}]"

                # Check if it looks like a SourceID marker (contains P and B)
                if 'P' in match and 'B' in match:
                    # Validate format
                    if not self.SOURCEID_PATTERN.match(full_marker):
                        raise MermaidValidationError(
                            f"Malformed SourceID marker: {full_marker}. Expected format: [P1.B1] or [P1.B1, P2.B3]",
                            line_number=i,
                            invalid_text=line
                        )

    def _validate_content(self, lines: list[str]) -> None:
        """Validate mindmap has sufficient content.

        Args:
            lines: Split lines of Mermaid text

        Raises:
            MermaidValidationError: If content is insufficient
        """
        # Count non-empty content lines (excluding mindmap keyword)
        content_lines = [line for line in lines[1:] if line.strip()]

        if len(content_lines) < 2:
            raise MermaidValidationError(
                "Mindmap must have at least root node and one child node",
                line_number=len(lines),
                invalid_text=f"Found only {len(content_lines)} content lines"
            )

    def _validate_with_cli(self, mermaid_text: str) -> None:
        """Validate using mmdc CLI tool for stricter validation.

        Args:
            mermaid_text: Mermaid mindmap text

        Raises:
            MermaidValidationError: If CLI validation fails
        """
        try:
            # Create temporary file
            with tempfile.NamedTemporaryFile(mode='w', suffix='.mmd', delete=False) as f:
                f.write(mermaid_text)
                temp_path = f.name

            # Run mmdc --check
            try:
                result = subprocess.run(
                    ['mmdc', '--check', temp_path],
                    capture_output=True,
                    text=True,
                    timeout=5
                )

                if result.returncode != 0:
                    error_msg = result.stderr or result.stdout
                    raise MermaidValidationError(
                        f"mmdc CLI validation failed: {error_msg}",
                        invalid_text=mermaid_text[:100]
                    )

                logger.debug("mmdc CLI validation passed")

            finally:
                # Cleanup temp file
                Path(temp_path).unlink(missing_ok=True)

        except subprocess.TimeoutExpired:
            logger.warning("mmdc CLI validation timed out after 5s, skipping CLI check")
        except Exception as e:
            logger.warning(f"mmdc CLI validation error: {e}, skipping CLI check")
