---
name: Sixty
description: A cut trunk in a dark room. Its rings are the power grid's real readings; a recording is the wedge that is missing.
colors:
  bg: "oklch(0.16 0.004 260)"
  surface: "oklch(0.205 0.005 260)"
  surface-2: "oklch(0.25 0.006 260)"
  line: "oklch(0.28 0.006 260)"
  line-strong: "oklch(0.45 0.008 260)"
  ink: "oklch(0.973 0.002 100)"
  ink-2: "oklch(0.81 0.005 100)"
  muted: "oklch(0.66 0.006 100)"
  grid: "oklch(0.52 0.15 262)"
  link: "oklch(0.8 0.09 256)"
  link-soft: "oklch(0.27 0.045 262)"
  link-line: "oklch(0.42 0.08 262)"
  gold: "oklch(0.77 0.13 88)"
  gold-hover: "oklch(0.82 0.13 90)"
  gold-press: "oklch(0.71 0.13 85)"
  on-gold: "oklch(0.16 0.004 260)"
  bad: "oklch(0.76 0.13 27)"
  bad-soft: "oklch(0.25 0.05 27)"
  bad-line: "oklch(0.42 0.1 27)"
  warn: "oklch(0.82 0.11 82)"
  warn-soft: "oklch(0.25 0.035 80)"
  warn-line: "oklch(0.42 0.07 80)"
typography:
  display:
    fontFamily: "Commissioner Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(2.875rem, 1.6rem + 3.5vw, 4.875rem)"
    fontWeight: 800
    lineHeight: 0.94
    letterSpacing: "-0.025em"
    fontVariation: "'FLAR' 100, 'VOLM' 100"
  title:
    fontFamily: "Commissioner Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(2.125rem, 1.5rem + 2vw, 3.25rem)"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "-0.02em"
    fontVariation: "'FLAR' 100, 'VOLM' 100"
  heading:
    fontFamily: "Commissioner Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: "-0.01em"
    fontVariation: "'FLAR' 100, 'VOLM' 60"
  subheading:
    fontFamily: "Commissioner Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: "-0.005em"
  figure:
    fontFamily: "Commissioner Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(2.75rem, 1.9rem + 2.6vw, 4rem)"
    fontWeight: 300
    lineHeight: 1
    letterSpacing: "-0.03em"
  body:
    fontFamily: "Commissioner Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.6
  body-sm:
    fontFamily: "Commissioner Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
  mono:
    fontFamily: "ui-monospace, SF Mono, Menlo, Consolas, monospace"
    fontSize: "0.94em"
rounded:
  sm: "2px"
  md: "4px"
spacing:
  gutter-mobile: "16px"
  gutter: "24px"
  section: "112px"
components:
  button-primary:
    backgroundColor: "{colors.gold}"
    textColor: "{colors.on-gold}"
    rounded: "{rounded.sm}"
    padding: "0 24px"
    height: "52px"
  button-primary-hover:
    backgroundColor: "{colors.gold-hover}"
  button-secondary:
    backgroundColor: "{colors.bg}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0 20px"
    height: "44px"
  button-secondary-hover:
    backgroundColor: "{colors.surface-2}"
  button-quiet:
    backgroundColor: "transparent"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.sm}"
    padding: "0 20px"
    height: "44px"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "10px 12px"
---

# Design System: Sixty

## Overview

A trunk stands in a dark room, lit hard from one side. Wood is dated by matching its rings to a record, and Sixty dates audio the same way, so the trunk is the explanation and not a decoration. Its rings are the grid's real readings. The notch in it is where a recording goes, and a recording that is found drops in, ring to ring, and turns to gold.

The page around it stays out of the way: near-black, bone-coloured text, one gold action, plenty of nothing. There is one object, the trunk. The visitor can handle it: turn it, run across its rings, hear them. Further down the page the same trunk explains itself.

## Colors

- **Night** (bg) carries everything. Surface steps are only for fields, notes and hover.
- **Bone** (ink, ink-2, muted) is the lit wood, and all text.
- **Grid blue** (grid) is the grid's own data: the low rings on the trunk, the lines along the cut, the grid's line beside a recording's. Its light step (link) is for links, focus and selection.
- **Gold** is the answer and the main action. It is a surface, never text.
- **Red and amber** (bad, warn) are for failure and warnings. "Can't tell" is an answer, so it stays gray.

**The Gold Rule.** Gold appears on a found recording and one button per screen. If everything is gold, nothing was found.

