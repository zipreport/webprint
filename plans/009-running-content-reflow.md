# Plan 009: Reflow wide running content at the margin-box width

> **Executor instructions**: Follow the steps in order. Run every verification
> and confirm the expected result before moving on. If a STOP condition occurs,
> stop and report. This plan builds on `master` at `4ed2f31` (series 0050) and
> implements the `content: element()` refinement recorded in
> `webprint_status.md:169-175`: reflow text at the margin-box width instead of
> uniformly scaling the whole running subtree down.
>
> **Drift check (run first)**: `git diff --stat 4ed2f31..HEAD -- tests/render/test_native_paged.py engine/webkit-fork/patches` — expected empty. The WebKit build tree is untracked; read the Current state excerpts against the live files anyway.

## Status

- **Priority**: P1
- **Effort**: M
- **Risk**: MED
- **Depends on**: — (master `4ed2f31`, series 0050)
- **Category**: feature
- **Planned at**: commit `4ed2f31`, 2026-11-01
- **Issue**: —
- **Premise verified**: yes (Step 0, 2026-11-01) — qualified. The current wide
  path is a uniform scale (code and
  `tests/render/test_native_paged.py:598-626`), and the margin painter already
  has a flow-wrapping path (`WebPrintOperationGtk.cpp:817-956`). Positioned runs
  preserve text order, spaces, styles, and inline images and can feed it, but
  they do not carry `<br>`/block-boundary markers; the collection needs a small
  lineBreak normalization before reflow. The reflowed block can exceed the band
  height and is clipped until Step 2.4's height fit exists.
- **Step 0 result**: PASS with normalization. The current wide path paints one
  shrunk line (header word heights 4.3–5.8 pt vs body 14.9 pt). Forced through
  the flow path, the run dump contained all words in order, spaces, bold/italic
  runs, and the inline image; the text re-wrapped at `maxLength`. No run loss.
  `<br>` and block boundaries appear only as y jumps, so Step 2 must synthesize
  `lineBreak` runs; treating every y change as a break would freeze the original
  wrapping and defeat reflow. The prototype also clipped vertically, confirming
  the height-fit requirement.
- **Review result**: not yet reviewed.
- **Execution result**: not yet executed.

## Why this matters

`content: element(name)` currently paints the running element's real render
subtree. That preserves gradients, background images, borders, inline images,
transforms, and exact text positions, but content wider than the margin box is
**uniformly scaled** to fit (`WebPrintOperationGtk.cpp:710-721,762-815`). A wide
header therefore shrinks its text instead of wrapping it; at a third-of-page
margin box the result can be unreadable.

For plain text running content, the correct refinement is to **reflow at the
box width**: keep the original font size, wrap lines at the margin box, and grow
the box height. This is the next fidelity gap named in
`webprint_status.md:171` and `docs/upstream-proposal.md:86`.

This plan is deliberately not a detached-subtree layout engine. Running
elements with gradients, background images, transforms, filters, or nested
block boxes keep the exact-subtree scaling path. Only reflowable content
(styled text, line breaks, solid backgrounds/borders, inline images) takes the
new path.

## Current state

Repository `.`, `master` at `4ed2f31`, series
0050. WebKit source is untracked under `engine/webkit-fork/build/`; tracked
deliverables are the patch series.

- `PrintContext.h:88-115` — `RunningTextRun`: text, inline image, `positioned`,
  `lineBreak`, x/y/width, font size/weight/family/style, color.
- `PrintContext.h:139-151` — `MarginBox`: `runs`, `background`,
  `backgroundWidth/Height`, `nestedBoxes`, `renderer`, `contentWidth/Height`.
- `PrintContext.cpp:986-1040` — `collectRunningTextRuns()`: the non-positioned
  flow model (text, images, `<br>`).
- `PrintContext.cpp:1557-1693` — positioned runs are collected from the inline
  display boxes and images; `RunningStyle` captures the renderer, background
  box, content extent, and nested boxes.
