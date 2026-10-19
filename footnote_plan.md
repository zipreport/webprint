# Footnotes (`float: footnote`) — implementation plan

WebKit (and the browsers) do not implement CSS GCPM footnotes. This is the one
remaining paged-media feature; it is **layout-scale**, unlike the margin-box /
running-string work. This document starts it with a concrete, phased design.

## Feature definition (CSS GCPM)

- `float: footnote` removes an element from normal flow and places its content
  in the footnote area at the bottom of the page where its call appears.
- The call is a marker at the reference point (`::footnote-call`), and the
  footnote itself gets a marker (`::footnote-marker`), numbered by
  `counter(footnote)`.
- The footnote area grows from the bottom margin; content pagination must
  reserve space for it.

## Why it is layout-scale

- Page numbers / page membership are only known after layout; the footnote area
  consumes content height and therefore **changes pagination** → iterative
  layout, like `target-counter` Phase 3.
- It touches: the `float` value type, generated-content pseudo-elements, the
  line/block layout of the footnote area, and the print pagination loop.

## Phased plan

### Phase A — parsing / types (no visible change)
1. `float`: add a `footnote` value to `Style::Float` (currently keyword-based) as
   a VariantLike alternative, or a dedicated `FloatFootnote` flag in the
   computed rare data. Keep layout treating it as `none` for now.
2. Pseudo-elements: add `PseudoElementType::FootnoteCall` and
   `PseudoElementType::FootnoteMarker` (CSS parser `::footnote-call` /
   `::footnote-marker`).
3. `counter(footnote)`: a footnote counter incremented per footnote in document
   order (reuse `RenderCounter`).

### Phase B — layout: footnote area  **DONE (approximation)**

`float: footnote` is marked via a string-set marker + `visibility:hidden`;
`PrintContext::footnotesForPage()` collects them per page; the GTK paint draws a
separator + `N. text` at the page bottom. Does NOT push body content, and the
call marker is not drawn yet. (Original plan:)
1. During print layout, collect elements with `float: footnote` per page.
2. Reserve a bottom area on each page (a `FootnoteArea` child of the page's
   block), place the footnote content there in order, and draw a separator.
3. Iterate: lay out → compute page membership → account for footnote area height
   → relayout (bounded, e.g. 2–3 passes) until page membership stabilises.

### Phase C — markers + paint

(Phase B draws the footnote block; the superscript call marker and true
space-reserving reflow remain.)
1. `::footnote-call` at the reference point (superscript `counter(footnote)`).
2. `::footnote-marker` at the start of each footnote.
3. Paint the footnote area within the page's bottom margin region.

### Phase D — tests
- Call marker and footnote text on the same page.
- Footnote pushes content; pagination stays consistent across passes.
- Multiple footnotes numbered in order; a footnote that would overflow moves to
  the next page (or is truncated) per policy.

## Blocker / prerequisite

Phases B–D need a second layout pass with page-rect recomputation, which lives in
the GTK print orchestration outside `WebPrintOperationGtk` — the same blocker
as `target-counter` Phase 3. Doing it natively therefore requires owning that
orchestration (a larger, multi-session change). An engine-level approximation is
possible but cannot place content at the true page bottom reliably.

## Recommendation

Land Phase A (parsing/types) first so the CSS is recognised and the CSSOM is
correct; then decide between (i) native layout integration in the print
orchestration, or (ii) an engine two-pass approximation.
