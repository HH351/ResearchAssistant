"""File storage utility for mindmap node content and bounding boxes.

This module provides functions to save and load large mindmap node data
(content and bounding boxes) to/from the file system instead of storing
directly in database columns.

File Structure:
    {MINDMAP_STORAGE_DIR}/{paper_id}/{node_id}_content.txt
    {MINDMAP_STORAGE_DIR}/{paper_id}/{node_id}_bbox.json

The storage directory is configurable via MINDMAP_STORAGE_DIR environment
variable (default: "data/mindmaps").
"""

import json
import logging
import shutil
from pathlib import Path
from typing import Optional

from config import settings

logger = logging.getLogger(__name__)


def save_node_content(paper_id: str, node_id: str, content: str) -> str:
    """Save node content to file and return relative path.

    Args:
        paper_id: Paper identifier for directory organization
        node_id: Node identifier for filename
        content: Text content to save

    Returns:
        Relative path from MINDMAP_STORAGE_DIR (e.g., "paper123/node456_content.txt")

    Raises:
        PermissionError: If directory creation or file write fails due to permissions
        IOError: If file write operation fails
    """
    base_dir = Path(settings.MINDMAP_STORAGE_DIR)
    file_path = base_dir / paper_id / f"{node_id}_content.txt"

    try:
        # Create parent directory with proper permissions
        file_path.parent.mkdir(parents=True, exist_ok=True)

        # Write content with UTF-8 encoding
        file_path.write_text(content, encoding='utf-8')

        # Return relative path for database storage
        relative_path = str(file_path.relative_to(base_dir))
        logger.debug(f"Saved content to: {relative_path}")
        return relative_path

    except PermissionError as e:
        logger.error(f"Permission denied when saving content for {paper_id}/{node_id}: {e}")
        raise
    except IOError as e:
        logger.error(f"I/O error when saving content for {paper_id}/{node_id}: {e}")
        raise


def save_node_bounding_box(paper_id: str, node_id: str, bbox: dict) -> str:
    """Save bounding box to JSON file and return relative path.

    Args:
        paper_id: Paper identifier for directory organization
        node_id: Node identifier for filename
        bbox: Bounding box dictionary to serialize

    Returns:
        Relative path from MINDMAP_STORAGE_DIR (e.g., "paper123/node456_bbox.json")

    Raises:
        PermissionError: If directory creation or file write fails due to permissions
        IOError: If file write operation fails
        TypeError: If bbox cannot be JSON serialized
    """
    base_dir = Path(settings.MINDMAP_STORAGE_DIR)
    file_path = base_dir / paper_id / f"{node_id}_bbox.json"

    try:
        # Create parent directory with proper permissions
        file_path.parent.mkdir(parents=True, exist_ok=True)

        # Serialize to JSON with formatting for readability
        json_content = json.dumps(bbox, indent=2, ensure_ascii=False)
        file_path.write_text(json_content, encoding='utf-8')

        # Return relative path for database storage
        relative_path = str(file_path.relative_to(base_dir))
        logger.debug(f"Saved bounding box to: {relative_path}")
        return relative_path

    except PermissionError as e:
        logger.error(f"Permission denied when saving bbox for {paper_id}/{node_id}: {e}")
        raise
    except (IOError, TypeError) as e:
        logger.error(f"Error when saving bbox for {paper_id}/{node_id}: {e}")
        raise


def load_node_content(path: str) -> str:
    """Lazy load content from file with graceful degradation.

    Args:
        path: Relative path from MINDMAP_STORAGE_DIR

    Returns:
        File content as string, or empty string if file not found

    Note:
        Missing files return empty string with warning log instead of raising exception.
        This provides graceful degradation for the system.
    """
    if not path:
        return ""

    try:
        base_dir = Path(settings.MINDMAP_STORAGE_DIR)
        file_path = base_dir / path
        content = file_path.read_text(encoding='utf-8')
        return content

    except FileNotFoundError:
        logger.warning(f"Content file not found: {path} (returning empty string)")
        return ""

    except PermissionError as e:
        logger.error(f"Permission denied when reading content from {path}: {e}")
        return ""

    except IOError as e:
        logger.error(f"I/O error when reading content from {path}: {e}")
        return ""

    except Exception as e:
        logger.error(f"Unexpected error loading content from {path}: {e}")
        return ""


def load_node_bounding_box(path: str) -> Optional[dict]:
    """Lazy load bounding box from JSON file with graceful degradation.

    Args:
        path: Relative path from MINDMAP_STORAGE_DIR

    Returns:
        Parsed JSON dictionary, or None if file not found or invalid

    Note:
        Missing or invalid files return None with warning/error log instead of
        raising exception. This provides graceful degradation for the system.
    """
    if not path:
        return None

    try:
        base_dir = Path(settings.MINDMAP_STORAGE_DIR)
        file_path = base_dir / path
        json_content = file_path.read_text(encoding='utf-8')
        bbox = json.loads(json_content)
        return bbox

    except FileNotFoundError:
        logger.warning(f"Bounding box file not found: {path} (returning None)")
        return None

    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in bounding box file {path}: {e}")
        return None

    except PermissionError as e:
        logger.error(f"Permission denied when reading bbox from {path}: {e}")
        return None

    except IOError as e:
        logger.error(f"I/O error when reading bbox from {path}: {e}")
        return None

    except Exception as e:
        logger.error(f"Unexpected error loading bbox from {path}: {e}")
        return None


def delete_paper_files(paper_id: str) -> None:
    """Delete all mindmap files for a paper.

    This is called during paper deletion to clean up file system storage
    and prevent orphaned files from accumulating disk space.

    Args:
        paper_id: Paper identifier for directory to delete

    Note:
        Errors are logged but do not raise exceptions, ensuring paper
        deletion completes even if file cleanup fails.
    """
    try:
        base_dir = Path(settings.MINDMAP_STORAGE_DIR)
        paper_dir = base_dir / paper_id

        if paper_dir.exists() and paper_dir.is_dir():
            shutil.rmtree(paper_dir)
            logger.info(f"Deleted mindmap files for paper: {paper_id} ({paper_dir})")
        else:
            logger.debug(f"No mindmap files found for paper: {paper_id}")

    except PermissionError as e:
        logger.warning(f"Permission denied when deleting files for paper {paper_id}: {e}")

    except Exception as e:
        logger.warning(f"Failed to delete mindmap files for paper {paper_id}: {e}")
