# Spec: Code Cleanup

## REMOVED Requirements

### Requirement: Remove interactive state management hooks
**Reason**: useNodesState and useEdgesState hooks are designed for interactive applications where nodes can be dragged and modified by users. Since the new design uses fixed positions and disables interactivity, these hooks provide unnecessary complexity.

The system SHALL NOT use React Flow's interactive state hooks. Instead, it SHALL use simple useState hooks for node and edge state management.

#### Scenario: Replace useNodesState with useState

- **GIVEN** PaperReadingPage.tsx imports useNodesState from reactflow
- **WHEN** the code is refactored to use useState instead
- **THEN** nodes should still render correctly
- **AND** the onNodesChange callback should no longer be provided
- **AND** node positions should not be modifiable by user interactions

**Implementation Details:**
- Remove: `useNodesState(initialNodes)` → returns [nodes, setNodes, onNodesChange]
- Replace with: `useState<Node[]>(initialNodes)` → returns [nodes, setNodes]
- Remove `onNodesChange` prop from ReactFlow component

---

### Requirement: Remove useEdgesState hook
**Reason**: useEdgesState is designed for interactive edge management including edge dragging and manipulation. Since the new design uses fixed edges with no modifications, this hook is unnecessary.

The system SHALL NOT use React Flow's useEdgesState hook. Instead, it SHALL use simple useState for edge state management.

#### Scenario: Replace useEdgesState with useState

- **GIVEN** PaperReadingPage.tsx imports useEdgesState from reactflow
- **WHEN** the code is refactored to use useState instead
- **THEN** edges should still render correctly
- **AND** the onEdgesChange callback should no longer be provided
- **AND** edges should not be modifiable by user interactions

**Implementation Details:**
- Remove: `useEdgesState(initialEdges)` → returns [edges, setEdges, onEdgesChange]
- Replace with: `useState<Edge[]>(initialEdges)` → returns [edges, setEdges]
- Remove `onEdgesChange` prop from ReactFlow component

---

### Requirement: Remove interactive change callbacks
**Reason**: onNodesChange and onEdgesChange callbacks are designed to handle user-initiated modifications to the graph (dragging, selecting, adding/removing). Since we're disabling all interactivity, these callbacks will never be triggered and serve no purpose in the new architecture.

The system SHALL NOT include onNodesChange or onEdgesChange props in the ReactFlow component configuration.

#### Scenario: Remove onNodesChange and onEdgesChange props

- **GIVEN** ReactFlow component has onNodesChange and onEdgesChange props
- **WHEN** these props are removed from the component
- **THEN** ReactFlow should render without console warnings
- **AND** no error messages should appear about missing props
- **AND** user interactions should be handled by the disable props instead (nodesDraggable={false})

**Implementation Details:**
- Remove prop: `onNodesChange={onNodesChange}`
- Remove prop: `onEdgesChange={onEdgesChange}`
- Verify drag prevention is handled by: `nodesDraggable={false}` and `nodeDragThreshold={999999}`

---

## Impact Assessment

**Benefits of Removal:**
1. **Bundle Size Reduction**: ~2-3KB savings by removing unused hooks and callbacks
2. **Performance Improvement**: Fewer event listeners and React hooks to manage
3. **Code Clarity**: Less indirection and simpler state management
4. **Test Surface Reduction**: Fewer edge cases to test related to drag interactions
5. **Maintainability**: Simpler codebase that's easier to understand and debug

**Verification Requirements:**
1. TypeScript compilation must succeed without errors
2. Mindmap must render with nodes and edges visible
3. Dragging must be disabled (attempt to drag should do nothing)
4. Zoom controls and node click interactions must still work
5. No console warnings or errors about missing props
