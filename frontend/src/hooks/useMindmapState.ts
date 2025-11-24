import { useState, useCallback } from 'react';

/**
 * Custom hook for managing mindmap state
 * - collapsedNodes: Set of node IDs that are collapsed
 * - zoomLevel: Current zoom level (0.5 - 2.0)
 */
export const useMindmapState = () => {
  // Track which nodes are collapsed
  const [collapsedNodes, setCollapsedNodesInternal] = useState<Set<string>>(new Set());

  // Track zoom level (0.5 = 50%, 1.0 = 100%, 2.0 = 200%)
  const [zoomLevel, setZoomLevel] = useState<number>(1.0);

  // Min/max zoom constraints
  const minZoom = 0.2;
  const maxZoom = 2.5;
  const zoomStep = 0.15;

  /**
   * Toggle node collapse/expand state
   * @param nodeId - The ID of the node to toggle
   */
  const toggleNodeCollapse = useCallback((nodeId: string) => {
    setCollapsedNodesInternal(prev => {
      const next = new Set(prev);
      if (next.has(nodeId)) {
        // Expand: remove from collapsed set
        next.delete(nodeId);
      } else {
        // Collapse: add to collapsed set
        next.add(nodeId);
      }
      return next;
    });
  }, []);

  /**
   * Set zoom level with clamping to min/max bounds
   * @param level - The desired zoom level
   */
  const setZoom = useCallback((level: number) => {
    setZoomLevel(prev => {
      const newLevel = Math.max(minZoom, Math.min(maxZoom, level));
      return newLevel;
    });
  }, []);

  /**
   * Increase zoom by one step
   */
  const zoomIn = useCallback(() => {
    setZoom(zoomLevel + zoomStep);
  }, [setZoom, zoomLevel]);

  /**
   * Decrease zoom by one step
   */
  const zoomOut = useCallback(() => {
    setZoom(zoomLevel - zoomStep);
  }, [setZoom, zoomLevel]);

  /**
   * Reset zoom to 100%
   */
  const resetZoom = useCallback(() => {
    setZoom(1.0);
  }, [setZoom]);

  /**
   * Check if a node is collapsed
   * @param nodeId - The ID of the node to check
   * @returns true if the node is collapsed, false otherwise
   */
  const isCollapsed = useCallback((nodeId: string) => {
    return collapsedNodes.has(nodeId);
  }, [collapsedNodes]);

  /**
   * Collapse all nodes (add all to collapsed set)
   */
  const collapseAll = useCallback(() => {
    return (nodeIds: string[]) => {
      setCollapsedNodesInternal(new Set(nodeIds));
    };
  }, []);

  /**
   * Expand all nodes (clear collapsed set)
   */
  const expandAll = useCallback(() => {
    setCollapsedNodesInternal(new Set());
  }, []);

  /**
   * Set collapsed nodes directly
   * @param nodes - Set of node IDs that should be collapsed
   */
  const setCollapsedNodes = useCallback((value: Set<string> | ((prev: Set<string>) => Set<string>)) => {
    setCollapsedNodesInternal(prev => {
      if (typeof value === 'function') {
        return (value as (p: Set<string>) => Set<string>)(prev);
      }
      return value;
    });
  }, []);

  return {
    // State
    collapsedNodes,
    zoomLevel,

    // State setters
    setCollapsedNodes,

    // Actions
    toggleNodeCollapse,
    setZoom,
    zoomIn,
    zoomOut,
    resetZoom,
    isCollapsed,
    collapseAll,
    expandAll,

    // Constants
    minZoom,
    maxZoom,
    zoomStep,
  };
};
