# Plan 010: Re-layout the running element subtree at the margin-box width

> **Executor instructions**: This is an **XL, feasibility-gated** plan. Do not
> implement Steps 1–4 until Step 0 proves that the out-of-flow running element
> can be laid out at the margin-box width without changing print pagination or
> requiring a detached `FrameView`/`LayoutContext`. If Step 0 fails, STOP and
> report; the fallback is the current exact-scaling path from plan 009.
>
> **Drift check (run first)**: `git diff --stat 91d2443..HEAD -- tests/render/test_native_paged.py engine/webkit-fork/patches` — expected empty. The WebKit build tree is untracked; read the Current state excerpts against the live files anyway.

## Status

- **Priority**: P1
- **Effort**: XL
- **Risk**: HIGH
- **Depends on**: 009 (`master` `91d2443`, series 0051)
- **Category**: feature
- **Planned at**: commit `91d2443`, 2026-11-01
- **Issue**: —
- **Premise verified**: yes (Step 0, 2026-11-01) — qualified. Constraining the
  out-of-flow running element's width before `setPrinting` reflows it and leaves
  the page count unchanged. The exact paint still needs a height guard, and
  per-box width computation/restoration are implementation work.
- **Step 0 result**: PASS with follow-ups. Natural 400 px vs constrained
  123.5 px: page count **1 both**, header lines **4 → 5**, no crash or
  re-entry. The reflowed block overflowed the top band into the body, and a
  long `<h1>` word exceeded the box; the exact path needs a height fit, and the
  fixture should use a normal heading. The spike hardcoded the width and did
  not restore the style; Steps 1–4 must compute per-box widths and restore.
- **Review result**: not yet reviewed.
- **Execution result**: COMPLETE (2026-11-01, bounded slice). Running elements
  wider than the margin-box third are width-constrained **before** print layout;
  only non-reflowable content (nested blocks/fidelity features) takes the exact
  path, so plan 009 keeps reflowable text. The exact path now applies the
  missing device scale and a height guard; styles are restored in `end()`.
  Single third-width for all top/bottom boxes; corners/side boxes still scale.
  Native paged 50/50; full suite 13/13; patch 0052 applies incrementally and in
  the aggregate (51 unique files). Code on `feature/running-subtree`.

## Why this matters

Plan 009 reflows plain wide text and inline images at the margin-box width.
Content with nested blocks, tables, flex/grid, or layout-dependent backgrounds
still paints its **natural-width** render subtree and is uniformly scaled
(`WebPrintOperationGtk.cpp:710-721,762-815`). Scaling changes the layout: text
gets smaller instead of wrapping, nested boxes keep their natural widths, and a
card-like header can shrink below readability.

Full subtree reflow means laying out the running element at the actual margin
box width, then painting that layout. This is the remaining `content: element()`
fidelity gap named in `webprint_status.md` and `docs/upstream-proposal.md`.

This is not a small extension of 009. It touches layout ownership, print
pagination stability, and paint capture. The project has already recorded
(plans 001/003) that a detached render tree needs a `FrameView`/`LayoutContext`
and is an XL port. Step 0 must decide whether an in-place, out-of-flow re-layout
is a bounded alternative.

## Current state

- `CSSParser.cpp:2034-2057` — `position: running(name)` becomes
  `string-set: name content()`, `position: absolute`, `left: -100000px`. The
  element stays in the document at its author width; its render subtree is
  captured for `content: element(name)`.
- `PrintContext.cpp:1557-1693` — running style/renderer capture: `renderer`,
  background box, nested boxes, positioned runs, `reflowable` predicate.
- `WebPrintOperationGtk.cpp:710-721` — `fitScale` is a uniform width scale.
- `WebPrintOperationGtk.cpp:762-815` — exact subtree paint (`renderer->paint`)
  with `fitScale`; this path preserves gradients/transforms but never re-lays
  out.
- Plan 009's reflow path uses `box.flowRuns` for plain text/images; nested
  boxes, gradients, transforms, root borders/padding stay on the exact path.
- `plans/003-spike-native-footnote-state.md` — detached layout needs a
  `FrameView`/`LayoutContext`; do not recreate that assumption by accident.

## Scope

**In scope (only after Step 0 passes)**:

- `.../Source/WebCore/page/PrintContext.cpp` / `.h`
- `.../Source/WebKit/WebProcess/WebPage/gtk/WebPrintOperationGtk.cpp`
- A new print-only layout/capture helper, if Step 0 chooses one.
- `tests/render/test_native_paged.py`
- Patch series 0052, `patches/MANIFEST.txt`, aggregate, `UPSTREAM.md`
- `plans/`, `webprint_status.md`, `docs/upstream-proposal.md`

**Out of scope**:

- Parser/DOM model changes, screen layout, `position: running()` removal.
- Vertical writing, per-page `element()` selection modes.
- Footnotes.
- A detached document/iframe renderer (that is a separate XL plan if Step 0
  says it is required).

## Step 0: Feasibility spike (gate)

1. Snapshot and build at `91d2443`.
2. Fixture: A5, 25 mm margins, `@top-left{content:element(hdr)}`; a running
   element with a nested block containing a long paragraph, a nested bordered
   box, and a width-dependent background. Today the exact path paints it at
   natural width and scales.
