# Technical Design: Mindmap UX Redesign

## Architecture Overview

### Component Hierarchy
```
PaperReadingPage (container)
├── MindmapControls (toolbar: zoom, expand/collapse all)
├── ReactFlowCanvas (visualization layer)
│   ├── CustomNode (individual node component)
│   │   ├── NodeContent (text/content display)
│   │   ├── CollapseIndicator (+/- icon)
│   │   └── SelectionHighlight
│   └── CustomEdge (connection lines)
├── NodeContextPanel (selected node details)
└── ZoomIndicator (current zoom level)
```

## Core Implementation Strategy

### 1. Fixed Node Positions
**Problem:** React Flow defaults to draggable nodes
**Solution:** Override node interaction handlers and use controlled positioning

**Implementation:**
```typescript
// In ReactFlow component
nodeDragThreshold={999999} // Extremely high threshold prevents dragging
onNodeDragStart={() => {}} // No-op handler
nodesDraggable={false} // Explicitly disable dragging
```

**Positioning Algorithm:**
- Use hierarchical tree layout (top-down)
- Root node at center top (x: 50%, y: 100px)
- Level 1 nodes: distributed horizontally with 200px spacing
- Level 2+ nodes: recursively positioned below parents
- Minimum node spacing: 150px horizontal, 100px vertical

### 2. Node Collapse/Expand System

**State Management:**
```typescript
// In PaperReadingPage
const [collapsedNodes, setCollapsedNodes] = useState<Set<string>>(new Set());

// Collapse logic
const toggleNodeCollapse = (nodeId: string) => {
  setCollapsedNodes(prev => {
    const next = new Set(prev);
    if (next.has(nodeId)) {
      next.delete(nodeId);
    } else {
      next.add(nodeId);
      // Also collapse all descendants
      getDescendantNodes(nodeId).forEach(descId => next.add(descId));
    }
    return next;
  });
};
```

**Visual Indicators:**
- Show ▼ (down triangle) when node is expanded and has children
- Show ▶ (right triangle) when node is collapsed and has children
- No indicator for leaf nodes
- Position: absolute top-right of node (8px padding)

**Edge Visibility Logic:**
- When parent is collapsed, all edges to its children are hidden
- When parent is expanded, edges to children are shown (unless child is also collapsed)

### 3. Zoom Control System

**Zoom State:**
```typescript
const [zoomLevel, setZoomLevel] = useState(1.0); // 1.0 = 100%
const minZoom = 0.5; // 50%
const maxZoom = 2.0; // 200%
const zoomStep = 0.1; // 10% increments
```

**Zoom Controls:**
- Zoom In button (+ icon): increases zoom by zoomStep
- Zoom Out button (- icon): decreases zoom by zoomStep
- Reset button (⌂ icon): returns to zoomLevel = 1.0
- Level indicator: "120%" text display

**Implementation using React Flow:**
```typescript
<ReactFlow
  zoomOnScroll={true}
  zoomOnPinch={true}
  zoomOnDoubleClick={false}
  defaultZoom={1}
  minZoom={0.5}
  maxZoom={2}
  onMove={(_, { zoom }) => setZoomLevel(zoom)}
>
```

### 4. Click Interaction Model

**Node Click Behavior:**
```typescript
const onNodeClick = (event: React.MouseEvent, node: Node) => {
  event.stopPropagation();

  // Toggle selection
  if (selectedNodeId === node.id) {
    setSelectedNodeId(null);
  } else {
    setSelectedNodeId(node.id);
    // Additional actions:
    // - Show node details in side panel
    // - Highlight related nodes and edges
    // - Update URL with node ID for deep linking
  }
};
```

**Visual Feedback:**
- Selected node: blue border (2px), light blue background tint
- Hover state: subtle background color change (gray-50)
- Click animation: brief scale transform (0.98) for tactile feedback

### 5. Minimalist Visual Design

**Node Styling:**
```typescript
// Node styling based on level
const nodeStyles = {
  root: {
    background: '#ffffff',
    border: '2px solid #e5e7eb', // gray-200
    borderRadius: '12px',
    padding: '16px 20px',
    fontSize: '18px',
    fontWeight: 600,
    boxShadow: '0 1px 3px rgba(0, 0, 0, 0.1)',
  },
  main: {
    background: '#ffffff',
    border: '1px solid #e5e7eb',
    borderRadius: '8px',
    padding: '12px 16px',
    fontSize: '16px',
    fontWeight: 500,
  },
  sub: {
    background: '#f9fafb', // gray-50
    border: '1px solid #d1d5db', // gray-300
    borderRadius: '6px',
    padding: '8px 12px',
    fontSize: '14px',
    fontWeight: 400,
  }
};
```

**Edge Styling:**
- Color: #9ca3af (cool gray)
- Width: 2px
- Type: smoothstep (rounded corners)
- No animation for hierarchy edges
- Subtle animation for cross-reference edges (if applicable)