- `WebPrintOperationGtk.cpp:710-721` — `fitScale` is the uniform
  width/height scale; it is applied to backgrounds, nested boxes, and runs.
- `WebPrintOperationGtk.cpp:762-815` — exact subtree and positioned-run
  painting; wide content takes the positioned path and is scaled.
- `WebPrintOperationGtk.cpp:817-956` — existing greedy flow wrapping over
  `box.runs` at `maxLength` (currently reached only when runs are **not**
  positioned); handles per-run fonts, colors, inline images, `<br>`.
- `WebPrintOperationGtk.cpp:956-1000` — plain-text wrapping for margin boxes.
- `tests/render/test_native_paged.py:405-430,433-460,463-549,551-564` — existing
  `element()` fidelity checks (text spacing, fonts, inline runs, images,
  background, nested boxes, borders, line breaks).
- `tests/render/test_native_paged.py:568-595` — narrow subtree with gradient
  paints exactly (must stay on the exact path).
- `tests/render/test_native_paged.py:598-626` — the wide fixture asserts the
  current uniform scaling (`spin <= 70`), not reflow.
- `webprint_status.md:169-175`, `docs/upstream-proposal.md:86` — the documented
  refinement.

## Commands you will need

| Purpose | Command | Expected |
|---|---|---|
| Snapshot | `rm -rf /tmp/wk-pre-009 && cp -a engine/webkit-fork/build/webkitgtk-2.54.1 /tmp/wk-pre-009` | `/tmp/wk-pre-009/Source` exists |
| Rebuild | `CONTAINER="$(docker ps -a --format '{{.Names}}' \| grep '^webkit-dev' \| head -1)"; docker start "$CONTAINER" >/dev/null; docker exec -w /build/build254 "$CONTAINER" ninja -j8` | exit 0 |
| Scoped | `./scripts/webprint-test.sh tests/render/test_native_paged.py` | all checks pass |
| Full | `./scripts/webprint-test.sh` | `13/13 test modules passed` |
| Incremental patch | `rm -rf /tmp/wk-check && cp -a /tmp/wk-pre-009 /tmp/wk-check && cd /tmp/wk-check && git apply --check /tmp/0051.patch` | exit 0 |
| Aggregate patch | extract `/tmp/webkitgtk-2.54.1.tar.xz`, `patch -p1 <` the aggregate in a scratch tree | exit 0 |

## Scope

**In scope**:

- `.../Source/WebKit/WebProcess/WebPage/gtk/WebPrintOperationGtk.cpp`
- `.../Source/WebCore/page/PrintContext.cpp` / `.h` (a `reflowable` flag on the
  running style; no change to run collection unless Step 0 requires a
  normalization pass)
- `tests/render/test_native_paged.py`
- `engine/webkit-fork/patches/series/0051-*.patch`,
  `patches/MANIFEST.txt`, `patches/webprint-paged-media-2.54.patch`,
  `engine/webkit-fork/UPSTREAM.md`
- `plans/`, `webprint_status.md`, `docs/upstream-proposal.md` if its wording
  changes

**Out of scope**:

- A detached render tree or full `LayoutContext` re-layout of the running
  element; nested blocks, tables, flex/grid, floats, transforms, filters,
  clip paths, gradients/background images.
- `position: running()` parsing/flow removal; `element()` per-page selection
  modes; named pages.
- Vertical writing reflow (the rotated band path stays as-is; exclude vertical
  from reflow in this slice).
- Footnote work.

## Steps

### Step 0: Snapshot, reproduce, and gate the flow path

1. Snapshot and build at `4ed2f31`.
2. Add a failing fixture first: A5, 15 mm margin, `@top-left{content:element(hdr)}`,
   a running element with `width:400px` and a long sentence (multiple words).
   Record that today it paints one shrunk line: the word bbox height is much
   smaller than the body's, and the line count is 1.
