# Implementation Tasks: Redesign Mindmap UX

## Phase 0: Code Cleanup (Day 1 Morning - 30 minutes)

### 0.1 Remove Obsolete Interactive Code
**Priority:** High | **Estimated Time:** 30 minutes
**Description:** Remove legacy code from previous interactive mindmap implementation that conflicts with new fixed-position architecture

**Tasks:**
- [ ] Replace `useNodesState(initialNodes)` with `useState<Node[]>(initialNodes)` in PaperReadingPage.tsx
- [ ] Replace `useEdgesState(initialEdges)` with `useState<Edge[]>(initialEdges)` in PaperReadingPage.tsx
- [ ] Remove `onNodesChange` prop from ReactFlow component
- [ ] Remove `onEdgesChange` prop from ReactFlow component
- [ ] Remove any unused callbacks tied to interactive features
- [ ] Verify imports from 'reactflow' are correct (Node, Edge, not useNodesState, useEdgesState)

**Validation:**
- [ ] Typescript compilation succeeds without errors
- [ ] No console warnings about missing props
- [ ] Mindmap still renders with nodes and edges visible
- [ ] Dragging remains disabled (attempting to drag does nothing)
- [ ] Zoom controls and node click interactions still work normally

**Rationale:**
The previous implementation used React Flow's interactive hooks (useNodesState/useEdgesState) which provide onNodesChange/onEdgesChange callbacks for handling user-initiated modifications like dragging, selecting, adding/removing nodes. Since the new design disables all interactivity and uses fixed positions, these hooks provide unnecessary complexity. Removing them simplifies the codebase, reduces bundle size (~2-3KB), and improves maintainability by eliminating code that serves no purpose in the new architecture.

---

## Phase 1: Foundation Setup (Day 1 Morning)

### 1.1 Create MindmapState Management Context
**Priority:** High | **Estimated Time:** 1 hour
**Description:** Implement state management for collapse/expand and zoom states

**Tasks:**
- [ ] Create `useMindmapState` hook in `/src/hooks/useMindmapState.ts`
  - Manage `collapsedNodes: Set<string>` state
  - Manage `zoomLevel: number` state (0.5 - 2.0)
  - Provide `toggleNodeCollapse(nodeId)` function
  - Provide `setZoomLevel(level)` function with clamping
  - Provide `resetZoom()` function

**Validation:**
- [ ] Hook successfully initializes with empty collapsed set and zoom=1.0
- [ ] toggleNodeCollapse adds/removes node IDs correctly
- [ ] setZoomLevel clamps values within range
- [ ] Hook can be used in multiple components without issues

### 1.2 Create Node Positioning Algorithm
**Priority:** High | **Estimated Time:** 2 hours
**Description:** Implement tree layout algorithm for automatic node positioning

**Tasks:**
- [ ] Create `calculateNodePositions(nodes, parentNodeId)` in `/src/lib/mindmapLayout.ts`
  - Accept flat array of MindmapNode objects
  - Return array with `x`, `y` positions added
  - Position root node at (viewportWidth/2, 100)
  - Position level 1 nodes with 200px horizontal spacing
  - Recursively position children below parents (100px vertical gap)
  - Handle balanced distribution at each level

**Validation:**
- [ ] Algorithm positions root node correctly
- [ ] Level 1 nodes are evenly distributed
- [ ] Child nodes positioned below parent nodes
- [ ] No overlapping nodes in test data (20 nodes)
- [ ] Positions are deterministic (same input = same output)

### 1.3 Create CustomNode Component
**Priority:** High | **Estimated Time:** 1.5 hours
**Description:** Build reusable node component with collapse indicator and selection states

**Tasks:**
- [ ] Create `/src/components/mindmap/CustomNode.tsx`
  - Accept node data (id, title, level, hasChildren)
  - Display node content based on level styling
  - Show collapse indicator (▶/▼) when hasChildren=true
  - Handle click to toggle collapse
  - Show selection highlight when selected
  - Hover effect with subtle background change

**Validation:**
- [ ] Component renders with correct styling for each level
- [ ] Collapse indicator appears only when hasChildren=true
- [ ] Clicking indicator calls toggleNodeCollapse
- [ ] Selection state changes border/background color
- [ ] Hover effect works on mouse over

## Phase 2: Core React Flow Integration (Day 1 Afternoon)

### 2.1 Refactor PaperReadingPage Mindmap Section
**Priority:** Critical | **Estimated Time:** 3 hours
**Description:** Replace existing React Flow implementation with new fixed-position architecture

**Tasks:**
- [ ] Backup existing `/src/pages/PaperReadingPage.tsx` mindmap code
- [ ] Remove node dragging functionality
  - Set `nodesDraggable={false}`
  - Set `nodeDragThreshold={999999}`
  - Remove drag event handlers
- [ ] Integrate `useMindmapState` hook
- [ ] Integrate node positioning algorithm
- [ ] Update `useEffect` that transforms API data to include positions

**Validation:**
- [ ] Nodes cannot be dragged (test in browser)
- [ ] Nodes render at calculated positions
- [ ] No drag-related errors in console
- [ ] Existing data loading still works

