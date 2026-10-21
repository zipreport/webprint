# P9 plan: vertical writing and tiled columns

## Measured current state

- Page splitting already follows the view writing mode:
  `PrintContext.cpp:182-211` derives page rects from
  `renderView()->writingMode()`. A `writing-mode: vertical-rl` document with
  ~30 paragraphs paginates normally (13 A5 pages).
- Margin boxes/footnotes are painted independently in page-device coordinates
  by `WebPrintOperationGtk::renderPage`:
  - top/bottom bands draw text horizontally (`Anchor::Left/Center/Right`);
  - left/right bands draw the same text rotated by `-1.5707963f`
    (`WebPrintOperationGtk.cpp:711-715`); `drawBox` supports the rotation
    (`:632`, `:685`).
  - This model assumes a horizontal page writing mode.
- Multi-column content is not broken in the basic case:
  `column-count:2; column-fill:auto` uses both columns and breaks across pages
  (4 A5 pages; page 1 word x-distribution 120/120 across the two columns).
- `PrintContext::spoolRect` still carries `FIXME: Not correct for vertical text`.

So P9 is mostly about **orientation and placement fidelity**, not pagination.

## Scope

Phase 1 (landable):
1. Margin boxes follow the *page* writing mode:
   - `vertical-rl` / `vertical-lr`: top/bottom bands rotate with the page's
     inline axis (the side bands already rotate and are unchanged).
   - `text-align` / `vertical-align` keep working with the swapped axes.
   - Horizontal behaviour and the landscape/N-up paths are unchanged.
2. Tests that encode the expected orientation/placement.

Phase 2 (decide after phase 1):
3. Footnotes in vertical pages: place the footnote area on the block-end edge
   (right for `vertical-rl`, left for `vertical-lr`), rotate marker/text, and
   reserve space along the inline axis (reflow).
4. Tiled-column triage: add a matrix (`column-fill:auto` + explicit height,
   nested columns, `break-inside:avoid`). Fix locally in `PrintContext` only if
   a concrete defect reproduces; otherwise document it as delegated to WebKit's
   fragmentation.

Out of scope: full vertical typography (`text-orientation` glyph shaping,
bidi), N-up, reimplementing WebKit's fragmentation engine.

## Design

- `PrintContext`: expose the page writing mode (computed from
  `documentElement->renderStyle()->writingMode()`, already used for
  `PageRuleCollector` at `:1052`) as `WritingMode pageWritingMode() const`
  and/or `bool pageIsVertical() const`.
- `MarginBox`: carry the page writing mode (or pass it to the painter), so the
  painter does not re-derive it per box.
- `WebPrintOperationGtk::renderPage`:
  - compute `pageVertical` / `pageFlipped` once per page;
  - replace the 16 ad-hoc `drawBox(...)` calls with one
    `drawMarginBox(box, band, textAlign, verticalAlign)` helper that picks
    rotation and anchor from the page writing mode;
  - for rotated bands, centre using the rotated extent: line advance
    (`FontCascade` metrics) instead of `font.width(run)` where the text runs
    vertically, and swap width/height when resolving center/right anchors;
  - keep clip regions per band and the existing `useIdentityMarginSpace`
    guard (do not rotate twice when `m_needsRotation`).
- Footnotes (phase 2): derive the area side from the page writing mode, rotate
  the marker/text, and adjust the reflow reservation axis. This is the highest
  risk change and stays a separate milestone.
- Columns (phase 2): first capture behaviour in tests; only change code with a
  reproducible defect (candidate: explicit-height `column-fill:auto` and
  nested/fragmented columns).

## Tests

Vertical margin boxes:
- `writing-mode: vertical-rl|lr`, `@top-left { content: "VHDR" }`: the union
  bbox of the header glyphs is tall (height > width); horizontal stays wide.
- Footnote marker/text orientation and side placement (phase 2).

Columns:
- `column-count:2; column-fill:auto` with fixed height: both columns used per
  page, content continues on the next page (x-buckets + page count).
- Nested columns and `break-inside:avoid` behaviour recorded as a regression
  baseline before any fix.

Always re-run the horizontal margin, landscape, target-counter and footnote
modules.

## Risks

- Double rotation when `m_needsRotation` (landscape) or with the identity
  margin-space path; guard explicitly and test landscape.
- Vertical metrics: `font.width()` is not the block extent for vertical text;
  use font line metrics for centring.
- Footnote reflow changes can shift pagination; keep it a separate milestone
  with the full suite as the gate.
- Tiled columns may be a WebKit layout limitation; avoid writing a column
  tiler in `PrintContext` unless a narrow, well-understood defect requires it.

## Milestones

1. Tests that encode current vertical/column behaviour (no production code).
2. Page writing-mode plumbing + margin-box orientation helper (phase 1).
3. Vertical footnotes (phase 2, only if approved after step 2).
4. Column defect triage/fix or documentation.

## Status

- Milestones 1-2 done: `PrintContext::pageWritingMode()` + orientation-aware
  top/bottom margin boxes. `tests/render/test_vertical.py` covers vertical-rl,
  vertical-lr, the horizontal regression, vertical pagination, and multi-column
  tiling.
- Milestone 3 done: vertical footnotes are placed in the block-end margin
  (left for vertical-rl, right for vertical-lr), rotated with the inline axis;
  the call marker rotates too. Footnotes live in the margin, so the horizontal
  reflow reservation is unchanged.
- Milestone 4 done: basic `column-count`/`column-fill:auto` tiling, nested
  columns, and `break-inside:avoid` are verified. Triage found one WebKit
  fragmentation limitation: a multicol box with an explicit `height` and
  `column-fill:auto` clips overflow instead of fragmenting across pages
  (e.g. `body{height:120mm}` renders only the first columns). Fixing that
  requires WebKit fragmentainers, not a `PrintContext` change; documented as a
  known limitation.
