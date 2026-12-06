---
name: The Rookery
description: Engraved field-guide plates explain the delivery sequence and its feedback paths. The Night Flight Chart guides pull request decisions.
colors:
  raven-navy: "#042458"
  route-cobalt: "#0050CC"
  mist-paper: "#E3E9F7"
  chalk-paper: "#F6F7FA"
  drafting-graphite: "#47577A"
  signal-orange: "#DC6C36"
  dispatch-paper: "#F0EBE5"
  night-paper: "#14161B"
  night-sheet: "#1B1E25"
  night-chalk-ink: "#ECEEF3"
  night-graphite: "#A7AFC0"
  night-cobalt: "#93AEEF"
  night-signal: "#E08A5E"
  night-dispatch: "#29251F"
  signal-ink: "#963E12"
  night-mist: "#242A36"
  night-signal-ink: "#F0A57E"
  chart-day-ground: "#F1EDE0"
  chart-day-sheet: "#FBF9F2"
  chart-day-raised: "#E6ECF1"
  chart-day-ink: "#0F1B33"
  chart-day-muted: "#4A5568"
  chart-day-line: "#CDCBBD"
  chart-day-control: "#66728A"
  chart-day-accent: "#B8300E"
  chart-day-accent-ink: "#FFFFFF"
  chart-day-attention: "#8A4B00"
  chart-day-notready: "#5A3EA6"
  chart-day-yourcall: "#1B5E9B"
  chart-day-ready: "#1B6042"
  chart-day-add: "#0B5D3B"
  chart-day-add-wash: "#E6F1EA"
  chart-day-del: "#8F2A1F"
  chart-day-del-wash: "#F6E7E3"
  chart-night-ground: "#0A1021"
  chart-night-sheet: "#16233D"
  chart-night-raised: "#1D2C4B"
  chart-night-ink: "#F2F2E9"
  chart-night-muted: "#AEB9CC"
  chart-night-line: "#2E3E5E"
  chart-night-control: "#7C8FB3"
  chart-night-accent: "#FF4D2E"
  chart-night-accent-ink: "#0A1021"
  chart-night-attention: "#FFB36B"
  chart-night-notready: "#CDB4FF"
  chart-night-yourcall: "#9CCBFF"
  chart-night-ready: "#8FD3B4"
  chart-night-add: "#9BD3B5"
  chart-night-add-wash: "#14302B"
  chart-night-del: "#F0A99D"
  chart-night-del-wash: "#3A2028"
typography:
  display:
    fontFamily: "Didot, 'Bodoni 72', 'Bodoni MT', Georgia, serif"
    fontSize: "2.6rem"
    fontWeight: 400
    lineHeight: 1.08
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Baskerville, 'Libre Baskerville', 'Baskerville Old Face', Georgia, serif"
    fontSize: "1.2rem"
    fontWeight: 600
    lineHeight: 1.3
  body:
    fontFamily: "Baskerville, 'Libre Baskerville', 'Baskerville Old Face', Georgia, serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"
    fontSize: "0.72rem"
    fontWeight: 650
    lineHeight: 1.4
    letterSpacing: "0.04em"
  control:
    fontFamily: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"
    fontSize: "0.82rem"
    fontWeight: 400
    lineHeight: 1.5
  mono:
    fontFamily: "ui-monospace, 'SF Mono', Menlo, Consolas, monospace"
    fontSize: "0.8rem"
    fontWeight: 400
    lineHeight: 1.55
  chart-title:
    fontFamily: "'Palatino Nova', Palatino, 'Book Antiqua', Georgia, serif"
    fontSize: "1.375rem"
    fontWeight: 400
    lineHeight: 1.25
  chart-body:
    fontFamily: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
rounded:
  card: "2px"
  circle: "50%"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  gutter: "28px"
  measure: "30rem"
