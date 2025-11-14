# Spec: Fixed Node Positioning

## ADDED Requirements

### Requirement: Disable node dragging to maintain layout integrity
**Reason**: Dragging nodes destroys the logical tree layout and makes the mindmap less readable for academic reading workflows

The system SHALL prevent users from dragging nodes from their calculated positions.

#### Scenario: Node dragging is disabled

- **GIVEN** a mindmap is rendered on the PaperReadingPage
- **WHEN** a user attempts to click and drag any node
- **THEN** the node should remain in its fixed position
- **AND** no drag preview or movement should occur

**Implementation Details:**
- Set nodesDraggable=false on ReactFlow component
- Set nodeDragThreshold=999999 to prevent drag initiation
- Override onNodeDragStart with no-op handler
- Ensure nodesDraggable prop cannot be overridden by user interactions

---

### Requirement: Calculate hierarchical tree layout automatically
**Reason**: Consistent positioning enables users to understand hierarchy at a glance

The system SHALL automatically calculate hierarchical tree layout positions for all nodes based on their depth in the hierarchy.

#### Scenario: Automatic position calculation

- **GIVEN** mindmap node data is loaded from the API
- **WHEN** nodes are transformed for React Flow
- **THEN** each node should receive x and y coordinates based on:
  - Level in hierarchy (depth from root)
  - Position among siblings
  - Vertical spacing: 100px between levels
  - Horizontal spacing: 200px between siblings
- **AND** root node should be positioned at viewport center top

**Implementation Details:**
- Create calculateNodePositions(nodes: MindmapNode[]): MindmapNodeWithPosition[] function
- Position root at (viewportWidth/2, 100)
- Distribute level 1 nodes horizontally with equal spacing
- Position each child centered below parent's position
- Ensure no node overlap with minimum 50px padding

---

### Requirement: Handle node repositioning on window resize
**Reason**: Responsive design ensures mindmap remains centered and readable

The system SHALL recalculate node positions when the browser viewport is resized to maintain centered layout.

#### Scenario: Window resize triggers recalculation

- **GIVEN** mindmap is rendered at viewport width 1200px
- **WHEN** viewport is resized to 800px
- **THEN** node positions should recalculate to fit new viewport
- **AND** root node should remain centered

**Implementation Details:**
- Add window resize event listener
- Debounce resize handler (150ms)
- Recalculate positions when dimensions change
- Use ReactFlow's fitView after recalculation

---

### Requirement: Load mindmap with automatic positioning
**Reason**: Change from manual positioning to automatic layout

The system SHALL use automatically calculated positions for all mindmap nodes instead of using positions from the API.

#### Scenario: API data transformed with positions

- **GIVEN** mindmap node data from /mindmap/{paper_id}/nodes
- **WHEN** transforming data for React Flow
- **THEN** include x and y from layout algorithm
- **AND** remove any existing position data from API

---