3. Prototype the flow path with positioned runs: force
   `hasPositionedRuns = false` for this fixture (scratch change, not committed)
   and inspect the painted text order, spaces, `<br>`, and inline images.
4. **STOP** if the positioned runs cannot be consumed without a normalization
   pass that changes the run model (spaces lost, runs reordered, images
   dropped). Record the observed failure before choosing an alternative.

**Verify**: the current fixture is uniformly scaled; the prototype preserves
word order, spaces, styles, and images and wraps at the box width. Forced
breaks (`<br>`, block boundaries) are **not** in the run model — record that
Step 2 must synthesize them; do not infer them from y changes.

### Step 1: Add a conservative reflow predicate

1. Add `bool reflowable` to `RunningStyle` (or `MarginBox`), computed where the
   renderer is captured. Set it only when all hold:
   - horizontal writing;
   - no nested block boxes (`nestedBoxes.isEmpty()` after collection);
   - no background image/gradient, transform, filter, clip-path, or box-shadow;
   - no border radius-dependent painting that the flow path cannot reproduce.
   Solid background color, borders, inline images, and text are allowed.
2. Keep `reflowable = false` for the gradient/nested-box/transform fixtures; they
   must keep the exact-subtree scaling path.
3. Log the decision at print time (`RELEASE_LOG(Printing, ...)`) so a fallback
   to scaling is observable.

**Verify**: the wide text fixture is `reflowable=true`; the gradient and
nested-box fixtures are `reflowable=false`.

### Step 2: Reflow in the painter

1. In `drawBox`, when `reflowable && hasPositionedRuns && !subtreeFits`, skip
   the positioned/exact path and run the existing flow-wrapping branch over
   `box.runs` with `maxLength` as the wrap width.
2. Use the **target box width** (`maxLength` / the resolved used width) for the
   root background, borders, and `text-align` anchoring, not
   `backgroundWidth * scaleX`. Preserve each run's font, color, and image.
3. Synthesize forced breaks in the positioned-run collection: append a
   `lineBreak` run for `RenderBR` and for block-level boundaries. Do **not**
   infer breaks from y changes — those also encode the original soft wrapping,
   and freezing them would defeat reflow. Inline images are atomic; if an image
   is wider than the box, scale that image to the box width (log it) rather
   than overflowing.
4. Compute the reflowed block height from the line model. If it exceeds the
   available band height, scale the reflowed block **uniformly only to fit the
   height** and log it; never scale to fit the width, since the width already
   wraps.
5. Keep the exact-subtree path for `reflowable=false`; keep the narrow-content
   path unchanged. Do not reflow vertical margin boxes in this slice.

**Verify**: wide text keeps its unscaled font size, wraps to multiple lines, and
no line exceeds the box; the gradient/nested-box fixtures still paint exactly.

### Step 3: Tests and fidelity guards

1. Replace the wide-scaling check with a reflow check (see Test plan).
2. Add a non-reflowable wide fixture (gradient or transform) that must still
   scale exactly, and a narrow fixture that must still paint the subtree.
3. Run the existing `element()` fidelity checks unchanged; they are the
   regression guard for the exact path.
4. Add a height-overflow fixture: a reflowed block taller than the band must be
   height-scaled or clipped per the chosen policy, deterministically.

**Verify**: new reflow tests pass; gradient/nested/narrow tests still pass.

### Step 4: Patch 0051 and docs

1. Emit `/tmp/0051.patch` with GNU `diff -u --label a/... --label b/...` for the
   touched source files; save as
   `engine/webkit-fork/patches/series/0051-running-content-reflow.patch`.
2. Append to the aggregate; bump series 50→51 in `patches/MANIFEST.txt`
   (aggregate unique files stay 50).
3. Update `webprint_status.md` / `docs/upstream-proposal.md`: wide reflowable
   text reflows at the box width; gradients/transforms/nested boxes still scale;
   note the height fallback and any inline-image limit.