### 2.2 Implement Collapse/Expand Logic
**Priority:** High | **Estimated Time:** 2 hours
**Description:** Wire up collapse functionality to hide/show nodes and edges

**Tasks:**
- [ ] Create `getVisibleNodes(allNodes, collapsedNodes)` function
  - Filter out nodes whose ancestor is collapsed
  - Always include root node
  - Return filtered node array
- [ ] Create `getVisibleEdges(allEdges, visibleNodes, collapsedNodes)` function
  - Hide edges connected to collapsed nodes
  - Hide hierarchy edges when parent is collapsed
- [ ] Wire CustomNode collapse indicators to toggle functions
- [ ] Update edge generation to include visibility logic

**Validation:**
- [ ] Clicking collapse indicator hides child nodes
- [ ] Clicking again shows child nodes
- [ ] Edges correctly show/hide based on collapse state
- [ ] Multiple nested collapse levels work correctly
- [ ] Performance is acceptable with 50+ nodes

### 2.3 Implement Zoom Controls
**Priority:** High | **Estimated Time:** 1.5 hours
**Description:** Add zoom in/out/reset functionality to UI

**Tasks:**
- [ ] Create `/src/components/mindmap/MindmapControls.tsx`
  - Zoom In button with ChevronUp icon
  - Zoom Out button with ChevronDown icon
  - Reset button with Home icon
  - Zoom percentage display
  - Collapse All / Expand All buttons
- [ ] Add controls to PaperReadingPage above mindmap
- [ ] Wire buttons to `setZoomLevel` and `resetZoom`
- [ ] Position controls at top-right of mindmap viewport

**Validation:**
- [ ] Zoom In button increases zoom level
- [ ] Zoom Out button decreases zoom level
- [ ] Reset button returns to 100%
- [ ] Zoom level display updates correctly
- [ ] Zoom limits (50%-200%) are enforced
- [ ] Smooth transitions between zoom levels

## Phase 3: Visual Polish & Styling (Day 2 Morning)

### 3.1 Apply Minimalist Node Styling
**Priority:** Medium | **Estimated Time:** 2 hours
**Description:** Implement Google/Apple inspired minimalist design system for nodes

