# Spec: Collapsible Nodes

## ADDED Requirements

### Requirement: Node collapse indicator visibility
**Reason**: Visual indicator informs users that interaction is possible

The system SHALL display collapse/expand indicators (▶/▼) on nodes that have children.

#### Scenario: Node shows collapse indicator

- **GIVEN** a node with one or more child nodes
- **WHEN** the node is rendered
- **THEN** display ▼ (down triangle) when node is expanded
- **OR** display ▶ (right triangle) when node is collapsed
- **AND** do not show any indicator for leaf nodes (nodes without children)

**Implementation Details:**
- Position indicator at top-right of node (8px padding)
- Use ChevronDown/ChevronRight icons from lucide-react
- Color: gray-600 (#4b5563)
- Size: 12px x 12px
- Clickable area: 24px x 24px (minimum touch target)

---

### Requirement: Collapse node to hide descendants
**Reason**: Progressive disclosure helps users focus on relevant sections

The system SHALL hide all descendant nodes when a parent node is collapsed.

#### Scenario: Collapse operation hides child nodes

- **GIVEN** an expanded node with 5 direct children and 20 total descendants
- **WHEN** user clicks the collapse indicator (▶)
- **THEN** all child nodes at all levels should be hidden from view
- **AND** all edges connecting to those nodes should be hidden
- **AND** the indicator should change from ▼ to ▶

**Implementation Details:**
- Create collapsedNodes: Set<string> state
- Create toggleNodeCollapse(nodeId: string) function
- When collapsing, add nodeId and all descendant IDs to collapsedNodes
- Filter node array based on collapse state before rendering
- Use slide-up animation (200ms ease-out) when hiding nodes

---

### Requirement: Expand node to reveal immediate children
**Reason**: Users can drill down into hierarchy as needed

The system SHALL reveal immediate child nodes when a parent node is expanded.

#### Scenario: Expand operation shows child nodes

- **GIVEN** a collapsed node with 3 direct children (each with their own subtrees)
- **WHEN** user clicks the expand indicator (▶)
- **THEN** direct children should become visible
- **AND** edges connecting to those children should be shown
- **BUT** grandchildren should remain collapsed if they were previously collapsed
- **AND** the indicator should change from ▶ to ▼

**Implementation Details:**
- Remove nodeId from collapsedNodes set
- Do NOT remove descendant IDs (preserve their collapse state)
- Use slide-down animation (200ms ease-out) when revealing nodes
- Update edge visibility to match new node visibility

---

### Requirement: Nested collapse state preservation
**Reason**: Users mental model of expanded/collapsed sections should be preserved

The system SHALL preserve the collapse state of child nodes when their parent is collapsed and later re-expanded.

#### Scenario: Collapse state preserved across operations

- **GIVEN** a collapsed node A with expanded child B (which has collapsed child C)
- **WHEN** user expands node A
- **THEN** node B should be visible and expanded
- **AND** node C should remain collapsed
- **WHEN** user collapses node A
- **AND** expands node A again later
- **THEN** node B should still be expanded
- **AND** node C should still be collapsed

**Implementation Details:**
- Store only the direct nodeId in collapsedNodes set
- Do NOT automatically manage descendant state
- Separate function to get descendant IDs for UI updates
- Maintain independent state for each node's collapse status

---

### Requirement: Global collapse all control
**Reason**: Quick way to reset to overview state

The system SHALL provide a Collapse All control that collapses all nodes except the root node.

#### Scenario: Collapse All operation

- **GIVEN** a fully expanded mindmap
- **WHEN** user clicks Collapse All button
- **THEN** all nodes except the root node should be hidden
- **AND** root node should show collapsed indicator (▶)

**Implementation Details:**
- Add Collapse All button to MindmapControls
- On click, iterate through all nodes and add to collapsedNodes
- Exempt root node (level 1) from collapse

---

### Requirement: Global expand all control
**Reason**: Quick way to see complete mindmap hierarchy

The system SHALL provide an Expand All control that reveals all nodes at all levels of the hierarchy.

#### Scenario: Expand All operation

- **GIVEN** a fully collapsed mindmap
- **WHEN** user clicks Expand All button
- **THEN** all nodes at all levels should become visible
- **AND** all nodes with children should show expanded indicator (▼)

**Implementation Details:**
- Add Expand All button to MindmapControls
- On click, clear collapsedNodes set completely
- All nodes render based on their original hierarchy

---

