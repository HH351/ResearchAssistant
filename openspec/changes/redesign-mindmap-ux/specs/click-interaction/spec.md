# Spec: Click Interaction

## ADDED Requirements

### Requirement: Clicking a node selects it and shows contextual information
**Reason**: Nodes should be interactive to show details without dragging

The system SHALL allow users to select nodes by clicking on them, displaying visual selection feedback and showing node details in a context panel.

#### Scenario: Node click selection

- **GIVEN** a mindmap with multiple visible nodes
- **WHEN** user clicks on a node
- **THEN** the node should be visually highlighted as selected
- **AND** node details should appear in context panel
- **AND** URL should update to include selected node ID

**Implementation Details:**
- Show blue border (2px solid blue-500) when selected
- Add light blue background tint (blue-50)
- Create NodeContextPanel component for right sidebar
- Only one node can be selected at a time
- Update URL: /paper/{paperId}/mindmap#node-{nodeId}

---

### Requirement: Clicking on empty canvas area should clear selection
**Reason**: Intuitive way to dismiss selection and focus on whole mindmap

The system SHALL clear node selection when the user clicks on empty canvas area.

#### Scenario: Deselect node by clicking empty space

- **GIVEN** a node is currently selected
- **WHEN** user clicks on empty area of canvas (not on a node or edge)
- **THEN** selection should be cleared
- **AND** context panel should hide or show generic info
- **AND** URL should update to remove node hash

**Implementation Details:**
- Add onPaneClick handler to ReactFlow component
- Clear selectedNodeId state
- Animate context panel slide-out

---

### Requirement: Clicking collapse/expand indicator should not select node
**Reason**: Separate interactions for different purposes

The system SHALL prevent node selection when the user clicks on the collapse/expand indicator, treating it as a separate interaction.

#### Scenario: Collapse indicator click handling

- **GIVEN** a node with children showing collapse indicator
- **WHEN** user clicks the collapse indicator (▶ or ▼)
- **THEN** node should not be selected
- **BUT** node should collapse/expand as expected
- **AND** click event should not bubble to node handler

**Implementation Details:**
- Add event.stopPropagation() in collapse indicator click handler
- Use separate onClick handler for indicator vs node body
- Indicator should be positioned outside node click area for clarity

---

### Requirement: Nodes should provide visual feedback on hover
**Reason**: Interactive affordance helps users understand nodes are clickable

The system SHALL provide visual hover feedback on nodes to indicate interactivity.

#### Scenario: Node hover feedback

