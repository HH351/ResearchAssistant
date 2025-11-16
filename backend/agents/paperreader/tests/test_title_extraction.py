"""Unit tests for title extraction utility."""
from dataclasses import dataclass
from typing import List

import pytest

from paperreader.utils.title_extraction import extract_filename, extract_title


@dataclass
class MockSpan:
    """Mock Span for testing."""
    content: str


@dataclass
class MockLine:
    """Mock Line for testing."""
    spans: List[MockSpan]


@dataclass
class MockParaBlock:
    """Mock ParaBlock for testing."""
    type: str
    lines: List[MockLine]


@dataclass
class MockPdfPage:
    """Mock PdfPage for testing."""
    para_blocks: List[MockParaBlock]


@dataclass
class MockRoot:
    """Mock Root for testing."""
    pdf_info: List[MockPdfPage]


def test_extract_filename_from_url():
    """Test extract_filename from URL path."""
    url = "https://arxiv.org/pdf/2301.00001.pdf"

    filename = extract_filename(url)

    assert filename == "2301.00001.pdf"


def test_extract_filename_from_local_path():
    """Test extract_filename from local file path."""
    path = "/path/to/my_paper.pdf"

    filename = extract_filename(path)

    assert filename == "my_paper.pdf"


def test_extract_filename_empty_path():
    """Test extract_filename handles empty path."""
    filename = extract_filename("")

    assert filename == "unknown.pdf"


def test_extract_filename_truncates_long():
    """Test extract_filename truncates long filenames."""
    long_name = "a" * 200 + ".pdf"
    path = f"/path/to/{long_name}"

    filename = extract_filename(path, max_length=50)

    # Truncation adds "..." so length is approximately max_length + 3
    assert len(filename) <= 53
    assert filename.endswith("...")
    assert len(filename) > 50  # Confirm it was truncated


def test_extract_filename_url_with_query():
    """Test extract_filename handles URL with query parameters."""
    url = "https://example.com/papers/doc.pdf?download=true"

    filename = extract_filename(url)

    assert filename == "doc.pdf"


def test_extract_title_from_first_text_block():
    """Test extract_title extracts from first text block on page 0."""
    # Create mock structure with title on first page
    span = MockSpan(content="Attention Is All You Need")
    line = MockLine(spans=[span])
    block = MockParaBlock(type="text", lines=[line])
    page = MockPdfPage(para_blocks=[block])
    root = MockRoot(pdf_info=[page])

    title = extract_title(root, "test.pdf")

    assert title == "Attention Is All You Need"


def test_extract_title_concatenates_spans():
    """Test extract_title concatenates multiple spans in first line."""
    spans = [
        MockSpan(content="Deep "),
        MockSpan(content="Learning "),
        MockSpan(content="Methods"),
    ]
    line = MockLine(spans=spans)
    block = MockParaBlock(type="text", lines=[line])
    page = MockPdfPage(para_blocks=[block])
    root = MockRoot(pdf_info=[page])

    title = extract_title(root, "test.pdf")

    assert title == "Deep Learning Methods"


def test_extract_title_skips_empty_spans():
    """Test extract_title handles empty spans."""
    spans = [
        MockSpan(content="   "),
        MockSpan(content=""),
    ]
    line = MockLine(spans=spans)
    block = MockParaBlock(type="text", lines=[line])
    page = MockPdfPage(para_blocks=[block])
    root = MockRoot(pdf_info=[page])

    title = extract_title(root, "my_paper.pdf")

    # Should fall back to filename
    assert title == "my_paper.pdf"


def test_extract_title_fallback_to_filename():
    """Test extract_title falls back to filename when no text blocks."""
    # Empty page with no para_blocks
    page = MockPdfPage(para_blocks=[])
    root = MockRoot(pdf_info=[page])

    title = extract_title(root, "/path/to/research_paper.pdf")

    assert title == "research_paper.pdf"


def test_extract_title_fallback_when_none_root():
    """Test extract_title falls back when root is None."""
    title = extract_title(None, "https://example.com/paper.pdf")

    assert title == "paper.pdf"


def test_extract_title_truncates_long_title():
    """Test extract_title truncates long titles."""
    long_title = "A" * 200
    span = MockSpan(content=long_title)
    line = MockLine(spans=[span])
    block = MockParaBlock(type="text", lines=[line])
    page = MockPdfPage(para_blocks=[block])
    root = MockRoot(pdf_info=[page])

    title = extract_title(root, "test.pdf", max_length=50)

    # Truncation adds "..." so length is approximately max_length + 3
    assert len(title) <= 53
    assert title.endswith("...")
    assert len(title) > 50  # Confirm it was truncated


def test_extract_title_skips_non_text_blocks():
    """Test extract_title skips image/table blocks."""
    # First block is image, second is text
    image_block = MockParaBlock(type="image", lines=[])
    span = MockSpan(content="Paper Title")
    line = MockLine(spans=[span])
    text_block = MockParaBlock(type="text", lines=[line])
    page = MockPdfPage(para_blocks=[image_block, text_block])
    root = MockRoot(pdf_info=[page])

    title = extract_title(root, "test.pdf")

    assert title == "Paper Title"


def test_extract_title_handles_empty_root():
    """Test extract_title handles empty pdf_info."""
    root = MockRoot(pdf_info=[])

    title = extract_title(root, "document.pdf")

    assert title == "document.pdf"


def test_extract_title_strips_whitespace():
    """Test extract_title strips leading/trailing whitespace."""
    span = MockSpan(content="  Title With Spaces  ")
    line = MockLine(spans=[span])
    block = MockParaBlock(type="text", lines=[line])
    page = MockPdfPage(para_blocks=[block])
    root = MockRoot(pdf_info=[page])

    title = extract_title(root, "test.pdf")

    assert title == "Title With Spaces"
    assert not title.startswith(" ")
    assert not title.endswith(" ")