components:
  chart-card:
    backgroundColor: "{colors.chart-day-sheet}"
    textColor: "{colors.chart-day-ink}"
    typography: "{typography.chart-body}"
    rounded: "{rounded.card}"
  chart-control:
    backgroundColor: "{colors.chart-day-sheet}"
    textColor: "{colors.chart-day-ink}"
    rounded: "{rounded.card}"
    padding: "5px 12px"
  chart-primary:
    backgroundColor: "{colors.chart-day-accent}"
    textColor: "{colors.chart-day-accent-ink}"
    rounded: "{rounded.card}"
    padding: "5px 12px"
  chart-notes:
    backgroundColor: "{colors.chart-day-sheet}"
    textColor: "{colors.chart-day-ink}"
    rounded: "{rounded.card}"
    padding: "8px 12px"
  chart-call:
    backgroundColor: "{colors.chart-day-notready}"
    textColor: "{colors.chart-day-accent-ink}"
    rounded: "{rounded.card}"
    padding: "0 10px"
  chart-rail:
    backgroundColor: "{colors.chart-day-ground}"
    textColor: "{colors.chart-day-ink}"
    padding: "8px 20px"
---

# Design System: The Rookery

## Overview

**Creative North Star: "The Returning Field Dispatch"**

The Rookery looks like a natural-history field manual laid over a working draft table. Cool mist-blue paper, engraved navy corvids, graphite mechanisms, and measured construction lines make the work feel studied and practical rather than mythical or corporate. The result should make the technical system clear while retaining the warmth and memory of a hand-kept field guide.

On an explanatory plate, every illustration explains an operation. Huginn and Muninn carry, inspect, install, select, or return knowledge; they do not pose beside an abstract idea. Routes and mechanisms show the order of work, where observation happens, and how feedback returns. One restrained orange signal marks the intervention, dispatch, or return that matters most. Scenes may change across repository-owned explanatory visuals. Each should show the same connected system, with evidence moving forward and distinct feedback paths improving future work.

The Review Round uses a working-page variant called Night Flight Chart. The operator reads a diff at a particular commit, considers a recommendation and records a verdict. The interface uses the same two ravens as the plates. Huginn opens the round and Muninn marks the record of past merges.

**Key Characteristics:**

- Cool drafting paper with faint grain, registration marks, and construction geometry.
- Natural-history corvid engraving paired with graphite field mechanisms.
- Cobalt paths that distinguish delivery from feedback and a scarce orange signal that explains intervention or return.
- Wide, calm compositions with enough negative space to survive GitHub rendering at reduced sizes.
- Characters whose physical action carries the meaning of the explanation.

## Colors

On explanatory plates, navy signals authority, cobalt shows the sequence, and blue-gray defines supporting structure. Reserve orange for the moment that changes the state of the work.

### Primary

- **Raven Navy:** Use for corvid engraving, dominant titles, strong outlines, and the darkest explanatory labels.
- **Route Cobalt:** Use for delivery paths, feedback currents, sequence arrows, stage numbers, and supporting banner copy. It should guide the eye, not become a broad decorative fill.

### Secondary

- **Signal Orange:** Use only for dispatch seals, active interventions, pressure points, and the return into another pass.
- **Signal Ink** (`#963E12`): The text ink for the words beside an orange mark. Signal Orange reaches only 3.1:1 on Chalk Paper, too little for text, so the words take Signal Ink, which reaches 6.5:1 on Chalk Paper and 7.0:1 on a white sheet.

### Neutral

- **Mist Paper:** The ground for illustrated scenes: the banners and corvid plates. It is the cool, lightly grained paper the Illo character pack draws on, so the value varies a little across a plate. Keep it pale enough that dark engraving remains crisp.
- **Chalk Paper:** The ground for charts, tables, and diagrams. It is Mist Paper lifted almost to white, so the data is the darkest thing in view and small labels stay readable inside a GitHub page. A 1px Drafting Graphite hairline at 32% opacity holds the plate on a white page.
- **Drafting Graphite:** Use for secondary mechanisms, hatching, folds, measurements, small labels, and quiet construction detail.
- **Dispatch Paper:** Use for carried notes, envelopes, and evidence artifacts that need to separate from the cool ground.

### Named Rules

**The Orange Means Intervention Rule.** On a plate, orange identifies the action, handoff, or return that changes the state of the workflow; it is never a general-purpose accent.

**The Ink Hierarchy Rule.** Raven Navy explains the subject, Route Cobalt explains movement, and Drafting Graphite explains supporting structure.

**The Two Papers Rule.** Mist Paper carries a scene; Chalk Paper carries data. A figure whose job is to be read, not looked at, goes on Chalk. Text inks must reach 4.5:1 on their paper, and Drafting Graphite does on both.

