---
name: Tessera
description: Paper workbench for evidence-led evaluation
colors:
  paper: "#eeeae0"
  inset: "#e8e4da"
  ink: "#24251f"
  selection: "#cbd477"
  rule: "#c8c3b7"
  muted-text: "#615f56"
typography:
  headline:
    fontFamily: '"Source Serif 4", serif'
    fontSize: "42px"
    fontWeight: 700
    lineHeight: 1.12
    letterSpacing: "-0.025em"
  body:
    fontFamily: "Arial, sans-serif"
  technical:
    fontFamily: monospace
    fontSize: "12px"
    lineHeight: 1.5
rounded:
  navigation: "3px"
components:
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "white"
    padding: "11px 17px"
  navigation-active:
    backgroundColor: "{colors.selection}"
    textColor: "#222719"
    rounded: "{rounded.navigation}"
    padding: "11px 12px"
---

# Design System: Tessera

## Overview

**Creative North Star: "Editorial Instrumentation"**

The current Paper workbench uses the visual language of a scientific publication for a practical operating surface: warm paper, dark ink navigation, fine rules and an editorial heading. A muted chartreuse accent identifies the current workspace. Flat, adjacent regions establish structure without stacks of cards.

This document describes the first implemented workbench, not the full target product. The approved direction and future capabilities in [identity](docs/design/identity.md) and [references](docs/design/references.md) are target specifications, not evidence of shipped features. Tokens below describe the current implementation and are not a claim of completed accessibility validation.

**Key Characteristics:**
- Warm paper and inset surfaces framed by dark navigation.
- Editorial serif headings with straightforward sans-serif interface copy and monospace identifiers.
- Flat regions, fine separators and restrained geometry.
- Explicit loading, unavailable and empty states with scope visible alongside the work.

## Colors

The palette pairs warm neutrals with a muted yellow-green selection accent.

### Primary
- **Selection chartreuse:** active navigation, the mosaic mark and the small status dot. It is a selection and brand accent, not a general success or failure color.

### Neutral
- **Paper:** the main background.
- **Inset paper:** the contextual side region.
- **Ink:** primary text, the sidebar and the recovery button.
- **Rule:** boundaries between adjacent regions and sections.
- **Muted text:** secondary explanatory copy.

## Typography

The locally hosted Source Serif 4 heading contrasts with Arial interface text; project and environment identifiers use the browser's monospace font. The main heading is bold with tight tracking; body copy is generally 14px, while navigation is 14px and contextual identifiers are 12px. The heading reduces to 34px at the narrow breakpoint. Font declarations and exact headline properties are in the frontmatter.

## Layout

The desktop shell pairs a 220px sidebar with a flexible work area. A 65px top bar sits above a flexible main column and a 290px context column, separated by a rule. At 900px and below, the sidebar narrows to 190px and context moves beneath the main column. At 600px and below, the sidebar becomes a full-width top region, the top bar becomes 48px high, and the main content uses 20px horizontal padding. The body has a 320px minimum width.

## Elevation & Depth

The implementation uses flat surfaces without box shadows. Paper and inset tones, thin borders and whitespace separate regions. Focus is shown with a 3px solid outline and 3px offset.

## Shapes

Most regions and buttons are square. The selected navigation item has a subtle 3px radius; the status dot is circular. The brand and heading marks use flat arrangements of small square tiles.

## Components

### Navigation

The dark sidebar contains a mosaic mark, a section label and a vertical list with 18px icons. The active Overview row has a chartreuse fill, dark bold text and a small radius. Future areas are plain unavailable labels with “Soon”; they are not interactive links. At narrow widths only Overview remains visible, with a note that other workspaces are coming.

### Recovery button

The current state view uses a square ink button with white text and a darker-muted hover change. Keyboard focus uses the global visible outline. It appears for retry or returning to the available project.

### State and context regions

Loading, error, missing-context and empty states occupy a rule-separated main region. The empty state pairs a pale square icon field with explanatory copy and an availability label. A separate inset region lists project and environment values under labeled, rule-separated rows; long identifiers wrap.

## Do's and Don'ts

### Do:
- **Do** use visible labels as well as color to communicate availability and state.
- **Do** preserve clear keyboard focus and the skip-to-content link.
- **Do** keep current project and environment scope legible, including unavailable and loading states.
- **Do** use fine rules and adjacent flat surfaces to organize the workbench.

### Don't:
- **Don't** represent planned workspaces or fictional reference data as available product capabilities.
- **Don't** use the selection accent as a substitute for semantic success, failure or warning cues.
- **Don't** introduce fake terminal decoration, gratuitous gradients or glows, glassmorphism, or default purple AI branding; these are rejected by the approved direction.
