import type { MindmapNode } from './api';

const LEVEL_SPACING = 380;
const SIBLING_GAP = 1;
const NODE_BASE_HEIGHT = 90;
const ROOT_GAP = 50;
const ROOT_START_Y = 90;
const MIN_ROOT_OFFSET = 80;
const MAX_ROOT_OFFSET = 220;

const getNodeId = (node: MindmapNode) => node.node_id || node.id;

/**
 * Calculate hierarchical tree layout positions for mindmap nodes (Left-to-Right)
 * Ensures deterministic multi-root placement with clean spacing.
 */
export const calculateNodePositions = (
  nodes: MindmapNode[],
  viewportWidth: number = 1200
): (MindmapNode & { position: { x: number; y: number } })[] => {
  if (nodes.length === 0) {
    return [];
  }

  const { nodeByCanonicalId, resolveId } = buildGraphHelpers(nodes);
  const childrenByParent = buildChildrenMap(nodes, resolveId);
  const subtreeHeights = new Map<string, number>();
  const positions = new Map<string, { x: number; y: number }>();
  const placed = new Set<string>();

  const rootOffsetX = Math.min(
    MAX_ROOT_OFFSET,
    Math.max(MIN_ROOT_OFFSET, viewportWidth * 0.08)
  );

  const getSubtreeHeight = (nodeId: string): number => {
    if (subtreeHeights.has(nodeId)) {
      return subtreeHeights.get(nodeId)!;
    }

    const children = childrenByParent.get(nodeId) || [];
    if (children.length === 0) {
      subtreeHeights.set(nodeId, NODE_BASE_HEIGHT);
      return NODE_BASE_HEIGHT;
    }

    const totalChildHeight = children.reduce((sum, child) => {
      return sum + getSubtreeHeight(getNodeId(child));
    }, 0);

    const spacing = Math.max(0, (children.length - 1) * SIBLING_GAP);
    const height = Math.max(NODE_BASE_HEIGHT, totalChildHeight + spacing);
    subtreeHeights.set(nodeId, height);
    return height;
  };

  const positionNode = (nodeId: string, depth: number, centerY: number) => {
    if (placed.has(nodeId)) return;
    const node = nodeByCanonicalId.get(nodeId);
    if (!node) return;

    positions.set(nodeId, {
      x: rootOffsetX + depth * LEVEL_SPACING,
      y: centerY,
    });
    placed.add(nodeId);

    const children = childrenByParent.get(nodeId) || [];
    if (children.length === 0) {
      return;
    }

    const totalChildHeight = children.reduce((sum, child) => {
      return sum + getSubtreeHeight(getNodeId(child));
    }, 0);
    const spacing = Math.max(0, (children.length - 1) * SIBLING_GAP);
    let cursorY = centerY - (totalChildHeight + spacing) / 2;

    children.forEach(child => {
      const childId = getNodeId(child);
      const childHeight = getSubtreeHeight(childId);
      const childCenter = cursorY + childHeight / 2;
      positionNode(childId, depth + 1, childCenter);
      cursorY += childHeight + SIBLING_GAP;
    });
  };

  const roots = determineRoots(nodes, nodeByCanonicalId, resolveId);
  let cursorY = ROOT_START_Y;

  const placeRoot = (root: MindmapNode) => {
    const rootId = getNodeId(root);
    const height = getSubtreeHeight(rootId);
    const center = cursorY + height / 2;
    positionNode(rootId, 0, center);
    cursorY += height + ROOT_GAP;
  };

  if (roots.length === 0 && nodes.length > 0) {
    placeRoot(nodes[0]);
  } else {
    roots.forEach(placeRoot);
  }

  // Ensure orphan clusters still get coordinates
  nodes.forEach(node => {
    const nodeId = getNodeId(node);
    if (!positions.has(nodeId)) {
      const height = getSubtreeHeight(nodeId);
      const center = cursorY + height / 2;
      positionNode(nodeId, 0, center);
      cursorY += height + ROOT_GAP;
    }
  });

  return nodes.map(node => {
    const nodeId = getNodeId(node);
    const position = positions.get(nodeId) ?? {
      x: rootOffsetX,
      y: cursorY,
    };

    return {
      ...node,
      position,
    };
  });
};