### Night Paper

Night Paper is the graphite-ground variant for explanatory plates. Keep chalk ink, graphite structure, cobalt routes and the orange intervention mark readable against it.

### Night Flight Chart

Working pages follow the system theme until the operator chooses one. The day chart has a warm paper ground and a lighter sheet. The night chart has a navy ground and a lighter navy sheet with chalk ink. Use the chart's raised surface for the recommendation. Hairlines divide related content; controls use the stronger edge.

**The Working-Page Signal Rule.** The amber accent marks the active card, its position in the rail, keyboard focus and the primary action. A separate diamond and a written reason mark something requiring attention. Violet, blue and green distinguish the three recommendation calls, each with its name visible.

## Typography

**Display Font:** Didot for the primary title in repository-owned banners.

**Supporting Font:** Baskerville Semibold for subtitles and diagram labels; a compact bold sans-serif is acceptable only for dense explanatory labels where it is demonstrably easier to read.

**Character:** Type should feel printed into a field guide, not overlaid by a product interface. The repository's Markdown body remains native to GitHub; this typography guidance applies to repository-owned visual assets.

### Hierarchy

- **Display:** Large, high-contrast serif titles with compact line spacing. Use only for the identity or subject of a wide banner.
- **Subtitle:** Smaller, weightier serif text in Route Cobalt. Keep it declarative and short enough to read when the image is scaled down.
- **Diagram Label:** Compact, sturdy lettering placed directly beside its stage or mechanism. Numbering should reinforce the path rather than act as decoration.

### Named Rules

**The Printed-In Rule.** Lettering must share the illustration's ink hierarchy and perspective while remaining real typography; never ask the raster artwork layer to render essential copy.

**The Family Restraint Rule.** Use one display treatment and one explanatory treatment within an asset. Name an exact font family only when the editable source uses it.

**The Layered Type Rule.** Keep essential lettering as real typography over a text-free illustration plate, retain the editable source, and export the shipped raster losslessly.

The workflow banner keeps its illustration and typography in separate production layers. `docs/assets/the-rookery-workflows-banner-artwork.webp` holds the text-free ropeway, its delivery wire, and its two return lines. `docs/assets/the-rookery-workflows-banner.svg` adds the Didot title and the Baskerville supporting copy and labels. The shipped WebP is a lossless render of that editable source, so later copy changes should update the vector text layer rather than regenerate the illustration.

The README banner follows the same pattern. `docs/assets/the-rookery-readme-banner-artwork.webp` holds the text-free artwork, in which Huginn comes home to a treetop rookery with a sealed field note; `docs/assets/the-rookery-readme-banner.svg` adds the Didot title and the Baskerville tagline, "A field guide to how I build with AI." Its matching WebP is the lossless rendered asset used by the README.

One explanatory plate follows the banner pattern at 1664 × 936. `docs/assets/prioritization-leverage.svg` sets the leverage formula in italic Baskerville on the slate of `docs/assets/prioritization-leverage-artwork.webp`, where Huginn finishes the fraction bar in orange chalk; the SVG extends that bar to the width of the denominator. Its matching WebP is the lossless render the page uses.

The testing diagrams use HTML sources in `docs/assets/testing-flow.html` and `docs/assets/testing-safeguards.html`. Both sit on Chalk Paper inside the same hairline as the charts. The flow view ships as `docs/assets/testing-flow.svg`, which carries the styles and real typography into the Markdown page. The safeguards view ships as `docs/assets/testing-safeguards.webp`, a lossless 2240 × 1300 render of its HTML source. The prevention pyramid widens from a small Chalk Paper tip to the code-design base in `#DEE2EC`. Cool paper tones deepen toward the base. Labels sit inside the three lower tiers, with a short leader for instructions at the tip. The source links the approved Muninn artwork from `docs/assets/muninn-descending-delivery.png`: he flies in beside the checks layer with a learned check in his talons. Keep that artwork separate from the editable labels, and update the HTML source before exporting the SVG or the WebP.

### Routing charts

`scripts/routing/evidence.py` generates the routing chart `docs/assets/routing-base.svg`, the frontier chart `docs/assets/routing-frontier.svg`, and the shareable table `docs/assets/routing-table.svg` from the data in `docs/routing/`. Regenerate them with the script and never edit them by hand.

