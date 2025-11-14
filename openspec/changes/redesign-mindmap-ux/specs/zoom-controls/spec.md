# Spec: Zoom Controls

## ADDED Requirements

### Requirement: Provide control to increase mindmap zoom level
**Reason**: Users need to examine details of specific sections

The system SHALL provide a Zoom In control that increases the mindmap zoom level by 10% increments.

#### Scenario: Zoom in functionality

- **GIVEN** mindmap rendered at 100% zoom (level 1.0)
- **WHEN** user clicks Zoom In button
- **THEN** zoom level should increase by 0.1 (10%)
- **AND** viewport should smoothly animate to new zoom level
- **AND** zoom level display should show "110%"

**Implementation Details:**
- Minimum zoom: 0.5 (50%)
- Maximum zoom: 2.0 (200%)
- Zoom step: 0.1 (10% per click)
- Animate transition with 200ms ease-out timing
- Use ZoomIn icon from lucide-react

---

### Requirement: Prevent zooming beyond maximum level
**Reason**: Avoid excessive magnification that breaks UX

The system SHALL enforce a maximum zoom level of 200% and prevent users from zooming beyond this limit.

#### Scenario: Zoom in constraints at maximum

- **GIVEN** mindmap at 200% zoom (maximum level)
- **WHEN** user clicks Zoom In button
- **THEN** zoom level should remain at 2.0
- **AND** button should show disabled state (grayed out)
- **AND** no zoom animation should occur

**Implementation Details:**
- Disable Zoom In button when zoomLevel >= maxZoom
- Show disabled state with opacity-50 and cursor-not-allowed
- Optionally show tooltip explaining limit

---

### Requirement: Provide control to decrease mindmap zoom level
**Reason**: Users need overview perspective of entire structure

The system SHALL provide a Zoom Out control that decreases the mindmap zoom level by 10% increments.

#### Scenario: Zoom out functionality

- **GIVEN** mindmap rendered at 100% zoom (level 1.0)
- **WHEN** user clicks Zoom Out button
- **THEN** zoom level should decrease by 0.1 (10%)
- **AND** viewport should smoothly animate to new zoom level
- **AND** zoom level display should show "90%"

**Implementation Details:**
- Animate transition with 200ms ease-out timing
- Use ZoomOut icon from lucide-react
- Update viewport center to maintain reasonable focus point

---

### Requirement: Prevent zooming below minimum level
**Reason**: Avoid excessive minification that makes content unreadable

The system SHALL enforce a minimum zoom level of 50% and prevent users from zooming below this limit.

#### Scenario: Zoom out constraints at minimum

- **GIVEN** mindmap at 50% zoom (minimum level)
- **WHEN** user clicks Zoom Out button
- **THEN** zoom level should remain at 0.5
- **AND** button should show disabled state (grayed out)
- **AND** no zoom animation should occur

**Implementation Details:**
- Disable Zoom Out button when zoomLevel <= minZoom
- Show disabled state with opacity-50 and cursor-not-allowed
- Maintain scroll/pan functionality even at minimum zoom

---

### Requirement: Provide control to return to 100% zoom
**Reason**: Quick way to return to default viewing level

The system SHALL provide a Reset Zoom control that returns the mindmap to 100% zoom level and centers the viewport.

#### Scenario: Zoom reset functionality

- **GIVEN** mindmap at any zoom level (e.g., 150%)
- **WHEN** user clicks Reset Zoom button
- **THEN** zoom level should animate to exactly 1.0 (100%)
- **AND** viewport should center on the mindmap
- **AND** zoom level display should show "100%"

**Implementation Details:**
- Use Home icon (⌂) from lucide-react
- Center viewport on root node after reset
- Enable Zoom In/Out buttons if they were disabled
- Update zoom indicator instantly after animation completes

---

### Requirement: Show current zoom percentage in UI
**Reason**: Users need feedback about current magnification level

The system SHALL display the current zoom level as a percentage in the UI controls.

#### Scenario: Zoom level display

- **GIVEN** mindmap at any zoom level
- **WHEN** zoom level changes (via controls or other interactions)
- **THEN** display should show current percentage (e.g., "120%")
- **AND** display should update smoothly with fade transition

**Implementation Details:**
- Show percentage as integer (round to nearest whole number)
- Position in MindmapControls between zoom buttons
- Use monospace font for consistent width
- Color: gray-700 (neutral, non-distracting)

---

### Requirement: Support zoom with mouse wheel/pinch gestures
**Reason**: Alternative interaction method preferred by many users

The system SHALL support zooming via mouse wheel with Ctrl key held or via touchpad pinch gestures.

#### Scenario: Mouse wheel zoom

- **GIVEN** mindmap rendered and mouse cursor over viewport
- **WHEN** user scrolls mouse wheel with Ctrl key held
- **OR** user performs pinch gesture on trackpad
- **THEN** zoom level should adjust accordingly
- **AND** zoom controls state should update to reflect new level

**Implementation Details:**
- Respect same min/max zoom constraints (50%-200%)
- Use React Flow's built-in zoomOnScroll and zoomOnPinch props
- Disable zoom on double-click to avoid conflicts
- Use smaller step size for wheel zoom (0.05 vs 0.1)

---

### Requirement: Remember user's preferred zoom level
**Reason**: Users may have specific preferences for particular mindmaps

The system SHALL remember the user's preferred zoom level across sessions.

#### Scenario: Zoom state persistence across sessions

- **GIVEN** user sets zoom to 120% and navigates away
- **WHEN** user returns to same paper/mindmap later
- **THEN** zoom level should restore to 120%
- **AND** viewport should render at that zoom immediately

**Implementation Details:**
- Store zoomLevel in localStorage with key: mindmap-zoom-{paperId}
- Save on zoom level change (debounced 500ms)
- Load on component mount before initial render
- Default to 1.0 if no stored preference

---
