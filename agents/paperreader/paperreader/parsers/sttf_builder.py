"""STTF (Source-Tagged Text Format) generation."""
import logging
from typing import List
from paperreader.parsers.pdf_structures import Root, Para_blocksType, LinesType

logger = logging.getLogger(__name__)


def _extract_text_from_lines(lines: List[LinesType]) -> str:
    """Extract text content from list of lines.

    Args:
        lines: List of LinesType from a para_block

    Returns:
        Concatenated text content from all lines
    """
    text_parts = []
    for line in lines:
        for span in line.spans:
            if span.content.strip():  # Skip empty spans
                text_parts.append(span.content)
    return " ".join(text_parts)


def _format_block_content(block: Para_blocksType) -> str:
    """Format block content based on type.

    Args:
        block: Para_blocksType to format

    Returns:
        Formatted content string (text or placeholder)
    """
    if block.type == "text" or block.type == "title" or block.type == 'list':
        return _extract_text_from_lines(block.lines)
    elif block.type == "image":
        return "<image>"
    elif block.type == "table":
        return "<table>"
    elif block.type == "interline_equation":
        return "<equation>"
    else:
        logger.warning(f"Unknown block type: {block.type}")
        return f"<{block.type}>"


def build_sttf_full_text(root: Root) -> str:
    """Generate complete STTF text with [Px.By] markers.

    Produces Source-Tagged Text Format where each content block is prefixed
    with [Px.By] marker linking to exact PDF location. Page numbers are
    1-indexed for display (page_idx + 1).

    Args:
        root: Root dataclass with fixed block indexes

    Returns:
        Complete STTF string ready for LLM input

    Example:
        >>> root = parse_pdf_to_dataclass(raw_json)
        >>> root = fix_block_indexes(root)
        >>> sttf = build_sttf_full_text(root)
        >>> "[P1.B1]" in sttf
        True
    """
    sttf_blocks = []

    for page in root.pdf_info:
        page_num = page.page_idx + 1  # 1-indexed for display

        for block in page.para_blocks:
            block_num = block.index
            source_id = f"[P{page_num}.B{block_num}]"
            content = _format_block_content(block)

            sttf_blocks.append(f"{source_id} {content}")

    return "\n\n".join(sttf_blocks)