- **Type and paper.** The Didot title and Baskerville labels are real SVG text on Chalk Paper, inside its graphite hairline. Drafting Graphite carries the chart's structure.
- **Provider colors.** Each provider has one color, taken from its logo and set in `docs/routing/chart.json`: Anthropic terracotta (`#C15F3C`), Google blue (`#2F6FDB`), and xAI black (`#050505`). OpenAI's logo is black like xAI's, so OpenAI takes a green (`#0E8F6E`). The terracotta, blue, and green are darkened from their brand values until each line reaches at least 3:1 against Chalk Paper.
- **A deliberate departure.** These colors depart from the house palette on purpose, so a reader recognizes each provider, and all four separate on Chalk Paper for normal and color-blind vision.
- **Models and efforts.** A dash tells one provider's models apart, and every line is labeled with its model. Each effort has its own marker shape, named once in a key under the subtitle, so no point needs an effort label.
- **Labels.** Every label sits at the nearest spot clear of lines, points, and other labels, with a thin leader when it has to move away. Names and labels are set in navy text beside a sample of the line, never in the line's own ink.
- **Best-value mark.** A model's best-value effort sits in a soft tint of its line's color, edged with a 1px ring of the same color, so the mark belongs to its model rather than adding a navy layer over the lines. The tint goes under every line and point and the ring over them. The key shows the same mark in Raven Navy.
- **Frontier chart.** The frontier chart marks the frontier instead of best-value efforts: a soft Raven Navy band with a dashed navy line runs under every line and point, and a 1.6px navy ring circles each setting on it. Models the routing page routes keep their provider colors; every other model is a Drafting Graphite dotted line, keyed as not routed here. A name is bold when its model has a setting on the frontier.

### Working-page type

Use the local Palatino stack for the round heading and PR titles. Use upright system sans for explanations, including the ELI5, labels and controls. Set labels in sentence case. Diff excerpts and shortcut keys use the local monospace stack. The page loads no fonts.

## Layout

On a wide chart, a 300px navigation rail sits beside cards up to 1020px wide. The card puts the explanation beside the facts, with the recommendation and verdict controls below. At widths below 1100px the rail opens from Jump. At 980px and below, facts follow the explanation in a single column. At phone widths the verdict choices form a two-by-two grid and the notes field spans the card.

The README introduces Huginn and Muninn with the card-cabinet scene in `docs/assets/huginn-and-muninn.svg`. Huginn waits with one more field note while Muninn pulls open a drawer in an overstuffed cabinet to make room for it. The SVG links the text-free plate `docs/assets/huginn-and-muninn-artwork.png` and keeps their names, roles, and caption as editable Baskerville text. The README shows `docs/assets/huginn-and-muninn.webp`, a lossless 1672 × 1121 render of that SVG. Update the vector text for copy changes, preserve the separate artwork plate, and export the WebP again.

The README banner uses a wide landscape canvas (1600 × 640). The workflow banner is 1600 × 704 to give its tagline and delivery labels more vertical space. They depend on large silhouettes, sparse text, and generous negative space so the image retains a clear reading when GitHub scales it to the content column. Choose dimensions for future explanatory visuals based on where people will view them. Do not reuse dimensions from a removed asset format by default.

A banner should make its main elements clear at first glance. Give the title a clear area, make the corvid's action dominant, and place a route or mechanism across the remaining space. Other explanatory visuals should concentrate on one job or relationship at a time. The mechanism should be readable before the texture, and the subject should face or move into the next meaningful area of the composition.

The approved workflow banner uses an aerial ropeway. Five posts carry one instrument each for Research, Plan, Design, Build, and Ship from left to right, joined by a delivery wire with a single arrowhead. Huginn clips a dispatch satchel onto the wire at the left while Muninn winds a reel at the right. The labels sit on clear paper above the instruments. A cobalt line returns improvements to the posts, and a separate orange line runs through the learning notebook to the first post. The adjacent prose explains how Maintain creates repository memory and Learn returns a better question to Research. This arrangement is specific to the workflow explanation, not a template for every future asset.