3. Spike an **in-place width-constrained layout**:
   - during the print pre-pass (not mid-paint if avoidable), constrain the
     running element to the used margin-box width;
   - force layout of that out-of-flow subtree;
   - capture the resulting paint (display list or a recorded context);
   - restore the element's style/layout exactly.
4. Measure:
   - page count and page rects with and without the running element are
     unchanged;
   - no layout re-entry, recursion, or print pass invalidation;
   - the nested block reflows at the box width (line count/width changes);
   - two consecutive renders are identical;
   - the exact paint still preserves gradients/transforms/backgrounds.
5. **STOP** if pagination changes, the print pass re-enters, the capture loses
   fidelity, or the only workable route is a detached `FrameView`/
   `LayoutContext`/offscreen document.

**Verify**: the spike report records page rects, line counts, and a repeat
render. A STOP is a valid result; do not implement around it.

**Step 0 observed** (2026-11-01, scratch width constraint before
`setPrinting`): page count 1 at 400 px and at 123.5 px; header lines 4 → 5; no
crash. The constrained block overflowed the top band into the body (height fit
missing) and the long `<h1>` word overflowed the box (fixture issue). The spike
hardcoded the width and did not restore; per-box widths/restoration remain.

### If Step 0 passes

1. Add a per-box layout pass keyed by the used margin-box width (top-left,
   top-center, top-right differ). Cache by width; do not re-lay out per page if
   the width is unchanged.
2. Capture the reflowed subtree paint and replay it in `drawBox`; never mutate
   the document's layout during the paint callback.
3. Restore the running element's style/layout in a scope guard, including on
   early return.
4. Keep `fitScale` only as a height guard for the reflowed capture; width
   scaling is removed for subtree-reflow boxes.
5. Preserve the 009 text reflow path for reflowable content; this plan extends
   the exact path for non-reflowable/nested content.
6. Tests: wide nested block; wide table/flex if supported; background/gradient;
   transform; pagination unchanged; repeat stable; 009 tests unchanged.
7. Emit patch 0052 and update docs.

## Test plan & coverage

- `element() subtree reflows at the box width` — nested block line widths fit
  the box; text is not uniformly shrunk.
- `element() subtree reflow keeps pagination` — page count and body text match
  the same document without the running element.
- `element() subtree reflow preserves fidelity` — gradient/transform/background
  pixels survive.
- `element() subtree reflow is repeatable` — two renders identical.
- Existing 009 reflow and 47 native-paged checks unchanged.
- Falsifiability: force scaling → reflow test fails; skip restore → pagination
  or repeat test fails; detached-layout path → STOP, not a green test.

Observed on the bounded implementation:

| Neuter this | Test must fail | Observed |
|---|---|---|
| width constraint | `element() subtree reflows at the box width` | FAIL: `lines=2` |
| height guard | `element() subtree reflow is height-bounded` | FAIL: `header_max_y=52.6` > 42.5 |
| subtree predicate (do not constrain nested content) | `element() subtree reflows at the box width` | FAIL: `lines=2` |
| restore (no-op) | repeat/pagination | not independently reproduced; restoration is code-reviewed |

## Code review

- **Layout ownership**: one owner; no re-layout inside `RenderBox::paint`.
- **Restoration**: style, width, needs-layout flags, and any captured state are
  restored on all exits.
- **Pagination**: the pre-pass must run before final page rects are published;
  changing them after is a STOP.
- **Capture**: gradients/transforms/background images must survive the capture;
  a display list that drops them is not acceptable.
- **Per-box widths**: the bounded slice uses one third-width for all top/bottom
  boxes; corners/side boxes still scale, and per-box caching is a follow-up.
- **Performance**: one pre-layout width pass; no per-page re-layout.
- **Tests**: assert layout (line widths/counts), pagination and repeatability,
  not pixels only.
- **DPI**: the exact path paints CSS px; apply `scaleX/scaleY` or the subtree
  overflows the box. This was a pre-existing bug exposed by the constraint.

## Done criteria

- [x] Step 0 pass recorded: page count unchanged, header reflows.
- [x] Wide non-reflowable running elements are width-constrained before print.
- [x] Nested subtree reflows at the box width (single third-width).
- [x] Pagination and body text unchanged in the fixtures.
- [x] Gradients/transforms/backgrounds survive (exact path + device scale).
- [x] Styles restored from `end()` (code-reviewed; repeat render is stable).
- [x] Repeat renders identical.
- [x] Falsifiability rows reproduced except the restore row (see table).
- [x] Patch 0052 applies incrementally and in the aggregate.
- [x] Full suite `13/13`.
- [x] docs/plan statuses updated; `git status` in scope.

## STOP conditions

- Step 0 shows pagination changes or print-pass re-entry.
- The only workable route is a detached `FrameView`/`LayoutContext`/offscreen
  document (separate XL plan; needs operator authorization).
- Capture drops gradients/transforms/background images.
- Restoration cannot be guaranteed on every exit.
- A step needs files outside Scope.

## Maintenance notes

- Do not confuse this with plan 009: 009 reflows plain text/images; 010 is
  full subtree layout.
- Keep the exact-scaling fallback when Step 0 stops; it is the supported
  behavior.
- Cache by used width and restore exactly; never leave the print document in a
  reflowed state.
- Series count must track 52; aggregate unique files stay 50.
