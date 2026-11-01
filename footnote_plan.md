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

### Phase B — layout: approximate footnotes  **DONE (horizontal single-column)**

The feature is **approximate footnotes (horizontal single-column)** — Route B,
not true GCPM. `float: footnote` is marked via a string-set marker +
`position:absolute; visibility:hidden`; the hidden note keeps its static inline
position so the call x follows the preceding content. `PrintContext` measures
one line model (marker font + text, wrapped at the layout width) and shares it
with the painter. It maps notes to pages, shrinks each page's usable height by
the measured note area, iterates until the slices converge, and truncates each
page's notes cumulatively to the reserved band. The GTK paint draws the stored
lines (never re-wraps) inside the freed content band. If the slices do not
converge, the solver publishes bounded uniform slices and sets an observable
non-convergence flag; the painter then uses the bottom-margin fallback.

A supported note that exceeds the reserved band continues on later pages
(`footnote-policy: auto`), up to four continuation parts, with the call marker
only on the first part. A call that reservation pushes across a page boundary is
the existing non-convergence case: continuation is disabled and the fallback
paints the note. `footnote-policy: line|block` is not implemented.

The bottom-margin fallback keeps all words at or above the supported 8.5 mm
bottom margin. Below that the painter scales the first line into the available
band and drops trailing lines at the footer top (a clip path is not enough
because extracted text ignores it), logging the truncation. Truncating one note
does not skip the remaining notes on the page. Because
the fallback paints in the bottom margin, it may overprint bottom margin boxes.
Unsupported shapes fall back to the bottom-margin path: vertical/flipped
writing, RTL call anchoring, tiled pages, multi-column, block-level notes,
author `left`/`right` insets, rich note content (images/bold runs),
`footnote-policy: line|block`, and clip-window line cuts. Multi-column and tiled
fallbacks are recorded as untested limitations: print forces one column
(`RenderBlockFlow.cpp`) and wide content is clipped to one tile
(`LocalFrameView.cpp`). Remaining: true footnote subtree layout, `line|block`
policies, vertical reflow, and removal of the parser rewrite. (Original plan:)
1. During print layout, collect elements with `float: footnote` per page.
2. Reserve a bottom area on each page (a `FootnoteArea` child of the page's
   block), place the footnote content there in order, and draw a separator.
3. Iterate: lay out → compute page membership → account for footnote area height
   → relayout (bounded, e.g. 2–3 passes) until page membership stabilises.

### Phase C — markers + paint

Call and note markers are painted; page-height reservation is implemented for
horizontal single-column documents. Overflow policy/continuation and the real
footnote subtree remain.
1. `::footnote-call` at the reference point (superscript `counter(footnote)`).
2. `::footnote-marker` at the start of each footnote.
3. Paint the footnote area within the page's bottom margin region.

### Phase D — tests
- Call marker and footnote text on the same page.
- Footnote pushes content; pagination stays consistent across passes.
- Multiple footnotes numbered in order; a footnote that would overflow moves to
  the next page (or is truncated) per policy.

## Blocker / prerequisite

The fixed-point loop now lives in `PrintContext::computePageRectsWithPageSizeInternal`
(vertical-height slices over the continuous print layout). The shipped path is
an approximation: it keeps the clip-window solver and does not fragment the
footnote subtree. True GCPM still needs actual footnote
fragmentation/continuation and removal of the parser rewrite; see
`plans/001-true-gcpm-footnotes.md` for the remaining phases.

## Recommendation

Land Phase A (parsing/types) first so the CSS is recognised and the CSSOM is
correct; then decide between (i) native layout integration in the print
orchestration, or (ii) an engine two-pass approximation.