4. Incremental and aggregate apply checks; full-tree diff.

**Verify**: apply checks exit 0; full suite `13/13`; `git status` in scope.

## Test plan & coverage

- `element() reflows wide text at the box width` — word height is close to the
  unstyled body height (not shrunk), line count ≥ 2, every line ≤ box width,
  text order and spaces preserved.
- `element() reflow keeps inline images` — image present on the reflowed line
  (scaled to the box if wider).
- `element() keeps forced breaks while reflowing` — `<br>` and block
  boundaries still break lines; original soft wrapping does not.
- `element() wide gradient still scales exactly` — the non-reflowable path is
  unchanged.
- `element() wide nested boxes still scale exactly` — fidelity guard.
- `element() narrow subtree unchanged` — existing gradient fixture.
- `element() reflowed block taller than the band is bounded` — deterministic
  height scaling/clip, no overflow onto the page content.
- Existing running-content checks unchanged.

Falsifiability bar:

| Neuter this | Test must fail | Observed |
|---|---|---|
| reflow (always uniform scale) | `element() reflows wide text at the box width` | |
| reflowable predicate (reflow the gradient) | `element() wide gradient still scales exactly` | |
| height fit | `element() reflowed block taller than the band is bounded` | |
| run order/spaces normalization | `element() reflows wide text ...` (order/spaces) | |
| forced-break synthesis | `element() keeps forced breaks while reflowing` | |
| inline-image handling | `element() reflow keeps inline images` | |

## Code review

- **Run model**: positioned runs are per display box; whitespace may live in a
  separate run. The flow path must not double or drop spaces; verify with
  mixed inline runs, bold/italic, and `<br>`.
- **Geometry**: the root background/border box must use the target width and
  the reflowed height, not the natural `backgroundWidth/Height`.
- **Height policy**: prefer height-only scaling of the reflowed block over
  clipping; record the factor. Never scale width below the wrap width.
- **Fidelity guard**: gradient/transform/nested-box content must not enter the
  reflow path; a false positive here loses a background or transform.
- **Vertical**: exclude rotated bands; the flow path's rotated-line handling is
  not a substitute for vertical typography.
- **Images**: an oversized image must be scaled or wrapped, never drawn past
  the box.
- **Tests**: assert unscaled font height and line count, not exact pixel
  positions; keep the existing narrow/gradient fixtures.

## Done criteria

- [x] Step 0 passed with a lineBreak-normalization requirement.
- [ ] Forced breaks are synthesized for `<br>` and block boundaries.
- [ ] Wide reflowable text wraps at the box width with unscaled font height.
- [ ] Root background/border geometry follows the reflowed box.
- [ ] Line breaks, spaces, and inline images survive reflow.
- [ ] Gradient/nested-box/transform content still scales exactly.
- [ ] Height overflow is bounded deterministically.
- [ ] All falsifiability rows reproduced.
- [ ] Patch 0051 applies incrementally and in the aggregate.
- [ ] Full suite `13/13`.
- [ ] Docs/plan statuses updated; `git status` in scope.

## STOP conditions

- Step 0 shows the positioned runs cannot feed the flow path without a new run
  model (spaces/order/images lost).
- Reflow requires a detached render-tree layout or `LayoutContext` (that is a
  larger plan, not this slice).
- The reflowable predicate cannot reliably exclude gradients/transforms/nested
  boxes.
- Height overflow cannot be bounded without clipping content into the page.
- A step needs files outside Scope.

## Maintenance notes

- Reflow is for plain styled text and inline images; exact-subtree scaling
  remains the fidelity path for gradients, transforms, and nested boxes.
- Do not claim full `element()` re-layout; the running element is still painted
  from the document layout.
- Keep the height-only scaling fallback and the oversized-image policy
  documented and tested.
- Forced breaks must come from the render tree (`RenderBR`, block boundaries),
  not from y changes; y changes encode soft wrapping.
- Series count must track 51; aggregate unique files stay 50.
