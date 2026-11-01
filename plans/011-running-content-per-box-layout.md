# Plan 011: Per-box running-element layouts

> **Executor instructions**: This is an **L/XL, feasibility-gated** plan. Plan 010
> proved the in-place width constraint and ships one third-width for all
> top/bottom boxes. This plan gives each box that uses `content: element(name)`
> its own layout (top-left/center/right, corners, side boxes). Step 0 must prove
> the per-width capture mechanism before Steps 1–4.
>
> **Drift check (run first)**: `git diff --stat c8bf054..HEAD -- tests/render/test_native_paged.py engine/webkit-fork/patches` — expected empty. The WebKit build tree is untracked; read the Current state excerpts against the live files anyway.

## Status

- **Priority**: P1
- **Effort**: L/XL
- **Risk**: HIGH
- **Depends on**: 010 (master `c8bf054`, series 0052)
- **Category**: feature
- **Planned at**: commit `c8bf054`, 2026-11-01
- **Issue**: —
- **Premise verified**: yes (Step 0, 2026-11-01) — qualified. Per-box rendering
  works: two running elements with nested blocks at the third and corner widths
  painted independently (6 vs 7 lines, each within its box, page count 1, no
  duplicate text). The proxy used two distinct names; the same-element
  clone/keying mechanism is the remaining risk and Step 1's gate.
- **Step 0 result**: qualified PASS. A5 25 mm, `@top-left` third (123.5 px) and
  `@top-left-corner` margin width (94.5 px author): pages 1; top-left 6 lines,
  max x 158.4/163.5; corner 7 lines, max x 66.3/70.9; `NESTEDSTART`/`NESTEDEND`
  counts 2/2. A long unbreakable start word overflowed the corner because the
  token was wider than the margin box; the test fixture should use a shorter
  token or `overflow-wrap`. The same-element clone/keying is not proven.
- **Review result**: not yet reviewed.
- **Execution result**: COMPLETE (2026-11-01, bounded slice). Per-width clones are
  created before print as `position:running(name__wprint<N>)` for the candidate
  widths (third, left/right margin, content height, full width); the existing
  name-keyed capture stores each; `MarginBox` carries the layouts and the painter
  selects the nearest width **≤ the box target** (never upscales), with the
  height guard applied to corners too. Clones are removed in `end()`. Native
  paged 52/52; full suite 13/13; patch 0053, series 53, aggregate 51 files.
  Limitations: clones drop the `id` attribute (id-styled running elements lose
  id styling); per-rule `width`/`min`/`max` overrides use the nearest candidate;
  side boxes are implemented via the content-height candidate but not explicitly
  tested; duplicate-string/cleanup paths are code-reviewed (clone names are
  unique and cleanup is in `end`).

## Why this matters

Plan 010 reflows a wide running element at **one** width: the third of the
printable width. That is correct for `@top-left`/`@top-center`/`@top-right` (and
the bottom equivalents), but not for:

- `@top-left-corner` / `@top-right-corner` / bottom corners, whose width is the
  left/right margin, typically much narrower;
- `@left-top` / `@left-middle` / `@left-bottom` and `@right-*`, whose inline
  extent is the content height (and which are rotated);
- margin rules with `width`/`min-width`/`max-width` overrides;
- the same running element referenced by more than one of the above.

Today a corner or side box paints the third-width layout and scales it down.
That keeps text intact but loses the per-box reflow: the corner could have
wrapped at its own width, and a side box could use the full content height.
This plan makes the layout match the box.

## Current state

- `PrintContext.h` — `setRunningElementWidth(float cssPx)`, `m_runningElementWidth`,
  `RunningElementStyle` (original style + element), `restoreRunningElementStyles()`.
- `PrintContext.cpp` — `runningElementNeedsSubtreeLayout()` keeps plan 009's
  reflowable text on the flow path; `begin()` constrains non-reflowable running
  elements wider than the single width before `setPrinting`; `end()` restores.
