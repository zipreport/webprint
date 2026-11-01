# Upstream proposal: native CSS Paged Media for WebKitGTK print

## Motivation

WebKitGTK's print path has no native support for CSS Paged Media margin boxes,
named pages, running strings/elements, `target-counter()`, or footnotes. WebPrint
implements these in a fork plus a server-side engine so invoices/statements can
be printed without a JavaScript pagination polyfill. This document proposes
upstreaming the WebKit-side delta; the engine/worker pieces are application code
and stay out.

## Delta

- Base: WebKitGTK 2.54.1, 50 source files, ~4.2k lines
  (`engine/webkit-fork/patches/webprint-paged-media-2.54.patch`, with a
  reviewable split in `engine/webkit-fork/patches/series/`).
- Gated at runtime by the `WebPrintPagedMedia` setting, so default WebKit
  behaviour is unchanged when it is off.

### Feature groups

1. **Page/margin rules and CSSOM** — `@page` margin at-rules, typed `page` and
   `string-set` values, `element()`/`string()` content items, `@page :nth(An+B)`
   / `:blank`, named-page selection from html/body.
2. **Margin box cascade and paint** — per-name cascade, sizing
   (`width`/`min`/`max`), `text-align`/`vertical-align`, font/color, `var()`
   and relative units, multi-line wrapping (including rotated bands).
3. **Running content** — `position: running(name)` (out of flow) + `string-set`,
   `string()` modes (`first`/`start`/`last`), `content: element(name)` with
   block text and the element's font/color.
4. **Cross-references** — `target-counter()` typed content and a per-page map
   (`PrintContext::targetPages()`) for engine-side two-pass resolution.
5. **Approximate footnotes (horizontal single-column)** — `float: footnote`,
   `::footnote-call`/`::footnote-marker` computed styles and content, one line
   model for reservation and paint, page-bottom area. Vertical/flipped, RTL
   call anchoring, tiled, multi-column, block-level notes, author insets, rich
   note content, overflow/continuation and clip-window line cuts are unsupported
   and fall back to the bottom-margin path.
6. **Writing modes** — vertical-writing margin-box rotation and wrapping;
   vertical footnote band.
7. **Print context APIs** — margin boxes, footnotes, page writing mode, page map.

## Suggested upstream split

1. Parser + typed CSSOM for page/margin rules (no paint).
2. Page rule collection/cascade and named pages.
3. `PrintContext` margin-box resolution API (no WebKit paint).
4. GTK print operation paint (behind the setting).
5. Running strings/elements.
6. `target-counter()` page map.
7. Footnotes.
8. Writing-mode orientation/wrapping.

Each step can land with tests and no behaviour change until the paint step.

## Testing evidence

- `tests/render/test_native_paged.py`, `test_page_sizes.py`,
  `test_target_pages.py`, `test_footnotes.py`, `test_vertical.py`,
  `tests/differential/test_differential.py` (native vs Paged.js).
- The fork patch series applies cleanly to the pristine 2.54.1 tarball
  (`engine/webkit-fork/rebase.sh`).
- WPT skeletons are in `docs/wpt/` (margin boxes, cascade, `string-set`,
  running elements, named pages), with candidate print-reftest names in
  `docs/wpt/README.md`.

## Open questions for upstream

- Setting name/ownership (`WebPrintPagedMedia` vs a `Settings.yaml` print
  sub-setting).
- Should margin-box paint live in `PrintContext` or in the platform print
  operation? The current split (geometry in WebCore, paint in WebKit/GTK) keeps
  platform code small.
- Typed content model choices (`ContentNamedString`, counter handling) versus
  reusing an existing content variant.
- Footnote fragmentation: current reflow reserves space per page; upstream may
  prefer fragmentainer integration.

## Known gaps

- Footnotes are an approximation for horizontal single-column pages: measured
  reservation, a shared line model and band truncation. Vertical/flipped, RTL
  call anchoring, tiled, multi-column, block-level notes, author insets, rich
  note content, overflow/continuation and clip-window line cuts are unsupported;
  the real footnote subtree and vertical reflow are still outstanding.
- `content: element()` paints the running element's render subtree. Wide
  content, including nested blocks, gets a per-box layout before print and
  reflows; per-rule width overrides and id-styled clones are approximate, and
  full detached re-layout remains outstanding.
- Tiled/fixed-height multicol is normalised in the engine, not upstream.
- Vertical margin boxes wrap as rotated lines rather than full vertical
  typography (`text-orientation`).
