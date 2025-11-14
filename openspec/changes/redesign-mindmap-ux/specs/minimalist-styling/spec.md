# Spec: Minimalist Styling

## ADDED Requirements

### Requirement: Node backgrounds should be pure white with minimal border styling
**Reason**: Clean, distraction-free appearance focuses attention on content

The system SHALL render all mindmap nodes with pure white backgrounds and minimal border styling.

#### Scenario: White node background with subtle borders

- **GIVEN** a mindmap node at any level
- **WHEN** rendered
- **THEN** backgroundColor should be #ffffff (pure white)
- **AND** border should be subtle gray creating soft definition
- **AND** no gradients, textures, or patterns

**Implementation Details:**
- Level styles:
  - Root: border: 2px solid #e5e7eb (gray-200), borderRadius: 12px
  - Main: border: 1px solid #e5e7eb (gray-200), borderRadius: 8px
  - Sub: border: 1px solid #d1d5db (gray-300), borderRadius: 6px
- No box-shadow initially (add subtle shadow on hover if needed)

---

### Requirement: Use system-native fonts for clean, familiar typography
**Reason**: System fonts render better, feel native, and load instantly

The system SHALL use system-native fonts for mindmap node text to ensure clean, familiar typography.

#### Scenario: System font typography

- **GIVEN** a mindmap node containing text
- **WHEN** rendered
- **THEN** fontFamily should be:
  `-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, 'Open Sans', 'Helvetica Neue', sans-serif`

**And** font sizes should be:
  - Root nodes: 18px, fontWeight: 600 (semi-bold)
  - Main nodes: 16px, fontWeight: 500 (medium)
  - Sub nodes: 14px, fontWeight: 400 (regular)

**And** lineHeight should be 1.4 for readability

**Implementation Details:**
- Apply typography system consistently across all node levels
- Use CSS font-family stack optimized for each platform
- Maintain readability at all zoom levels

---

### Requirement: Use grayscale palette with single accent color for selection
**Reason**: Google/Apple design emphasizes content over decoration with minimal color

The system SHALL use a monochrome grayscale color palette with a single blue accent color for selection states.

#### Scenario: Monochrome color palette

- **GIVEN** the mindmap interface
- **THEN** colors should be:
  - Background: #ffffff
  - Nodes: #ffffff with gray borders
  - Text: #111827 (gray-900), #374151 (gray-700), #6b7280 (gray-500)
  - Edges: #9ca3af (gray-400)
  - Selection accent: #3b82f6 (blue-500)
  - Collapse indicators: #4b5563 (gray-600)
  - Control buttons: #374151 (gray-700)

**And** no additional colors (no red, green, orange, purple, etc.)

**Implementation Details:**
- Define color palette in design tokens or CSS variables
- Apply consistently across all components
- Ensure sufficient contrast for accessibility (WCAG AA)

---

### Requirement: Use generous padding and spacing for visual breathing room
**Reason**: Whitespace improves readability and creates premium feel

The system SHALL use generous whitespace, padding, and spacing throughout the mindmap interface for improved readability.

#### Scenario: Generous whitespace

- **GIVEN** a node component
- **THEN** padding should be:
  - Root: 16px 20px (vertical horizontal)
  - Main: 12px 16px
  - Sub: 8px 12px

**And** spacing between nodes:
  - Minimum 50px gap horizontally
  - Minimum 30px gap vertically
  - No nodes should touch or crowd each other

**And** line height should be minimum 1.4
**And** max line length should wrap appropriately (no text running to edge)

**Implementation Details:**
- Use consistent spacing scale (4px, 8px, 12px, 16px, 24px, 32px, 48px)
- Apply 8px grid system for alignment
- Test with long node content to ensure proper wrapping

---

### Requirement: Connect nodes with simple, unobtrusive edges
**Reason**: Edges should be visible but not compete with node content

The system SHALL connect nodes with simple, unobtrusive gray edges using the smoothstep type.

#### Scenario: Clean edge styling

- **GIVEN** edges connecting parent and child nodes
- **THEN** styling should be:
  - Type: smoothstep (rounded corners, not sharp angles)
  - StrokeWidth: 2px
  - Color: #9ca3af (gray-400)
  - Animated: false (static lines)
  - MarkerEnd: arrow pointing to child, gray-400 color

**And** edges should render below nodes (z-index lower)
**And** no drop shadows on edges
**And** no gradient strokes

**Implementation Details:**
- Configure React Flow edge properties
- Test edge rendering with deeply nested hierarchies
- Ensure edges don't overlap nodes

---

### Requirement: Nodes should subtly lift on hover with shadow
**Reason**: Gentle feedback indicates interactivity without distraction

The system SHALL apply subtle box-shadow elevation to nodes on hover to indicate interactivity.

#### Scenario: Subtle hover elevation

- **GIVEN** a node in default state
- **WHEN** user hovers cursor over node
- **THEN** boxShadow should transition to: `0 4px 12px rgba(0, 0, 0, 0.1)`
- **AND** transition should be 200ms ease-out
- **AND** shadow should return to none (or subtle shadow) on hover out

**Implementation Details:**
- Start with: `0 1px 3px rgba(0, 0, 0, 0.1)` or none
- Hover state: `0 4px 12px rgba(0, 0, 0, 0.1)`
- Ensure shadow isn't too dark or distracting
- Test with multiple overlapping nodes