**The Causal System Rule.** Show the five delivery jobs as an ordered sequence and each feedback process as its own path to the stages or input it changes. Never force distinct feedback loops into a false serial sequence, and never flatten the system into repeated equal containers.

**The Reduced-Size Test.** At ordinary GitHub content width, the five-job delivery order, repository-wide improvement path, and return of a better question to Research must remain understandable before a reader zooms into the engraving detail.

## Elevation & Depth

The illustrations show physical depth without glossy card shadows, bloom, or floating UI layers. Depth comes from engraved hatching, paper folds, perspective, overlap, line-weight changes, and the contrast between dark subjects and pale field geometry.

**The Drawn Depth Rule.** On plates, create depth with physical overlap, perspective, and line density; do not simulate it with product-UI drop shadows or glow.

## Shapes

Organic corvid silhouettes break against precise field geometry. Circular route nodes, seals, apertures, calibration rings, and return loops repeatedly mark the state of the work. Straight-edged jigs, gates, frames, and folded paper give each abstract job a physical form. Corners follow the depicted material. Cut paper may soften; wood and metal keep constructed edges. Do not apply one generic rounded-card radius throughout the scene.

**The Mechanism Has Consequence Rule.** Every aperture, gate, jig, ring, or bridge must make the stage's operation clearer; remove decorative machinery that does not change the explanation.

## Components

### Review Round working page

- **Header.** Huginn flies beside the round title in the sticky bar. Progress, copy, keyboard help and the theme switch remain within reach while reading. The small ticks below the bar hold the chart edge as cards scroll underneath.
- **Flight line.** Each PR occupies one stop on a vertical line, with its title and call. The circle grows with verification effort times undo cost. An unscored PR gets an open circle. The active stop carries an outer accent ring.
- **Decision card.** Show the PR title, metadata, what it does and its ELI5. On desktop the description runs at most 56ch wide. At 720px and below the card header repeats the recommendation so it stays visible before a long description. Keep the reason directly above the four verdicts. Choosing a verdict gives that button a solid ink fill. Use the active border for keyboard position. All four choices start empty. “Request changes with this note” selects that verdict and appends the note. The help text explains how the local choices reach GitHub after copying, pasting and confirmation.
- **Evidence.** What it changes, Evidence and Risk each open independently. Keep the description, ELI5 and recommendation visible while their details are closed. Label additions and deletions in code with signs as well as diff colors.
- **Controls.** Use a narrow edge, a 2px radius and a visible focus outline. Controls are at least 36px tall for a pointer and 44px for touch. At 720px and below the toolbar targets reach 44px even with a fine pointer. Let the notes field grow with its contents. A floating navigation or help panel gets a restrained shadow. When focus is inside help, card shortcuts are suspended.
- **Merged audit.** Muninn perches at the audit heading. Counts and dates describe what was checked, and each listed merge explains why the recorded authority failed.

## Do's and Don'ts

### Do:

- **Do** give a raven on an explanatory plate a job. Show Huginn or Muninn carrying a dispatch, operating a mechanism, inspecting a handoff, or returning a signal.
- **Do** use Route Cobalt and shape or direction together, so paths remain understandable without color.
- **Do** distinguish the Delivery Sequence, Repository Learning Loop, and Personal Learning Loop by position, labels, direction, and mechanism as well as color.
- **Do** keep Signal Orange scarce and attach it to one meaningful intervention or return.
- **Do** preserve calm negative space and a strong silhouette before adding paper grain, coordinates, hatching, or registration marks.
- **Do** write meaningful alt text that states the mechanism, sequence, and return represented by the image.

### Don't:

- **Don't** turn the workflow into a generic equal-card flowchart or consulting-deck diagram.
- **Don't** present Research, Plan, Design, Build, Ship, Maintain, and Learn as one seven-step serial loop; Maintain and Learn are distinct feedback loops with different destinations.
- **Don't** pose a raven on an explanatory plate beside an idea it is not performing; removing the bird should break the explanation.
- **Don't** use broad orange fills on a plate, multiple competing accents, glossy gradients, or interface-style shadows.
- **Don't** drift into novelty mascot art or Norse-fantasy ornament that overwhelms the technical mechanism.
- **Don't** imply that the system learns autonomously; the return mythology supports the operator's deliberate learning loop.
