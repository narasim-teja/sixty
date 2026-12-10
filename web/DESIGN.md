---
name: Sixty
description: Grid-time proof. A recording's mains hum, matched to a second-by-second log of the grid.
colors:
  bg: "oklch(0.973 0.002 100)"
  white: "oklch(1 0 0)"
  surface: "oklch(0.955 0.003 100)"
  surface-2: "oklch(0.925 0.004 100)"
  line: "oklch(0.885 0.005 100)"
  line-strong: "oklch(0.72 0.007 100)"
  mountain: "oklch(0.72 0.007 100)"
  ink: "oklch(0.16 0.004 260)"
  ink-2: "oklch(0.34 0.008 260)"
  muted: "oklch(0.5 0.01 260)"
  blue: "oklch(0.52 0.15 262)"
  blue-deep: "oklch(0.42 0.15 264)"
  blue-soft: "oklch(0.945 0.025 245)"
  valley: "oklch(0.9 0.04 245)"
  gold: "oklch(0.77 0.13 88)"
  gold-hover: "oklch(0.81 0.13 90)"
  gold-press: "oklch(0.72 0.13 85)"
  gold-deep: "oklch(0.62 0.12 80)"
  gold-ink: "oklch(0.47 0.095 75)"
  gold-soft: "oklch(0.95 0.04 92)"
  mismatch: "oklch(0.53 0.18 27)"
  mismatch-soft: "oklch(0.955 0.025 27)"
  mismatch-line: "oklch(0.86 0.06 27)"
  neutral: "oklch(0.47 0.02 260)"
  neutral-soft: "oklch(0.945 0.004 260)"
  neutral-line: "oklch(0.86 0.008 260)"
  warn: "oklch(0.5 0.11 70)"
  warn-soft: "oklch(0.955 0.045 90)"
  warn-line: "oklch(0.85 0.08 85)"
typography:
  display:
    fontFamily: "Chakra Petch, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(2.75rem, 1.1rem + 5vw, 5.5rem)"
    fontWeight: 700
    lineHeight: 0.92
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Chakra Petch, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(1.875rem, 1.4rem + 1.6vw, 2.75rem)"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "-0.005em"
  heading:
    fontFamily: "Chakra Petch, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: "-0.015em"
  subheading:
    fontFamily: "Chakra Petch, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 650
    lineHeight: 1.45
    letterSpacing: "-0.005em"
  body:
    fontFamily: "Chakra Petch, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.6
  body-sm:
    fontFamily: "Chakra Petch, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
  spec:
    fontFamily: "Martian Mono Variable, ui-monospace, SF Mono, Menlo, monospace"
    fontSize: "0.75rem"
    fontWeight: 450
    lineHeight: 1.5
    letterSpacing: "0.06em"
    fontFeature: "tnum"
  spec-micro:
    fontFamily: "Martian Mono Variable, ui-monospace, SF Mono, Menlo, monospace"
    fontSize: "0.6875rem"
    fontWeight: 450
    lineHeight: 1.5
    letterSpacing: "0.06em"
    fontFeature: "tnum"
  spec-nano:
    fontFamily: "Martian Mono Variable, ui-monospace, SF Mono, Menlo, monospace"
    fontSize: "0.625rem"
    fontWeight: 450
    lineHeight: 1.5
    letterSpacing: "0.06em"
    fontFeature: "tnum"
  code:
    fontFamily: "Martian Mono Variable, ui-monospace, SF Mono, Menlo, monospace"
    fontSize: "0.875rem"
    lineHeight: 1.5
    fontFeature: "liga 0"
  body-xs:
    fontFamily: "Chakra Petch, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: 1.45
  mono:
    fontFamily: "Martian Mono Variable, ui-monospace, SF Mono, Menlo, monospace"
    fontSize: "0.94em"
    fontFeature: "liga 0"