/**
 * Get all visible nodes after applying collapse state
 */
export const getVisibleNodes = (
  allNodes: MindmapNode[],
  collapsedNodes: Set<string>
): MindmapNode[] => {
  if (allNodes.length === 0) {
    return [];
  }

  const { nodeByCanonicalId, resolveId } = buildGraphHelpers(allNodes);
  const collapsedSet = new Set<string>();

  collapsedNodes.forEach(id => {
    const normalizedId = resolveId(id);
    if (normalizedId) {
      collapsedSet.add(normalizedId);
    }
  });

  const isVisible = (node: MindmapNode) => {
    let parentKey = resolveId(node.parent_node_id);
    while (parentKey) {
      if (collapsedSet.has(parentKey)) {
        return false;
      }
      const parentNode = nodeByCanonicalId.get(parentKey);
      if (!parentNode) {
        break;
      }
      parentKey = resolveId(parentNode.parent_node_id);
    }
    return true;
  };

  return allNodes.filter(isVisible);
};

/**
 * Get all descendants of a node
 */
export const getDescendantIds = (
  nodeId: string,
  allNodes: MindmapNode[]
): string[] => {
  if (allNodes.length === 0) {
    return [];
  }

  const { resolveId } = buildGraphHelpers(allNodes);
  const startId = resolveId(nodeId) || nodeId;

  const descendants: string[] = [];
  const queue = [startId];

  while (queue.length > 0) {
    const currentId = queue.shift()!;
    allNodes.forEach(node => {
      const parentKey = resolveId(node.parent_node_id);
      if (parentKey === currentId) {
        const childId = getNodeId(node);
        descendants.push(childId);
        queue.push(childId);
      }
    });
  }

  return descendants;
};

const buildGraphHelpers = (nodes: MindmapNode[]) => {
  const canonicalLookup = new Map<string, string>();
  const nodeByCanonicalId = new Map<string, MindmapNode>();

  nodes.forEach(node => {
    const canonicalId = getNodeId(node);
    nodeByCanonicalId.set(canonicalId, node);
    canonicalLookup.set(node.id, canonicalId);
    if (node.node_id) {
      canonicalLookup.set(node.node_id, canonicalId);
    }
  });

  const resolveId = (rawId?: string | null) => {
    if (!rawId) return null;
    return canonicalLookup.get(rawId) || rawId;
  };

  return { nodeByCanonicalId, resolveId };
};

const buildChildrenMap = (
  nodes: MindmapNode[],
  resolveId: (rawId?: string | null) => string | null
) => {
  const childrenByParent = new Map<string, MindmapNode[]>();

  nodes.forEach(node => {
    const parentKey = resolveId(node.parent_node_id);
    if (!parentKey) {
      return;
    }
    if (!childrenByParent.has(parentKey)) {
      childrenByParent.set(parentKey, []);
    }
    childrenByParent.get(parentKey)!.push(node);
  });

  childrenByParent.forEach(children => {
    children.sort((a, b) => (a.order_index ?? 0) - (b.order_index ?? 0));
  });

  return childrenByParent;
};

const determineRoots = (
  nodes: MindmapNode[],
  nodeByCanonicalId: Map<string, MindmapNode>,
  resolveId: (rawId?: string | null) => string | null
) => {
  return nodes
    .filter(node => {
      const parentKey = resolveId(node.parent_node_id);
      return !parentKey || !nodeByCanonicalId.has(parentKey);
    })
    .sort((a, b) => {
      const levelDiff = (a.level ?? 1) - (b.level ?? 1);
      if (levelDiff !== 0) {
        return levelDiff;
      }
      return (a.order_index ?? 0) - (b.order_index ?? 0);
    });
};
