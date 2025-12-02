"""Source mapping and traceability utilities."""
import logging
from typing import Dict
from paperreader.parsers.pdf_structures import Root
from paperreader.parsers.sttf_builder import _format_block_content

logger = logging.getLogger(__name__)


def build_source_map(root: Root) -> Dict[str, Dict]:
    """Build source_map dictionary for SourceID lookup.

    Creates a dictionary mapping SourceID strings (e.g., "P1.B2") to metadata
    including text content, page number, bounding box, and block type.

    Args:
        root: Root dataclass with fixed block indexes

    Returns:
        Dictionary with SourceID keys and metadata values

    Example:
        >>> root = parse_pdf_to_dataclass(raw_json)
        >>> root = fix_block_indexes(root)
        >>> source_map = build_source_map(root)
        >>> "P1.B1" in source_map
        True
        >>> source_map["P1.B1"]["page"]
        1
    """
    source_map = {}

    for page in root.pdf_info:
        page_num = page.page_idx + 1  # 1-indexed for display

        for block in page.para_blocks:
            block_num = block.index
            source_id = f"P{page_num}.B{block_num}"

            source_map[source_id] = {
                "text": _format_block_content(block),
                "page": page_num,
                "bbox": block.bbox,
                "type": block.type
            }

    return source_map


def get_text_by_source_id(source_map: Dict[str, Dict], source_id: str) -> str:
    """Retrieve text content for a given SourceID.

    Args:
        source_map: Dictionary from build_source_map()
        source_id: SourceID string (e.g., "P1.B2")

    Returns:
        Text content for the specified SourceID

    Raises:
        KeyError: If SourceID not found in source_map

    Example:
        >>> text = get_text_by_source_id(source_map, "P1.B1")
        >>> len(text) > 0
        True
    """
    if source_id not in source_map:
        raise KeyError(f"SourceID not found: {source_id}")
    return source_map[source_id]["text"]
