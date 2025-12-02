"""MinerU JSON dataclass definitions."""
import logging
from typing import List, Any
from dataclasses import dataclass
from dataclasses_json import dataclass_json

logger = logging.getLogger(__name__)


class MinerUParsingError(Exception):
    """Raised when MinerU JSON schema doesn't match expected structure."""
    pass


@dataclass_json
@dataclass
class SpansType:
    """Represents a text span within a line."""
    bbox: List[int]
    score: float
    content: str
    type: str


@dataclass_json
@dataclass
class LinesType:
    """Represents a line within a content block."""
    bbox: List[int]
    spans: List[SpansType]
    index: int


@dataclass_json
@dataclass
class Para_blocksType:
    """Represents a content block (paragraph, image, table, equation)."""
    type: str  # text, image, table, interline_equation
    bbox: List[int]
    lines: List[LinesType]
    index: int


@dataclass_json
@dataclass
class Pdf_infoType:
    """Represents a single page in the PDF."""
    page_idx: int  # 0-indexed
    para_blocks: List[Para_blocksType]
    page_size: List[int]
    preproc_blocks: List[Any]  # Ignored
    discarded_blocks: List[Any]  # Ignored


@dataclass_json
@dataclass
class Root:
    """Root dataclass for MinerU PDF parsing results."""
    pdf_info: List[Pdf_infoType]
    _backend: str
    _version_name: str


def parse_pdf_to_dataclass(raw_json: dict) -> Root:
    """Parse MinerU JSON output into Root dataclass.

    Args:
        raw_json: Dictionary from MinerU API JSON response

    Returns:
        Root dataclass with full PDF structure

    Raises:
        MinerUParsingError: If JSON schema doesn't match expected structure

    Example:
        >>> with open("result.json") as f:
        ...     raw_json = json.load(f)
        >>> root = parse_pdf_to_dataclass(raw_json)
        >>> len(root.pdf_info)
        10
    """
    try:
        return Root.from_dict(raw_json)
    except KeyError as e:
        raise MinerUParsingError(f"Missing required field in MinerU JSON: {e}")
    except TypeError as e:
        raise MinerUParsingError(f"Type mismatch in MinerU JSON: {e}")
    except Exception as e:
        raise MinerUParsingError(f"Failed to parse MinerU JSON: {e}")


def fix_block_indexes(root: Root) -> Root:
    """Fix inconsistent block indexes from MinerU to sequential numbering.

    MinerU returns block indexes with gaps and inconsistencies. This function
    renumbers blocks sequentially per page (1, 2, 3, ...) to enable reliable
    SourceID generation in format [Px.By].

    Args:
        root: Root dataclass with potentially inconsistent indexes

    Returns:
        Root dataclass with fixed sequential block indexes

    Example:
        >>> root = parse_pdf_to_dataclass(raw_json)
        >>> root = fix_block_indexes(root)
        >>> root.pdf_info[0].para_blocks[0].index
        1
    """
    for page in root.pdf_info:
        for i, block in enumerate(page.para_blocks, start=1):
            block.index = i
    return root