**Typography:**
- Font family: System-ui, -apple-system, BlinkMacSystemFont
- Monochrome palette: gray-900, gray-700, gray-500
- Generous whitespace: minimum 16px padding around content

**Color Palette:**
- Background: #ffffff
- Nodes: white with gray borders
- Edges: #9ca3af
- Selection: #3b82f6 (blue-500)
- Collapse indicator: #4b5563 (gray-600)

## Code Cleanup Strategy

### Obsolete Code To Remove

After implementing the new fixed-position architecture, the following legacy code should be removed:

**1. Interactive State Management Hooks**
```typescript
// REMOVE: React Flow's interactive state hooks
- useNodesState(initialNodes)  // Provides onNodesChange callback
- useEdgesState(initialEdges)  // Provides onEdgesChange callback

// REPLACE WITH: Simple useState hooks
+ useState<Node[]>(initialNodes)
+ useState<Edge[]>(initialEdges)
```

**Rationale:** useNodesState and useEdgesState are designed for interactive applications where nodes can be dragged, selected, and modified by the user. The hooks automatically generate onNodesChange/onEdgesChange handlers for these interactions. Since we're disabling all user interactions and using fixed positions, these hooks provide unnecessary functionality and add complexity.

**2. Change Event Handlers**
```typescript
// REMOVE: Change callback props from ReactFlow component
- onNodesChange={onNodesChange}
- onEdgesChange={onEdgesChange}

// These are returned by useNodesState/useEdgesState and handle:
// - Node dragging
// - Node selection
// - Node adding/removing
// - Edge modifications
```

**Rationale:** The onNodesChange and onEdgesChange callbacks are designed to handle user-initiated changes to the graph. Since we're disabling interactivity, these callbacks will never be triggered by meaningful user actions. Removing them reduces bundle size and improves code clarity.

**3. Drag-Related Configuration**
```typescript
// REMOVE/UPDATE: Already addressed by adding disable props
// The following props should be added to ReactFlow:
+ nodesDraggable={false}
+ nodeDragThreshold={999999}
+ onNodeDragStart={() => {}}
```

**Impact Assessment:**
- **Bundle Size:** Small reduction (~2-3KB) by removing unused hooks
- **Performance:** Minor improvement from fewer event listeners
- **Maintainability:** Significant improvement - simpler code, less indirection
- **Test Coverage:** Reduction in test surface area (fewer edge cases to test)

**Verification Steps:**
1. After removal, verify nodes still render in correct positions
2. Confirm dragging is disabled (attempt to drag nodes should do nothing)
3. Ensure zoom and collapse/expand functionality still works
4. Check that node clicks still trigger selection (not drag)
5. Verify no console errors about missing props

## Data Flow

### Initial Load Flow
1. PaperReadingPage mounts with paper_id
2. Fetch mindmap nodes from `/mindmap/{paper_id}/nodes`
3. Fetch mindmap arrows from `/mindmap/{paper_id}/arrows`
4. Transform API data to React Flow format
5. Calculate initial node positions using layout algorithm
6. Render ReactFlow with nodes and edges

### User Interaction Flow
1. User clicks collapse indicator on node
2. toggleNodeCollapse updates collapsedNodes state
3. Recalculate visible nodes and edges
4. React re-renders with updated node/edge visibility
5. Smooth animation transition (300ms ease-out)

### Zoom Interaction Flow
1. User clicks zoom control button
2. Zoom level state updates
3. ReactFlow viewport animates to new zoom level
4. Zoom indicator updates to show new percentage

## Performance Considerations

### Large Mindmap Optimization (>100 nodes)
1. **Virtual Rendering:** React Flow handles this automatically with viewport culling
2. **Memoization:** Use React.memo for CustomNode component
3. **Selective Updates:** Only update nodes affected by collapse/expand operations
4. **Debounced User Actions:** Debounce rapid zoom/click interactions (150ms)

### Memory Management
- Clean up event listeners on component unmount
- Reset all state when paper_id changes
- Avoid storing full node data in multiple states

## Testing Strategy

### Unit Tests
- Node positioning algorithm correctness
- Collapse/expand state management
- Zoom level calculations
- Edge visibility logic

### Integration Tests
- Full user flow: load → click node → collapse → zoom → select
- Interaction with side panel
- URL deep linking with selected node

### Visual Regression Tests
- Node styling at different levels
- Collapse indicator states
- Selection/hover states
- Zoom rendering at different levels

## Browser Compatibility
- Chrome 90+ (primary)
- Safari 14+ (WebKit)
- Firefox 88+ (Gecko)
- Edge 90+ (Chromium)

## Accessibility (a11y)
- Keyboard navigation between nodes (Arrow keys)
- Enter key toggles collapse/expand
- Space key selects node
- Zoom controls accessible via keyboard
- ARIA labels for screen readers
- Focus indicators visible
- Color contrast meets WCAG AA standards

## Future Enhancements (Out of Scope)
- Search within mindmap
- Filter nodes by tag/keyword
- Export mindmap as image
- Node editing capabilities
- Collaborative editing
- Animation customizations