- **GIVEN** a mindmap with visible nodes
- **WHEN** user hovers mouse cursor over a node
- **THEN** node background should change to gray-50 (#f9fafb)
- **AND** cursor should change to pointer
- **AND** subtle scale transform (1.02) can indicate interactivity

**Implementation Details:**
- Use CSS :hover pseudo-class for styling
- Apply transition: 150ms ease-out
- Ensure hover effect doesn't interfere with selection state
- Remove effect when cursor leaves node

---

### Requirement: Node should animate when clicked to provide tactile feedback
**Reason**: Animation confirms user interaction was registered

The system SHALL provide brief animation feedback when a node is clicked to confirm user interaction.

#### Scenario: Click animation feedback

- **GIVEN** a visible node
- **WHEN** user clicks on node
- **THEN** node should briefly scale to 0.98 for 150ms
- **AND** then return to normal scale
- **AND** animation should complete before selection logic executes

**Implementation Details:**
- Use CSS transform with transition
- Trigger animation before updating state
- Use animationend event to trigger selection logic
- Keep animation subtle (not distracting)

---

### Requirement: Node selection should be preserved when zooming
**Reason**: Zooming is for viewing detail, shouldn't reset user context

The system SHALL preserve node selection state during zoom operations.

#### Scenario: Selected node persistence during zoom

- **GIVEN** a node is selected
- **WHEN** user zooms in or out
- **THEN** the node should remain selected
- **AND** selection styling should scale appropriately
- **AND** context panel should remain visible

**Implementation Details:**
- Selection state is independent of zoom level
- Scale selection border width inversely to zoom (border stays visually same width)
- Maintain selectedNodeId state during zoom operations

---

### Requirement: Show detailed information about selected node
**Reason**: Mindmap nodes have metadata users may want to examine

The system SHALL display a context panel with detailed information about the selected node.

#### Scenario: Node details context panel

- **GIVEN** a node is selected
- **THEN** NodeContextPanel should show:
  - Node title (primary heading)
  - Node content/body text
  - Node tags (if any)
  - Node metadata level, number of children, page number
  - Related nodes (if applicable)
  - Bounding box coordinates (for debugging)

**Implementation Details:**
- Use slide-in animation from right (300ms ease-out)
- Panel width: 320px
- If node has no additional details beyond title, show message: "No additional details available"
- Include "Clear Selection" button at top of panel

---

### Requirement: URL should reflect selected node for bookmarking and sharing
**Reason**: Direct links to specific nodes enable better collaboration

The system SHALL update the URL to include the selected node ID, enabling deep linking and bookmarking of specific nodes.

#### Scenario: Deep linking to selected node

- **GIVEN** a node with ID "node_42" is selected
- **THEN** URL should include hash: #node-node_42
- **WHEN** user bookmarks or shares this URL
- **AND** another user opens the URL
- **THEN** mindmap should load with node_42 selected
- **AND** viewport should scroll to make node visible

**Implementation Details:**
- Use URL hash fragment for node ID
- On mount, read hash and select corresponding node
- Update hash on node selection
- Remove hash on deselection
- Use smooth scroll into view

---

### Requirement: Hovering over node for 1 second should show tooltip with content preview
**Reason**: Users can quickly scan content without selecting node

The system SHALL show a tooltip with content preview when a node is hovered for 1 second.

#### Scenario: Quick node content preview

- **GIVEN** a node with long content (100+ characters)
- **WHEN** user hovers cursor over node for 1000ms
- **THEN** tooltip should appear above node
- **AND** tooltip should show first 80 characters of content
- **AND** tooltip should include "..." if content is longer

**Implementation Details:**
- Use Radix UI Tooltip or similar
- Debounce hover trigger (800ms to show)
- Hide tooltip when cursor leaves node
- Position tooltip to not obstruct other nodes

---

### Requirement: Arrow keys should navigate focus between nodes
**Reason**: Accessibility requirement and power user convenience

The system SHALL support keyboard navigation between nodes using arrow keys.

#### Scenario: Keyboard navigation between nodes

- **GIVEN** a node is focused
- **WHEN** user presses ArrowRight key
- **THEN** focus should move to next sibling node to the right
- **WHEN** user presses ArrowDown key
- **THEN** focus should move to first child node
- **WHEN** user presses ArrowUp key
- **THEN** focus should move to parent node
- **AND** focused node should show focus ring
- **AND** pressing Enter should select focused node

**Implementation Details:**
- Add tabIndex to nodes for focusability
- Create spatial navigation algorithm for arrow keys
- Show blue focus ring when node is focused
- Support Shift+Arrow keys for faster navigation

---

### Requirement: Allow selecting multiple nodes with modifier key
**Reason**: Users may want to compare or group nodes

The system SHALL support multi-selection of nodes using Ctrl/Cmd key.

#### Scenario: Multi-node selection with Ctrl/Cmd click

- **GIVEN** two nodes are visible: "Introduction" and "Methodology"
- **WHEN** user clicks "Introduction" node
- **AND** user holds Ctrl key and clicks "Methodology" node
- **THEN** both nodes should be selected
- **AND** context panel should show comparison view

**Implementation Details:**
- Support Ctrl/Cmd+Click for multi-selection
- Show "2 nodes selected" in context panel
- Provide bulk actions (collapse selected, export selected, etc.)
- Show union of node details in panel

---