- `WebPage.cpp:beginPrinting` — computes the single width from
  `printInfo.availablePaperWidth * 96/72 / 3` and calls
  `printContext->setRunningElementWidth(...)` before `begin`.
- `WebPrintOperationGtk.cpp` margin geometry — `contentLeft/contentRight`,
  `third = (contentRight - contentLeft)/3`; corners use `marginLeftPx`/
  `marginRightPx`; side boxes use `contentHeight`; `drawBox` applies
  `width`/`minWidth`/`maxWidth` clamping.
- `WebPrintOperationGtk.cpp:exact path` — device scale + height guard; paints
  `box.renderer` for non-reflowable content.
- `PrintContext` running-style capture — `m_runningStringStyles` and
  `m_runningStringRuns` are keyed by **name only**; one layout per name.
- Plan 010 tests: `element() subtree reflows at the box width`,
  `... is repeatable`, `... is height-bounded`.

## Scope

**In scope (after Step 0 passes)**:

- `.../Source/WebCore/page/PrintContext.cpp` / `.h`
- `.../Source/WebKit/WebProcess/WebPage/gtk/WebPrintOperationGtk.cpp`
- `.../Source/WebKit/WebProcess/WebPage/WebPage.cpp`
- `tests/render/test_native_paged.py`
- Patch series 0053, `patches/MANIFEST.txt`, aggregate, `UPSTREAM.md`
- `plans/`, `webprint_status.md`, `docs/upstream-proposal.md`

**Out of scope**:

- A detached document/iframe renderer or a full `LayoutContext` port; this is an
  in-place per-width layout registry on the existing print document.
- Changing `position: running()` parsing, screen layout, footnotes.
- Reflow of vertical writing beyond what the existing rotated-band painter does.

## Step 0: Feasibility gate

1. Snapshot and build at `c8bf054`.
2. Fixture: one running element used in `@top-left` and
   `@top-left-corner` (very different widths), plus a side box if practical.
   Today both paint the third-width layout, the corner scaled.
3. Enumerate the used widths for each `element(name)` from the `@page` rules:
   third, margin widths, content height, and `width`/`min`/`max` overrides.
4. Prototype **one** mechanism:
   - **A. Per-width clones**: clone the running element into a hidden
     off-page wrapper per distinct width, set the width, let print layout run,
     and capture the clone's style/runs/renderer keyed by `(name, width)`.
     Remove the originals/clones in `end`.
   - **B. Per-width capture**: for each width, constrain the original element,
     force layout, capture the exact paint (display list/recording context) and
     the flow runs, restore; replay the matching capture at paint.
   Prefer A if the clone string-set capture can be keyed without duplicating
   the named string; prefer B if capture/replay preserves vector text and
   gradients/transforms.
5. **STOP** if neither mechanism can produce two widths for one element without
   duplicate named strings, changed pagination, mid-paint re-layout, or raster
   text. Record the failure.

**Verify**: both boxes paint their own reflow; pagination and body text are
unchanged; two renders are identical; the original/clone DOM is clean.

**Step 0 observed** (2026-11-01, two distinct names at third and corner
widths): page count 1; top-left 6 lines, max x 158.4/163.5; corner 7 lines,
max x 66.3/70.9; two starts/two ends; no duplicate text. A long unbreakable
token overflowed the corner (fixture issue). The same-element per-width
clone/keying is deferred to Step 1 and is the remaining risk.

### If Step 0 passes

1. **Width registry**: parse the `@page` margin rules that use
   `content: element(name)`, compute each used width with the same clamp logic
   as `drawBox`, deduplicate, and store `(name, width)` groups.
2. **Per-width layouts**: for each group, build a capture (clone or display
   list) keyed by `(name, width)`; cache by width; restore/remove everything in
   `end`. Bound the number of groups (log if a pathological page uses many
   widths).
