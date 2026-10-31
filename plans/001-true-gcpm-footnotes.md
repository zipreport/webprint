# Plan: true CSS GCPM footnotes

Status: **phase 2 implemented** on branch `feature/gcpm-footnotes`
(measured reservation + horizontal pagination solver + reserved-band paint).
Phases 5–8 remain.

Related: `footnote_plan.md` (original phased sketch), `docs/architecture/overview.md`.

## Goal

Replace the current "paint footnotes in the page margin" approximation with
real CSS GCPM behavior:

- `float: footnote` removes the note body from normal flow and keeps an inline
  **call marker** at the reference point.
- The note body is laid out (wrapped, styled, fragmented) in a **footnote area
  at the bottom of the page content box**.
- Body content **reserves space** for the footnote area; pagination is
  recomputed until page membership and page count are stable.
- Overflow is deterministic: a note that does not fit follows
  `footnote-policy` (move the call/block, or continue the note on the next
  page) instead of shrinking into an overlap.
- Page-dependent outputs (`counter(pages)`, `target-counter()`, named pages,
  `:blank`, `string()` first/last) use the **final** pagination.

## Non-goals (this plan)

- Full `footnote-display: compact` typography and marginal-note variants.
- Footnote balancing across columns.
- Changing WebKit's screen layout: everything is gated to print mode.

## Current state (baseline)

- `CSSParser.cpp` rewrites `float: footnote` into
  `string-set: wpfootnote content()`, `position: absolute`,
  `visibility: hidden`; the renderer is retained only to find the call
  position and read text.
- `PrintContext::computeFootnotes()` maps hidden renderers to pages using the
  uniform `pageRects()`; `footnotesForPage()` returns text + pseudo styles.
- `WebPrintOperationGtk` paints a separator and `N. text` in the bottom margin.
  Long notes wrap/shrink to 50% and then overlap upward.
- The earlier variable-height attempt (patch 0020) reserved a hard-coded 16px
  per call and was removed because it never re-evaluated membership or real
  heights.

## Design

### A. Measurement

1. Keep the hidden footnote box but give it the footnote-area width
   (`width: 100%`, left-aligned) so its layout height is the wrapped height at
   the real content width. Remove `position: absolute` later, once the note is
   moved into the footnote area for real.
2. Record `height` (layout px) and document `top` for every footnote in a
   document-order list, independent of page rects.
3. Phase 2 uses the measured height; Phase 4 replaces the hidden-box
   measurement with the actual footnote-area layout.

### B. Pagination solver

Add `PrintContext::computeFootnotePageRects(...)`, called from
`computePageRectsWithPageSizeInternal` after the base page size is known.

```
entries = collectFootnotes()                  // {top, height} in document order
slices = uniform slices (current behavior)
repeat up to 4 passes:
    reserved[p] = sum(height of entries whose call top is in slices[p])
    clamp reserved[p] to <= 3/4 page height
    slices = re-slice [blockStart, blockEnd]:
        usableHeight[p] = pageLogicalHeight - reserved[p]
    if slices and page count unchanged: stop
```

- Horizontal, single-column only in Phase 1. Vertical and tiling fall back to
  the current margin behavior until Phase 5.
- Start each page at the previous page's `usableHeight`, so content that was in
  the reserved band flows to the next page.
- Snap boundaries to legal line/block positions in Phase 3.
- Bound passes and fall back to uniform pagination if no fixed point is found.

### C. Pairing calls to notes

- Numbering stays in document order.
- Page membership is derived from the **final** slices, not from the first
  layout.
- Store the page's usable height with each footnote so the call marker maps
  through the same layout-to-device scale as the body.

### D. Paint

- Body: `spoolPage` already clips to `pageRect`; with a shorter rect the body
  stops above the footnote area.
- Area: paint the separator + notes in the freed band at
  `contentTop + usableHeight`, not in the page margin.
- Use the measured height for the band; keep the existing text painter until
  Phase 4 paints the real footnote subtree.
- Vertical writing keeps the block-end margin behavior until Phase 5.

### E. Model cleanup (Phase 4)

- Remove the parser rewrite; make `Float::Footnote` a real out-of-flow value.
- Move the note renderer into a per-page footnote container during print
  layout; keep only an inline call placeholder at the reference.
- Add `footnote-policy` and `footnote-display` handling.

## Milestones

| # | Deliverable | Done when |
|---|---|---|
| 1 | Plan + branch | **done** — branch `feature/gcpm-footnotes` |
| 2 | Real measurement | **done** — hidden note spans the content width (`left:0; right:0`) and its laid-out height is recorded |
| 3 | Pagination solver (horizontal) | **done** — usable page heights shrink by measured note height, 4-pass fixed point, stable (27/27 pages over repeat renders) |
| 4 | Reserved-area paint | **done** — notes paint in the freed content band; body no longer overlaps; `counter(pages)` reflects the new count |
| 5 | Overflow policy | note that does not fit moves/continues deterministically; no shrink-overlap |
| 6 | Model cleanup | `float: footnote` no longer rewritten to absolute/string-set; call stays inline |
| 7 | Vertical + page selectors | vertical block-end area; named pages, `:blank`, `counter(pages)`, `target-counter()` consistent |
| 8 | Tests + docs | new render tests, WPT candidate, docs updated; full suite green |

## Test matrix

- Long note pushes body text to the next page; body never overlaps the note.
- Multiple notes on one page; numbering follows document order.
- Note with inline markup/image keeps its styling.
- A note taller than the allowed area follows the overflow policy.
- Same document rendered twice has identical page count and page membership.
- `counter(pages)` and `target-counter()` match the final page count.
- Vertical writing: area on the block-end edge, no overlap.
- Named pages / `:first` / `:blank` still select the right rules.

## Risks

- **Fixed-point oscillation:** moving a call changes the note set, which moves
  the call again. Bound passes and prefer the previous stable state.
- **Line splitting:** a reduced page boundary can cut a line. Snap to line
  boxes before declaring Phase 3 done.
- **Measurement vs. paint mismatch:** the hidden box must lay out at the same
  width/fonts as the painted area, or reserved space and painted text diverge.
- **Page-dependent caches:** `targetPages`, `:blank`, named pages and margin
  strings must be computed after the final slices.
- **Vertical/flipped writing:** page-rect accumulation differs; keep it out of
  Phase 1 rather than risk wrong geometry.

## Rollback

All changes are in the WebKit fork patch series; the engine and worktree branch
can be reverted without touching application code. Keep the current
margin-painting path behind a fallback (no footnote area fits) until the solver
is proven.