**Tasks:**
- [ ] Define color palette in design tokens
  - Background: white (#ffffff)
  - Borders: gray-200 (#e5e7eb), gray-300 (#d1d5db)
  - Text: gray-900, gray-700, gray-500 by level
  - Selection: blue-500 (#3b82f6)
- [ ] Update CustomNode styling based on design specifications
- [ ] Ensure consistent typography (system fonts, appropriate sizes)
- [ ] Add subtle shadows for depth (0 1px 3px rgba(0,0,0,0.1))
- [ ] Create styled-components or Tailwind classes for each node level

**Validation:**
- [ ] Root nodes have stronger border and larger font
- [ ] Sub-nodes use lighter gray background
- [ ] Typography is clean and readable
- [ ] Visual design matches Google/Apple minimalism principles
- [ ] Node styles are consistent across the tree

### 3.2 Style Edges and Connections
**Priority:** Medium | **Estimated Time:** 1 hour
**Description:** Clean, minimalist edge styling

**Tasks:**
- [ ] Set edge color to gray-400 (#9ca3af)
- [ ] Set edge width to 2px
- [ ] Use smoothstep edge type for rounded corners
- [ ] Add arrow markers at target end
- [ ] Ensure edges render below nodes

**Validation:**
- [ ] Edges are clean and unobtrusive
- [ ] Arrow markers point to child nodes correctly
- [ ] Edge thickness is consistent
- [ ] No visual artifacts or overlapping issues

### 3.3 Add Selection Visual Feedback
**Priority:** Medium | **Estimated Time:** 1 hour
**Description:** Implement hover and selection states for nodes

**Tasks:**
- [ ] Selected node: blue border (2px), light blue background tint
- [ ] Hover state: gray-50 background change
- [ ] Click animation: 150ms scale to 0.98
- [ ] Ensure selection is preserved during collapse/expand/zoom operations

**Validation:**
- [ ] Selecting node shows blue highlight
- [ ] Hovering shows subtle background change
- [ ] Multiple nodes can't be selected simultaneously
- [ ] Click animation feels responsive

## Phase 4: Interaction Enhancement (Day 2 Afternoon)

### 4.1 Click Action Implementation
**Priority:** High | **Estimated Time:** 1.5 hours
**Description:** Implement meaningful node click interactions

**Tasks:**
- [ ] Create `/src/components/mindmap/NodeContextPanel.tsx`
  - Shows selected node details: title, content, tags
  - Displays node metadata (level, children count)
  - Shows related nodes/connections
  - Position: right sidebar or bottom panel
- [ ] Wire CustomNode click to update selectedNodeId
- [ ] Update URL with selected node ID (deep linking)
- [ ] Clear selection when clicking on empty canvas

**Validation:**
- [ ] Clicking node shows details in context panel
- [ ] URL updates with node ID
- [ ] URL deep linking works (direct link to node selection)
- [ ] Clicking empty space clears selection

### 4.2 Add Global Controls
**Priority:** Medium | **Estimated Time:** 1 hour
**Description:** Implement Collapse All and Expand All functionality

**Tasks:**
- [ ] Add Collapse All button to MindmapControls
  - Collapses all nodes except root
- [ ] Add Expand All button to MindmapControls
  - Expands all nodes to show full tree
- [ ] Implement toggle animations

**Validation:**
- [ ] Collapse All hides all expandable nodes
- [ ] Expand All shows entire hierarchy
- [ ] Both buttons work correctly from any state

### 4.3 Add Keyboard Navigation
**Priority:** Low | **Estimated Time:** 1 hour
**Description:** Implement keyboard accessibility

**Tasks:**
- [ ] Add arrow key navigation between nodes
- [ ] Add Enter key for collapse/expand toggle
- [ ] Add Space key for node selection
- [ ] Add +/- keys for zoom in/out
- [ ] Ensure focus indicators are visible

**Validation:**
- [ ] Arrow keys navigate focus between nodes
- [ ] Enter toggles collapse state
- [ ] Space selects focused node
- [ ] Keyboard controls work with screen readers

## Phase 5: Testing & Validation (Day 3 Morning)

### 5.1 Manual Testing
**Priority:** High | **Estimated Time:** 1.5 hours
**Description:** Comprehensive manual testing of all features

**Test Cases:**
- [ ] Load mindmap with 20+ nodes, verify initial render
- [ ] Test node collapse/expand with nested hierarchies
- [ ] Test zoom in/out/reset at various levels
- [ ] Verify node selection and context panel
- [ ] Test drag prevention (multiple attempts from different nodes)
- [ ] Test Collapse All / Expand All
- [ ] Test rapid clicks and interactions
- [ ] Test with empty mindmap (no nodes)
- [ ] Test with very large mindmap (100+ nodes)

**Validation:**
- [ ] All features work without errors
- [ ] Console has no warnings or errors
- [ ] Performance is smooth and responsive
- [ ] Visual design matches specifications

### 5.2 Cross-browser Testing
**Priority:** Medium | **Estimated Time:** 1 hour
**Description:** Verify compatibility across target browsers

**Browsers:**
- [ ] Chrome 90+ (primary)
- [ ] Safari 14+ (Mac)
- [ ] Firefox 88+ (Windows/Mac)
- [ ] Edge 90+ (Windows)

**Validation:**
- [ ] Mindmap renders correctly in all browsers
- [ ] Interactions work consistently
- [ ] No browser-specific console errors

### 5.3 Code Review and Cleanup
**Priority:** Medium | **Estimated Time:** 1 hour
**Description:** Review code quality and remove temporary/debug code

**Tasks:**
- [ ] Review all TODO comments and either implement or create follow-up tasks
- [ ] Remove console.log statements
- [ ] Ensure consistent code style
- [ ] Add JSDoc comments to complex functions
- [ ] Verify TypeScript types are accurate
- [ ] Check for memory leaks (event listener cleanup)

**Validation:**
- [ ] No debug console.log statements remain
- [ ] Code passes linter (pnpm lint)
- [ ] TypeScript compilation succeeds
- [ ] No obvious memory leaks

## Phase 6: Documentation & Handoff (Day 3 Afternoon)

### 6.1 Update User Documentation
**Priority:** Low | **Estimated Time:** 1 hour
**Description:** Document new mindmap features for users

**Tasks:**
- [ ] Create user guide for new mindmap interactions
- [ ] Document keyboard shortcuts
- [ ] Add tooltips or onboarding hints

**Validation:**
- [ ] Documentation is clear and accurate
- [ ] Screenshots show new interface

### 6.2 Update Developer Documentation
**Priority:** Low | **Estimated Time:** 1 hour
**Description:** Document architecture for future developers

**Tasks:**
- [ ] Add code comments explaining key algorithms
- [ ] Document component hierarchy in README
- [ ] Add notes about performance considerations

**Validation:**
- [ ] Another developer can understand the architecture
- [ ] README includes mindmap section

## Risk Mitigation

### Blocker: React Flow Limitations
**Risk:** React Flow may not support all desired customizations
**Mitigation:**
- Maintain fallback to previous implementation if needed
- Consider alternative libraries (d3, echarts) as last resort
- Document React Flow limitations clearly

### Technical Debt: Performance with Large Maps
**Risk:** Mindmap may become slow with 200+ nodes
**Mitigation:**
- Implement lazy loading of node details
- Consider virtualization for extremely large maps
- Add performance benchmarks

### Scope Creep: Additional Feature Requests
**Risk:** Stakeholders may request additional changes during implementation
**Mitigation:**
- Lock requirements after Phase 1 approval
- Document change requests for future iterations
- Focus on MVP (Phase 1-3), enhance later (Phase 4-6)

## Dependencies

### External Libraries
- React Flow v11.10+ (minimum version for features used)
- Lucide React (icons for controls)
- TailwindCSS 3.4+ (styling)

### Internal Dependencies
- `/src/lib/api.ts` (API client - no changes needed)
- `/src/types/mindmap.ts` (type definitions - may extend)
- Backend mindmap endpoints (no changes needed)