**The Grid Is Blue Rule.** Blue marks the grid's data; the recording is bone until it is found.

## Typography

One family, Commissioner, in two voices. Titles use its flare and volume axes in full, at weight 800, so the strokes open like chisel cuts. Text uses the same letters plain. Times and shares are set large and light (`type-figure`), because the thin numerals beside the heavy titles are what the eye goes to first.

Sentence case everywhere. No all-caps labels, no mono except values people copy (links, hashes).

## Elevation

Flat. The trunk is the only thing with light and shadow on it; nothing in the interface casts one.

## Shapes

Square cuts. Radius is 2px on controls and 4px on fields, notes and charts. Circles are for the rings and the live dot.

## Components

### Stage
`Stage` is the trunk with words over it: the title at its top left, what to do or what was found at its bottom left, and what a touched ring reads at its top right. Until one is touched, the home page counts the seconds recorded so far there. On a phone they stack. The home page and every result page stand on it. Files can be dropped anywhere on it.

### Trunk (signature)
three.js, loaded on demand, in `src/screens/check/trunk/`.
- **Rings are data.** Time runs outward. Height is the reading; each ring line is five seconds, or more on a long recording. The blue line along each cut is the same readings as a graph. Only the bark, cracks and grain are invented.
- **The wedge is the recording.** Once picked it shows its own loudness, read on the visitor's device. Once found it shows its hum. In the example the trunk is the grid's log, on the same scale, so the two surfaces meet because the numbers do. For a visitor's recording the rings are its own hum too, and the words say so: the grid's readings never leave the server.
- **Steps:** `empty` (the notch asks), `held` (the wedge hovers while it is sent, or while something stops it from being sent), `searching` (it tries the notch), `seated` (it drops, then gold spreads outward), `lost` (it stays out, dimmed).
- **By hand:** hover or touch reads a ring, drag turns the trunk, arrow keys move along the rings, and "Hear the rings" sounds whatever is under the needle.
- **Never shown:** the live log, or the grid's frequency now: either would help someone forge hum. Nor the grid's readings for a visitor's recording, which would let someone check guessed hum. The trunk carries the public four-minute example, or the visitor's own hum.

### Proof
The second thing on the home page, before any explanation: one real recording, what two copies of its file say, and what Sixty said about both. Sixty's answers sit on gold; the file's wrong date is struck out. Every figure here comes from a check we ran. Under it lies the slab.

### Slab
The grid's log as a long piece of wood with the bark still on its edges, its height the readings, and the recording as a thinner piece carved by its own hum, lying on top. Drag the recording along: it can't sink into the wood, so it rides on the ridges everywhere but the one place it belongs, where it drops flush and turns to gold. How high it rides is worked out from the two sets of readings (`contact.ts`), not animated. Let go and it slides home. Without WebGL the two hums are drawn as a chart.

### Story
How it works, on the home page: one trunk that stays put while three short chapters scroll past. It is a tree with yearly rings, then the grid, then gives up a slice that tries the notch and drops back in gold. Labels run up or down from a ring on a thin line, and point at real places: the example's fastest and slowest second, not any ring.

### Results
The time is the result: large, with the zone beside it, the day under it, and the odds in one line. No tag, no link field: a result's page is its own link.

### Buttons
`Button`, `LinkButton`, `FileButton`. Primary is gold, secondary is outlined, quiet is a label. At least 44px tall on phones.

### Trace chart
A found recording's hum as a thin bone line around 60 Hz. It is the trunk's plain version, and the one screen readers get a summary of.

## Do's and Don'ts

- **Do** keep to one 3D object, the trunk, with one of it on screen at a time.
- **Do** keep a frame under 8 ms on a laptop: bake what never changes, and redraw shadows only when something moved.
- **Do** name the type role (`type-display`, `type-title`, `type-heading`, `type-subheading`, `type-figure`), never a raw size, for a heading.
- **Do** give every motion a still version: with reduced motion the trunk goes straight to where each step ends.
- **Do** keep the drawn version (`Drawing`) working; it stands in where there is no WebGL.
- **Do** say when something is the example, and give the day with any time read off the rings: they are never live.
- **Don't** add colours outside `theme.css`.
- **Don't** put relief on the trunk that isn't a reading (the plain tree in the story is the one exception, and says it is a tree), or animate a result the API hasn't given.
- **Don't** explain in the interface what the picture already shows.
- **Don't** use gold for text, decoration or a second button.
