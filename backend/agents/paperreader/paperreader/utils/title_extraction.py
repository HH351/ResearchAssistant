"""Title extraction utility for PDF mindmaps."""
import logging
from pathlib import Path
from urllib.parse import urlparse

from paperreader.parsers.pdf_structures import Root

logger = logging.getLogger(__name__)


def extract_title(root: Root | None, pdf_source: str, max_length: int = 100) -> str:
    """Extract paper title from first page or fallback to filename.

    Args:
        root: Parsed PDF structure (may be None if parsing failed)
        pdf_source: PDF file path or URL
        max_length: Maximum title length (default: 100 characters)

    Returns:
        Non-empty title string (first line from page 0 or filename)

    Examples:
        >>> root = parse_pdf_to_dataclass(mineru_json)
        >>> extract_title(root, "https://arxiv.org/pdf/2301.00001.pdf")
        'Attention Is All You Need'

        >>> extract_title(None, "/path/to/paper.pdf")
        'paper.pdf'
    """
    # Try to extract from first text block on page 0
    if root and root.pdf_info and len(root.pdf_info) > 0:
        first_page = root.pdf_info[0]

        # Find first text block
        for block in first_page.para_blocks:
            if block.type == "title" and block.lines:
                # Extract first line text
                first_line = block.lines[0]
                if first_line.spans:
                    # Concatenate all span content in first line
                    line_text = "".join(span.content for span in first_line.spans)
                    line_text = line_text.strip()

                    if line_text:
                        # Truncate to max_length
                        if len(line_text) > max_length:
                            title = line_text[:max_length].rstrip() + "..."
                            logger.info("Extracted title (truncated): %s", title)
                        else:
                            title = line_text
                            logger.info("Extracted title from PDF: %s", title)
                        return title

    # Fallback to filename
    logger.warning("Could not extract title from PDF, using filename")
    return extract_filename(pdf_source, max_length)


def extract_filename(pdf_source: str, max_length: int = 100) -> str:
    """Extract filename from PDF source path or URL.

    Args:
        pdf_source: PDF file path or URL
        max_length: Maximum filename length (default: 100 characters)

    Returns:
        Filename with extension (truncated if necessary)

    Examples:
        >>> extract_filename("https://arxiv.org/pdf/2301.00001.pdf")
        '2301.00001.pdf'

        >>> extract_filename("/path/to/my_paper.pdf")
        'my_paper.pdf'

        >>> extract_filename("https://example.com/very_long_filename_that_exceeds_limit.pdf", max_length=20)
        'very_long_filenam...'
    """
    # Parse URL to extract path
    parsed = urlparse(pdf_source)

    if parsed.scheme in ("http", "https"):
        # Extract filename from URL path
        path = Path(parsed.path)
        filename = path.name
    else:
        # Extract filename from local path
        filename = Path(pdf_source).name

    # Use "unknown.pdf" if filename is empty
    if not filename:
        filename = "unknown.pdf"

    # Truncate if necessary
    if len(filename) > max_length:
        filename = filename[:max_length].rstrip() + "..."

    return filename
