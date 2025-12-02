"""Mindmap parser for converting Mermaid to JSON with SourceID validation.

This module parses validated Mermaid mindmap syntax into hierarchical JSON
structure with SourceID validation and original text attachment.
"""

import logging
import re
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any

from paperreader.utils.traceability import attach_original_text

logger = logging.getLogger(__name__)


class MermaidParsingError(Exception):
    """Exception raised for Mermaid parsing failures.

    Attributes:
        message: Error description
        line_number: Line where error occurred (1-indexed)
    """

    def __init__(self, message: str, line_number: Optional[int] = None):
        self.message = message
        self.line_number = line_number
        super().__init__(self.format_message())

    def format_message(self) -> str:
        """Format error message with context."""
        parts = [self.message]
        if self.line_number is not None:
            parts.append(f"Line {self.line_number}")
        return " | ".join(parts)


@dataclass
class MindmapNode:
    """Type-safe representation of a mindmap node.

    Attributes:
        label: Node label text (without SourceID markers)
        sourceId: List of SourceID markers (e.g., ["P1.B1", "P1.B2"])
        children: Child nodes (empty list for leaf nodes)
        depth: Indentation depth (0 for root, 1 for first level children)
        sourceText: Concatenated original text from source_map (populated by attach_original_text)
    """
    label: str
    sourceId: List[str] = field(default_factory=list)
    children: List['MindmapNode'] = field(default_factory=list)
    depth: int = 0
    sourceText: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization.

        Returns:
            Dictionary representation with recursive children
        """
        return asdict(self)


def parse_mermaid_to_tree(mermaid_text: str) -> MindmapNode:
    """Parse Mermaid mindmap text into hierarchical tree structure.

    Args:
        mermaid_text: Validated Mermaid mindmap text

    Returns:
        Root MindmapNode with complete tree structure

    Raises:
        MermaidParsingError: If parsing fails
    """
    if not mermaid_text or not mermaid_text.strip():
        raise MermaidParsingError("Mermaid text cannot be empty")

    lines = mermaid_text.strip().split('\n')

    # Skip first line (mindmap keyword)
    content_lines = []
    for i, line in enumerate(lines[1:], start=2):
        if line.strip():
            content_lines.append((i, line))

    if not content_lines:
        raise MermaidParsingError("No content found in mindmap", line_number=len(lines))

    # Parse lines and build tree
    root = None
    parent_stack: List[MindmapNode] = []

    for line_num, line in content_lines:
        try:
            node = _parse_line(line, line_num)

            if node.depth == 0:
                # Root node
                if root is not None:
                    raise MermaidParsingError(
                        "Multiple root nodes found (depth 0)",
                        line_number=line_num
                    )
                root = node
                parent_stack = [root]
            else:
                # Find correct parent based on depth
                while len(parent_stack) > node.depth:
                    parent_stack.pop()

                if len(parent_stack) == 0:
                    raise MermaidParsingError(
                        f"Orphaned node at depth {node.depth} with no valid parent",
                        line_number=line_num
                    )

                # Add to parent's children
                parent = parent_stack[-1]
                parent.children.append(node)

                # Push current node as potential parent for next nodes
                parent_stack.append(node)

        except MermaidParsingError:
            raise
        except Exception as e:
            raise MermaidParsingError(
                f"Failed to parse line: {e}",
                line_number=line_num
            )

    if root is None:
        raise MermaidParsingError("No root node found")

    logger.info(f"Parsed mindmap tree: root='{root.label}', total_depth={_calculate_max_depth(root)}")
    return root


def _parse_line(line: str, line_num: int) -> MindmapNode:
    """Parse single Mermaid line into MindmapNode.

    Args:
        line: Single line from Mermaid text
        line_num: Line number for error reporting

    Returns:
        Parsed MindmapNode

    Raises:
        MermaidParsingError: If line format is invalid
    """
    # Calculate depth from leading spaces
    leading_spaces = len(line) - len(line.lstrip(' '))
    depth = leading_spaces // 2

    # Extract label and SourceID markers
    # Pattern: {indent}{label} [{sourceIds}]
    # Example: "  Introduction [P1.B1, P1.B2]"
    content = line.strip()

    # Regex to extract label and optional SourceID list
    # Pattern: label text followed by optional [P1.B1, P2.B3, ...]
    pattern = r'^(.+?)(?:\s*\[(P\d+\.B\d+(?:,\s*P\d+\.B\d+)*)\])?\s*$'
    match = re.match(pattern, content)

    if not match:
        raise MermaidParsingError(
            f"Invalid line format: '{content}'",
            line_number=line_num
        )

    label = match.group(1).strip()
    sourceid_str = match.group(2)

    # Parse SourceID list
    source_ids = []
    if sourceid_str:
        # Split by comma and strip whitespace
        source_ids = [sid.strip() for sid in sourceid_str.split(',')]

        # Validate format P\d+\.B\d+
        for sid in source_ids:
            if not re.match(r'^P\d+\.B\d+$', sid):
                raise MermaidParsingError(
                    f"Malformed SourceID: '{sid}'. Expected format: P1.B1",
                    line_number=line_num
                )

    return MindmapNode(
        label=label,
        sourceId=source_ids,
        depth=depth
    )


def validate_source_ids(tree: MindmapNode, source_map: Dict[str, Any]) -> List[str]:
    """Validate all SourceIDs exist in source_map.

    Recursively checks all nodes' sourceId lists against source_map keys.

    Args:
        tree: Root MindmapNode of tree to validate
        source_map: Source map from Phase 2 (keys are SourceIDs like "P1.B1")

    Returns:
        List of missing SourceIDs (empty list if all valid)
    """
    missing_ids = []

    def _check_node(node: MindmapNode):
        """Recursively check node and children."""
        # Check current node's SourceIDs
        for source_id in node.sourceId:
            if source_id not in source_map:
                missing_ids.append(source_id)
                logger.warning(f"Missing SourceID: {source_id} in node '{node.label}'")

        # Recursively check children
        for child in node.children:
            _check_node(child)

    _check_node(tree)

    if missing_ids:
        logger.error(f"Found {len(missing_ids)} missing SourceIDs: {missing_ids[:5]}...")
    else:
        logger.info("All SourceIDs validated successfully")

    return missing_ids


def enrich_with_source_text(tree: MindmapNode, source_map: Dict[str, Any]) -> MindmapNode:
    """Enrich mindmap tree with original source text using Phase 2 utility.

    Args:
        tree: Root MindmapNode to enrich
        source_map: Source map from Phase 2

    Returns:
        Enriched tree with sourceText populated in each node
    """
    # Convert tree to dict format for attach_original_text
    tree_dict = tree.to_dict()

    # Use Phase 2 utility to attach original text
    enriched_dict = attach_original_text(tree_dict, source_map)

    # Convert back to MindmapNode (reconstruct from dict)
    enriched_tree = _dict_to_node(enriched_dict)

    logger.info("Enriched mindmap tree with source text")
    return enriched_tree


def _dict_to_node(data: Dict[str, Any]) -> MindmapNode:
    """Convert dictionary to MindmapNode recursively.

    Args:
        data: Dictionary representation of node

    Returns:
        Reconstructed MindmapNode
    """
    # Recursively convert children
    children = []
    for child_dict in data.get('children', []):
        children.append(_dict_to_node(child_dict))

    return MindmapNode(
        label=data['label'],
        sourceId=data.get('sourceId', []),
        children=children,
        depth=data.get('depth', 0),
        sourceText=data.get('sourceText')
    )


def _calculate_max_depth(node: MindmapNode) -> int:
    """Calculate maximum depth of tree starting from node.

    Args:
        node: Root node to calculate from

    Returns:
        Maximum depth in tree
    """
    if not node.children:
        return node.depth

    return max(_calculate_max_depth(child) for child in node.children)