rounded:
  sm: "2px"
  md: "3px"
  lg: "4px"
  chamfer: "18px 0 18px 0"
  chamfer-bevel: "18px"
spacing:
  gutter-mobile: "16px"
  gutter: "24px"
  panel: "24px"
  section: "80px"
  section-lg: "112px"
components:
  button-primary:
    backgroundColor: "{colors.gold}"
    textColor: "{colors.ink}"
    padding: "0 24px"
    height: "44px"
  button-primary-hover:
    backgroundColor: "{colors.gold-hover}"
    textColor: "{colors.ink}"
  button-primary-active:
    backgroundColor: "{colors.gold-press}"
  button-primary-lg:
    backgroundColor: "{colors.gold}"
    textColor: "{colors.ink}"
    padding: "0 32px"
    height: "52px"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.blue-deep}"
    padding: "0 24px"
    height: "44px"
  button-secondary-hover:
    backgroundColor: "{colors.blue-soft}"
    textColor: "{colors.blue-deep}"
  button-quiet:
    backgroundColor: "transparent"
    textColor: "{colors.blue-deep}"
    padding: "0 24px"
    height: "44px"
  button-disabled:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.muted}"
  panel-raised:
    backgroundColor: "{colors.white}"
    rounded: "{rounded.chamfer}"
    padding: "{spacing.panel}"
  panel-framed:
    backgroundColor: "{colors.white}"
    rounded: "{rounded.chamfer}"
  panel-sunken:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.chamfer}"
    padding: "{spacing.panel}"
  input:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "8px 12px"
    height: "44px"
  note:
    rounded: "{rounded.md}"
    padding: "16px"
  verdict-tag-match:
    backgroundColor: "{colors.blue-soft}"
    textColor: "{colors.blue-deep}"
    padding: "4px 12px"
  verdict-tag-unverifiable:
    backgroundColor: "{colors.neutral-soft}"
    textColor: "{colors.neutral}"
    padding: "4px 12px"
---

# Design System: Sixty

## Overview

Sixty's world is a Miura-ori sheet: a deployable map that folds flat into a packet and opens in one motion, every minute of the grid a crease. The page reads like the instruction sheet for that object. Matte sheet white carries everything, ink black says it, two crease colours (valley blue and mountain gray) draw structure and data, and gold foil is pressed onto the few things that are proof or the one thing to do next. Shapes lean: actions and tags are parallelograms set at the fold's slant with their labels standing upright inside; containers carry a die-cut corner. Labels are spec ids in Martian Mono, the way a technical drawing names its parts (M-01, R-04, "Grid trace · 10 s").

Density is calm and editorial on the home page (one claim, one sentence, a large live demonstration) and tighter on the product screens (the check, the docs), where the sheet's grammar gives way to plain panels, facts and charts in the same palette. The hero's three.js sheet is the signature: a real clip's hum slides along the grid's log printed on a folding Miura mesh and locks into the one place it fits.

The system is flat paper under soft light. Depth comes from the fold itself (lit facets in the 3D sheet, alternating white and surface facets in flat strips), from one ambient shadow on the panel that holds a screen's decision, and from the gold primary's low cast. Each viewport holds at most one live demonstration, and every motion has a still frame.

## Colors

A near-monochrome paper-and-ink palette with one crease blue for data and action, a gold foil used sparingly for proof, and semantic red only for failure. Tailwind's default palette is switched off (`--color-*: initial`); the tokens in `src/ui/theme.css` are the only colours, and the 3D print reads them back from CSS at runtime so canvas and page never drift.

### Primary
- **Valley Blue** (blue): the grid's crease. The grid trace in every chart and on the sheet, secondary and quiet button outlines and labels, the current nav item's underline, link-like controls, `accent-color` and `caret-color`. The deep variant (blue-deep) is the text-safe blue (8:1 on sheet) used for button labels, the focus outline and the "match" verdict. The soft variant (blue-soft) is hover fill and match/info backgrounds; valley is text selection.