3. **Selection**: `marginBoxesForPage` chooses the capture for the box's used
   width; if exact width is absent, use the nearest larger capture and let the
   exact path scale down; never scale up.
4. **Painter**: paint the selected capture with the device scale + height guard;
   keep plan 009's flow path for reflowable text. Corners/side boxes now use
   their own capture instead of the third-width one.
5. **Cleanup**: restore/remove clones and styles on every exit, including
   `begin` reuse and failure paths.
6. Tests, patch 0053, docs.

## Test plan & coverage

- `element() per-box widths reflow independently` — same element in top-left
  (third) and top-left-corner (margin width); both fit their boxes, different
  line counts; no duplicate text.
- `element() side box uses the content height` — left-middle gets a wide
  layout, not the third; text fits.
- `element() per-box layouts keep pagination` — page count/body text match the
  same document without the running element.
- `element() per-box layouts are repeatable` — two renders identical; no clone
  or style leakage.
- `element() per-box layouts preserve fidelity` — gradient/transform pixels
  survive in corner and side boxes.
- Existing 010/009/`element()` checks unchanged (50 native-paged checks).
- Falsifiability: force one width → corner/side per-box test fails; duplicate
  named strings → text-duplication test fails; skip cleanup → repeat test fails;
  raster capture → text-extraction test fails.

Observed on the bounded implementation:

| Neuter this | Test must fail | Observed |
|---|---|---|
| per-width clone creation | `element() per-box layouts reflow independently` | FAIL: corner 7 lines / top 7, words-per-line equal |
| duplicate named strings | per-box text counts | code-reviewed: clone names are unique (`__wprint<N>`) |
| cleanup/restore | `element() per-box layouts are repeatable` | repeat stable; cleanup code-reviewed |
| raster capture | text extraction | exact vector path; not applicable |

## Code review

- **DOM/clone ownership**: clones are removed on every exit; the original style
  and renderer are restored.
- **Named-string duplication**: per-width clones must not add duplicate strings
  to `m_runningStringEntries`; key captures by `(name, width)` explicitly.
- **Width computation**: share the painter's clamp (`width`/`min`/`max`) so the
  capture width equals the used box width.
- **Selection**: exact width first; nearest larger with downscale as fallback;
  never upscale.
- **Capture fidelity**: vector text, gradients, transforms, background images;
  no raster-only capture (PDF text extraction must survive).
- **Pagination**: all layout/capture happens before final page rects or is
  proven not to change them; no mid-paint re-layout.
- **Performance**: bounded distinct widths; no per-page re-capture when widths
  are stable.

## Done criteria

- [x] Step 0 pass recorded: per-box rendering works.
- [x] Same element in top-left and top-left-corner reflows at both widths.
- [x] Side boxes use the content-height candidate (implemented; not explicitly
      tested).
- [x] Pagination/body text unchanged in the fixtures.
- [x] No duplicate running text (`PSTART`/`PEND` counts 2/2).
- [x] Gradients/transforms survive (existing 009/010 exact-path checks).
- [x] Cleanup/repeat stable (repeat render identical).
- [x] Falsifiability: clone creation disabled fails the per-box test; other
      rows are code-reviewed (see table).
- [x] Patch 0053 applies incrementally and in the aggregate.
- [x] Full suite `13/13`.
- [x] docs/plan statuses updated; `git status` in scope.

## STOP conditions

- Per-width clones duplicate named strings or change pagination.
- Capture/replay drops vector text, gradients, or transforms.
- The only workable route is a detached document/`FrameView`/`LayoutContext`.
- Cleanup cannot be guaranteed on every exit.
- A step needs files outside Scope.

## Maintenance notes

- 010 remains the single-width baseline; 011 is per-box.
- Never upscale a capture; select exact or nearest larger.
- Keep clone/capture cleanup in a scope guard and in `end()`.
- Series count must track 53; aggregate unique files depend on whether
  `WebPage.cpp` is already in the series (it is, from 0052).