---

### Requirement: Zoom and control buttons should be flat, not 3D
**Reason**: Flat design matches modern minimalist aesthetic

The system SHALL render zoom and control buttons with flat styling, no 3D effects, gradients, or inner shadows.

#### Scenario: Flat control elements

- **GIVEN** zoom control buttons (Zoom In, Zoom Out, Reset)
- **THEN** styling should be:
  - Background: #f9fafb (gray-50) or transparent
  - Border: 1px solid #e5e7eb (gray-200)
  - No gradients
  - No inner shadows
  - No bevel effects
  - Icon color: #374151 (gray-700)
  - Border radius: 6px

**And** on hover: background changes to #f3f4f6 (gray-100)
**And** no pressed state with inset shadows

**Implementation Details:**
- Use TailwindCSS classes for consistent styling
- Apply same flat style to all interactive controls
- Ensure buttons are visually distinct from nodes

---

### Requirement: Use consistent border radius values throughout
**Reason**: Consistent radii create cohesive, intentional design

The system SHALL use consistent border radius values across all mindmap elements (root: 12px, main: 8px, sub: 6px).

#### Scenario: Rounded corners consistency

- **GIVEN** various mindmap elements
- **THEN** borderRadius should be:
  - Root nodes: 12px
  - Main nodes: 8px
  - Sub nodes: 6px
  - Control buttons: 6px
  - Context panel: 12px
  - No mixed radii on single element

**Implementation Details:**
- Define border radius values in design system
- Apply consistently in component styles
- Audit all components for radius consistency

---

### Requirement: Selected nodes use accent color sparingly and tastefully
**Reason**: Accent color should draw attention without being harsh

The system SHALL use blue accent color sparingly and tastefully for node selection states with a subtle blue tint.

#### Scenario: Selection state styling

- **GIVEN** a node is selected
- **THEN** styling should be:
  - Border: 2px solid #3b82f6 (blue-500) - slightly thicker
  - Background: #eff6ff (blue-50) - very subtle tint
  - No glow effects
  - No outer shadows in accent color
  - Text color remains dark gray (don't change to blue)

**And** selection should look intentional, not like a browser default

**Implementation Details:**
- Define selection styles in component theme
- Ensure sufficient contrast for accessibility
- Test selection visibility against white background

---

### Requirement: All elements should align to 8px grid system
**Reason**: Grid alignment creates visual harmony and professionalism

The system SHALL align all elements to an 8px grid system for visual harmony.

#### Scenario: Alignment and grid system

- **GIVEN** mindmap layout
- **THEN** all spacing, padding, margins should be multiples of 8px:
  - 8px, 16px, 24px, 32px, 48px, 64px

**And** no arbitrary values like 11px, 17px, 23px
**And** node positions should align with grid
**And** text baseline should align vertically where possible

**Implementation Details:**
- Use CSS Grid or Flexbox with 8px base unit
- Document spacing scale in style guide
- Use design tools with 8px grid enabled

---

### Requirement: Use minimal, outline-style icons
**Reason**: Outline icons feel lighter and match minimalist aesthetic

The system SHALL use minimal, outline-style icons with consistent 2px stroke width throughout the interface.

#### Scenario: Icon style consistency

- **GIVEN** control buttons and indicators
- **THEN** use icons from lucide-react (outline style)
- **AND** strokeWidth: 2px
- **AND** icon size: 16px or 20px (not larger)
- **AND** no filled/solid icons
- **AND** no emoji characters
- **AND** no colorful icons

**Implementation Details:**
- Import all icons from lucide-react
- Define icon size constants (small: 16px, medium: 20px, large: 24px)
- Ensure consistent stroke width across all icons
- Style icons with currentColor to inherit text color

---

### Requirement: Keyboard focus should show minimal, non-intrusive ring
**Reason**: Accessibility requirement that doesn't violate minimalist principles

The system SHALL show minimal, non-intrusive focus rings for keyboard navigation that meet accessibility requirements.

#### Scenario: Focus ring styling

- **GIVEN** a node receives keyboard focus
- **THEN** show focus ring:
  - Outline: 2px solid #3b82f6 (blue-500)
  - Outline offset: 2px
  - Border radius matches element
  - No box-shadow glow
  - Only visible when navigating via keyboard (not on click)

**Implementation Details:**
- Use :focus-visible pseudo-class
- Style focus ring, not browser default
- Ensure WCAG 2.1 AA compliance (minimum contrast ratio)
- Test with screen readers and keyboard-only navigation

---

### Requirement: Remove visual noise from interface
**Reason**: Clean, minimal appearance focusing on content

The system SHALL remove all decorative elements that do not serve functional purposes, focusing on clean, minimal design.

#### Scenario: Remove visual noise

- **GIVEN** mindmap interface
- **THEN** remove:
  - Connection handles (unless explicitly needed)
  - Drop shadows from edges
  - Gradient backgrounds
  - Decorative borders
  - Multiple colors
  - Pattern fills

**And** keep only:
  - White background with subtle borders
  - Gray edges
  - Blue accent for selection
  - Text and icons

**Implementation Details:**
- Audit all visual elements for functional purpose
- Remove purely decorative CSS properties
- Simplify component markup
- Focus user attention on content, not chrome

---