### Secondary
- **Gold Foil** (gold, with hover and press steps): the primary button face, the logo packet, the corner flag on the answer, and the clip strip once it locks on the sheet. Ink text sits on it (9.3:1).
- **Gold Edge** (gold-deep): the foil's border and its 1px rule strokes in drawings. Never text (3.4:1 on the sheet).
- **Gold Ink** (gold-ink, 6.4:1 on the sheet): the only gold that may be read, for labels that speak for a locked match.
- **Gold Wash** (gold-soft): the matched span in the How it works drawing.

### Tertiary (state)
- **Mismatch Red** (mismatch, mismatch-soft, mismatch-line): error notes and a check that broke on our side. Red means failure and nothing else.
- **Warn Amber** (warn, warn-soft, warn-line): a grid log that is behind, and warnings.
- **Can't-Tell Slate** (neutral, neutral-soft, neutral-line): the "Can't tell" verdict (`not_found`).

### Neutral
- **Sheet** (bg): page background; the print's ground on the 3D sheet.
- **Sheet White** (white): panels, fields, framed charts, the white facets of strips.
- **Surface** (surface) and **Surface 2** (surface-2): sunken asides, the footer, the alternate facet, disabled buttons, skeleton shimmer.
- **Line** (line): hairline borders and crease dividers between facets.
- **Mountain** (mountain, line-strong): the stronger structural rule (status strip top rule, dashed baselines, the sheet's mountain creases, the scrollbar thumb).
- **Ink** (ink): text and headlines (18:1); also the `action` role and the clip's own hum line in drawings.
- **Ink 2** (ink-2): body copy and secondary text (10:1).
- **Muted** (muted): captions, hints, small spec labels (5.5:1 on sheet).

### Named Rules
**The Foil Rule.** Gold is pressed only onto the answer (a locked match, the corner flag) and onto the single main action. Labels in gold's voice use gold-ink.

**The Crease Rule.** Data about the grid is drawn in valley blue; the clip's own hum is drawn in ink. A match is shown in the grid's own blue, never in green.

**The Shape-and-Word Rule.** Every state (verdict, note tone) carries an icon and a word. Colour is never the only signal.

## Typography

**Display Font:** Chakra Petch (with ui-sans-serif, system-ui)
**Body Font:** Chakra Petch, weights 400 to 700 plus 700 italic
**Label/Mono Font:** Martian Mono Variable (with ui-monospace, SF Mono, Menlo)

Chakra Petch's cut-corner letterforms are the sheet's die-cut in type; set bold, italic and uppercase they lean with the parallelograms. Martian Mono is the drawing's annotation: wide, tracked, tabular, always in caps for labels.

### Hierarchy
Screens name a role, never a size; one change in `theme.css` moves every screen.
- **Display** (`type-display`; 700 italic, uppercase, fluid 44 to 88px, 0.92): the home claim only. One per site.
- **Title** (`type-title`; 700 italic, uppercase, fluid 30 to 44px, 1.0): section heads on home and every product screen's h1/h2.
- **Heading** (`type-heading`; 700, 1.5rem, 1.25, -0.015em): headings inside panels and steps. Upright, sentence case.
- **Subheading** (`type-subheading`; 650, 1.25rem, 1.45): smaller sub-sections.
- **Lead** (400, 1.25rem, relaxed): the one plain sentence under a title, in ink-2, capped near 36 to 44ch.
- **Body** (400, 1.0625rem, 1.6): prose in ink-2, measure 65ch (`max-w-measure`). Small text steps are 0.9375rem and 0.8125rem.
- **Verdict sentence** (600, 1.25 to 1.5rem): the answer, in one plain sentence, in ink.
- **Spec** (`spec`; Martian Mono 450, 0.75rem, 0.06em tracking, uppercase, tabular): ids, readings, statuses, nav items, legends, chart lane names. Often set down to 0.6875rem or 0.625rem in dense annotations.
- **Mono** (`mono`; Martian Mono at 0.94em, no ligatures, wraps anywhere): values people copy (links, hashes, endpoints).
- **Button label** (600, uppercase, 0.08em tracking, 0.8125 to 0.9375rem): Chakra Petch.

### Named Rules
**The Two Voices Rule.** Chakra Petch speaks; Martian Mono labels. Prose is never set in mono, and ids, readings and statuses are never set in the sans.

**The Italic Caps Rule.** Italic uppercase belongs to Display and Title (and the wordmark). Headings below that stand upright.

## Layout

A single centred frame, `max-w-wide` (76rem), with 16px gutters on phones and 24px from `sm`. Product forms and single-column content sit in `max-w-column` (46rem); prose is held to `max-w-measure` (65ch). Home sections sit at 80px vertical padding (96 to 112px from `sm`) and are separated by hairline rules or a surface band rather than cards. The check itself ("Check a recording") is one centred column (`max-w-3xl`) on a surface band.

The first viewport is a split: the claim, sentence, actions and a live status strip on the left half; the sheet bleeds off the right edge from `lg` (absolute, `left: 47%`, `right: -10%`), and stacks under the claim at 300 to 440px tall on smaller screens. Strips of steps are one bordered row of facets that becomes 2x2 on tablets and a stack on phones. Spacing between related items is 8 to 24px (`space-y-2` to `space-y-6`), between groups 32 to 56px. Every interactive target is at least 44px tall.

## Elevation & Depth

Flat paper by default, with depth carried by the fold. In the 3D sheet, facets are lit like paper on a table (ambient plus a key and a cool rim light, roughness 0.92, no metalness) and the creases are drawn as lines. In flat strips, alternating facets take white and surface to imply the fold. Shadows are few and soft.

### Shadow Vocabulary
- **Panel lift** (`box-shadow: 0 1px 2px oklch(0.21 0.02 255 / 0.05), 0 10px 28px -12px oklch(0.21 0.02 255 / 0.16)`): the raised panel holding a screen's decision, and the sheet's data tag.
- **Foil cast** (`box-shadow: 0 1px 0 oklch(1 0 0 / 0.5) inset, 0 6px 14px -8px oklch(0.5 0.1 80 / 0.7)`): the gold primary button; a warm, low cast with an inset highlight, as foil catches light.

### Named Rules
**The One Raised Panel Rule.** Only the panel that holds what to do next is raised; charts and lists are framed (border, no shadow); asides are sunken (surface fill). Panels never nest.

## Shapes

Two shapes and one near-square. Actions and tags are **parallelograms**: the element is skewed `skewX(-30deg)` (`lean`, a 60-degree edge like the sheet's facets) and its contents counter-skewed `skewX(30deg)` (`lean-back`) so text stays upright. Containers carry the **die-cut chamfer** (`chamfer`): top-left and bottom-right corners bevelled 18px with `corner-shape: bevel`, top-right left square for the gold flag; where the browser lacks `corner-shape`, the corners stay square (no rounded fallback). The **gold flag** is a 16 to 20px right triangle clipped into a container's top-right corner, marking proof. Fields and notes use a 3px radius; the radius scale stops at 4px, and nothing is a pill. Circles exist only for the live dot and the spinner.

## Components

### Buttons
One vocabulary (`Button`, `LinkButton`, `FileButton`) shares every part.
- **Shape:** parallelogram (`lean`), 1px border, no radius; label upright inside, uppercase, 600, 0.08em tracking.
- **Primary:** gold foil face, gold-deep border, ink label, foil cast. Sizes: lg 52px tall with 32px sides; md 44px with 24px; sm 44px on phones, 36px from `sm`, 16px sides.
- **Hover / Focus / Active:** hover lightens the foil one step; press darkens it and nudges the button down 1px; 150ms ease-out. Focus is a 2px blue-deep outline offset 4px. Busy adds a spinner and `aria-busy`, disabled flattens to surface fill, line border, muted label.
- **Secondary:** transparent with a blue border and blue-deep label; hover fills blue-soft. The default variant.
- **Quiet:** the secondary without its border.

### Chips (tags)
The same parallelogram at a small size, 1px border, soft fill, spec type. Verdict tags (Found / Can't tell) carry an icon and a word in blue-deep or slate.

### Containers
Containers have the chamfer corner (18px bevel, top-left and bottom-right) and come in three looks from `panelClass`: raised and framed are sheet white with a 1px line border, sunken is surface with no border. Only raised takes the panel lift. Padding is 20px, 24px from `sm`; charts use a tight 8 to 16px.

### Inputs / Fields
- **Style:** white field, 1px mountain border, 3px radius, 44px min height, 8 to 10px by 12px padding. Copyable values in mono, date-times in mono with tabular figures. Selects use a blue chevron.
- **Focus:** border turns ink and a 3px blue-soft ring appears; hover darkens the border to muted.
- **Error / Disabled:** errors surface in a mismatch Note with a list of problems; the fieldset disables while busy.

### Navigation
A hairline-ruled top bar on sheet at 90% with a light backdrop blur. Logo (gold packet plus italic SIXTY and a spec sub-label) at left; nav items in spec type, ink-2, 44px tall; hover and current page turn blue-deep, the current page with a 2px blue underline. The small secondary "Check a recording" button hides below `sm`. The header has no gold button: each screen's own main action is its one gold button. The footer is a surface band with the logo, one sentence and plain underlined links.

### Notes
A 3px-radius box with a tone fill and line (info blue, ok blue, warn amber, error red, neutral surface), an icon column and a bold title in ink over ink-2 body.

### Live Miura Sheet (signature)
The home hero's demonstration. A 2048x1024 canvas print is shown flat at once; `three` is imported on demand and wears that print as a texture on a 14x6 Miura-ori mesh (60 degree facets) that deploys from its packet, breathes slightly, and tilts toward the pointer. The print is the grid's log at 1 s around a real clip, with the clip's hum as the sliding piece (public/demo.json). A data tag with a gold flag rides above the piece: "This clip · off by … mHz" while it slides, then "Matched · … mHz apart" and "Recorded" with the time once it locks. A legend names the log, the clip's hum and where it fits. The loop pauses off screen and when the tab is hidden; with reduced motion one locked frame is drawn and held. Without WebGL the flat print is the demonstration.

### Hear its hum
A quiet button under the hero's actions plays the real clip's hum with Web Audio, pitched up and sped up and its wander widened so the drift can be heard. It draws nothing; the sheet carries the picture.

### Trace Chart
The grid as a wide, pale blue (`hum`) line with the recording's hum in thin ink over it, on hairline gridlines with a dashed zero and tabular muted axis labels. Every chart has a text summary for screen readers.

## Do's and Don'ts

### Do:
- **Do** name the type role (`type-display`, `type-title`, `type-heading`, `type-subheading`, `spec`, `mono`), never a raw size, for any heading or label.
- **Do** build every action from `Button`, `LinkButton` or `FileButton`, and every container from `panelClass("raised" | "framed" | "sunken")`.
- **Do** lean actions and tags with `lean` and stand their contents up with `lean-back`.
- **Do** give every animation a still alternative: the global `prefers-reduced-motion` rule collapses transitions to 0.01ms, scripted loops draw their final frame and stop, and smooth scroll is opt-in to motion.
- **Do** load heavy visuals (three.js) on demand behind a drawn 2D fallback, and pause loops off screen. The page never waits on WebGL.
- **Do** label anything built from stand-in data as a demo.

### Don't:
- **Don't** introduce colours outside `theme.css`; Tailwind's palette is off by design.
- **Don't** use large radii; corners are square, chamfered, or 3px.
