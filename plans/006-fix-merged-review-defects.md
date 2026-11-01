# Plan 006: Fix merged-review footnote defects

> **Executor instructions**: Follow the steps in order. Run every verification
> and confirm the expected result before moving on. If a STOP condition occurs,
> stop and report. This plan builds on `feature/gcpm-footnotes` at commit
> `7ff5485` (branch HEAD `37375d6`) and fixes the merged-review findings against
> plans 004+005.
>
> **Drift check (run first)**: `git diff --stat 7ff5485..HEAD -- tests/render/test_footnotes.py engine/webkit-fork/patches` — expected empty for source/test state. The WebKit build tree is untracked; read the Current state excerpts against the live files anyway.
>
> **Execution mode (operator override, 2026-11-01):** run directly in the main
> checkout `.` against the existing
> `engine/webkit-fork/build` tree. Do **not** create a worktree. Do **not**
> commit or push; leave changes in the working tree for the reviewer.

## Status

- **Priority**: P1
- **Effort**: M
- **Risk**: MED
- **Depends on**: — (builds on source state `7ff5485`; branch HEAD `37375d6`)
- **Category**: bug
- **Planned at**: commit `7ff5485`, 2026-10-31
- **Issue**: —
- **Premise verified**: 2026-11-01, by manual premise review (review-plan skill unavailable).
- **Review result**: BLOCKED by the second merged review (2026-11-01, base
  `615562c`, tip `7edd24c`). The per-plan review approved, but the combined
  review found: fallback docs/tests still claim "all words kept" below the
  8.5 mm supported margin; the non-convergence test is not reliably falsifiable
  (0.008 pt margin, branch not asserted); the background/image fixtures contain
  text that supplies ink; the pitch tolerance is looser than the stated
  mutation; and a long fallback note can overprint bottom margin boxes.
  Commit `042d60f` remains on `feature/gcpm-footnotes`; not merged.
  **Superseded for the remaining gaps by plan 007** (2026-11-01): the fallback
  margin limit, non-convergence observability, fixture isolation, and
  device-unit pitch/height tests are closed there; 0048 stays as shipped.
- **Execution result**: COMPLETE (2026-11-01, operator-authorized non-isolated
  run): page-height and background-only wrappers render one page; fallback >2x
  notes stay on paper with all words; non-convergence publishes bounded slices;
  scoped footnotes suite 25/25; full suite 13/13; every falsifiability row
  reproduced; patch 0048 applies incrementally and in the aggregate to pristine
  2.54.1.

## Why this matters

The merged review found that the 004+005 combination still fails on common
documents: a page-height wrapper (`html,body{height:100%}` + a `height:100%`
content div) produces a blank trailing page because the solver bounds by block
box bottoms, not ink; a fallback note more than 2x the margin band paints below
the media box because the 0.5 scale floor is not clipped; and two tests are not
falsifiable. This plan fixes the bound, the fallback loss, non-convergence, and
the tests, then ships as series patch 0048.

## Current state

Repository `.`, branch
`feature/gcpm-footnotes`, HEAD `7ff5485`. WebKit source is untracked under
`engine/webkit-fork/build/`; tracked deliverables are the patch series.

- `PrintContext.cpp:267-276` — solver bound uses `measuredContentBlockEnd`.
- `PrintContext.cpp:857-906` — `measuredContentBlockEnd` walks boxes and excludes
  `html`/`body` by tag; a `height:100%` wrapper or block bottom at the page edge
  still measures as the page bottom, so the bounded loop emits a blank slice.
- `PrintContext.cpp:293-350` — non-convergence restores `basePageRects`
  (page-rounded), reintroducing the blank-page shape.
- `WebPrintOperationGtk.cpp:1064-1105` — fallback `scale = clamp(available/
  totalHeight, 0.5, 1)`, `startY = contentBottom`, no fallback clip; a >2x note
  paints below the paper.
- `tests/render/test_footnotes.py:180-184` — measured-vs-painted checks line
  count and words, but not painted pitch; old `countLines()` at the same width
  passes.
- `:302-324` — two-note fixture is <1 wrapped line from a hollow pass.
- `:292-295` — fallback test omits painted font/line height.
- Series is 47 patches; patch 0047 is the latest.

## Commands you will need

| Purpose | Command | Expected |
|---|---|---|
| Snapshot | `rm -rf /tmp/wk-pre-006 && cp -a engine/webkit-fork/build/webkitgtk-2.54.1 /tmp/wk-pre-006` | `/tmp/wk-pre-006/Source` exists |
| Rebuild | `CONTAINER="$(docker ps --format '{{.Names}}' \| grep '^webkit-dev' \| head -1)"; test -n "$CONTAINER"; docker exec -w /build/build254 "$CONTAINER" ninja -j8` | exit 0 |
| Scoped | `./scripts/webprint-test.sh tests/render/test_footnotes.py` | all checks pass |
| Full | `./scripts/webprint-test.sh` | `13/13 test modules passed` |
| Patch check | `rm -rf /tmp/wk-check && cp -a /tmp/wk-pre-006 /tmp/wk-check && cd /tmp/wk-check && git apply --check /tmp/0048.patch` | exit 0 |

## Scope

**In scope**:

- `.../Source/WebCore/page/PrintContext.cpp` / `.h`
- `.../Source/WebKit/WebProcess/WebPage/gtk/WebPrintOperationGtk.cpp`
- `tests/render/test_footnotes.py`
- `engine/webkit-fork/patches/series/`, `patches/MANIFEST.txt`,
  `patches/webprint-paged-media-2.54.patch`, `engine/webkit-fork/UPSTREAM.md`
- `plans/`, `footnote_plan.md`, `webprint_status.md`, `README.md`

**Out of scope**: parser/model changes, Route A, vertical reflow, policies,
continuation, Paged.js.

## Steps

### Step 0: Snapshot and reproduce

1. Snapshot.
2. Add the failing `page-height wrapper` fixture first:
   ```
   <style>html,body{height:100%;margin:0}.wrap{height:100%}</style>
   <body><div class="wrap">Text<span style="float:footnote">NOTE</span> more</div></body>
   ```
   Render it; it must be **2 pages** with page 2 blank at current HEAD.
3. Add the failing `fallback >2x` fixture (block-level note with ~8–10 lines)
   and confirm its tail paints below the media box at current HEAD.

**Verify**: both fixtures reproduce the defects (2 pages; words below page box).

### Step 1: Bound by ink extent, not block-box bottom

1. Add `int PrintContext::measuredContentInkEnd(RenderView&) const`:
   - walk every `RenderBlockFlow`; iterate
     `inlineLayout()->displayContent().boxes`; for text boxes take the **line
     bottom** (`visualRectIgnoringBlockDirection().maxY()`) in absolute
     coordinates (reuse the conversion pattern used by `marginBoxesForPage`’s
     positioned-run walk);
   - also handle legacy inline layout and `RenderText`: use
     `absoluteBoundingBoxRect().maxY()` for text renderers and generic
     `is<RenderReplaced>` content (images, canvas, SVG, video), not only
     `RenderImage`;
   - **do not** fall back to `measuredContentBlockEnd`: it re-includes
     page-height wrapper boxes. If no ink rect is found, return
     `blockDirectionStart` (a document with no text/image content is one page);
   - skip hidden footnote renderers (`isFootnoteStyle`) and `RenderView`.
   - Background/border-only boxes are **not** ink: a page-height background
     wrapper must not add a page.
2. In the solver, use
   `solverContentEnd = min(blockDirectionEnd, measuredContentInkEnd(*view))`;
   if `solverContentEnd <= blockDirectionStart`, use `blockDirectionEnd`.
   Do **not** clamp or shrink the final slice. The loop bound is enough: a
   one-page footnote slice is `{top, pageLogicalHeight - reserved}`, and
   shrinking it to the ink line bottom would make `computeFootnotes` think the
   reserved band is huge and paint the note under the body. The last glyph is
   preserved because `solverContentEnd` is a line bottom and the slice already
   extends past it.
3. Add the page-height wrapper test: assert **1 page** and the note on page 1.
4. Add a full-page text fixture with a footnote; assert no blank page and the
   last word is present.
5. Add a background-only page-height wrapper fixture with a footnote call/text
   (so the solver runs): the wrapper background is not ink, the call text is,
   and the document stays **1 page**. Image-only pages must preserve their
   image and page count.

**Verify**: wrapper fixture 1 page; full-page last word present; scoped suite
passes.

### Step 2: Make fallback shrink fit or clip, never leave the paper

1. Remove the 0.5 floor: `scale = min(1, available / totalHeight)`. There is no
   minimum: a very long unsupported-shape note may be tiny, but it stays on the
   page and all words remain. Log the scale.
2. Keep `startY = contentBottom`; advance by `lineSpacing * scale *
   layoutToDevice`.
3. Add only a 1px rounding clip at `footerTop`; the scale is expected to fit.
   Do not use a larger clip — it could hide the text instead of shrinking it.
4. Add the >2x fixture: assert all note words are present and
   `yMax <= footerTop + 1`, and painted pitch < unshrunk pitch. A note whose
   scale is very small must still contain its last word.
   Supported fallback requires a bottom margin of at least 8.5 mm; below that
   `available` is floored by `lineH` and the 1px clip can cut the last line.
   STOP and record the limitation for smaller margins.
5. Keep the 1x–2x fallback test.

**Verify**: >2x test passes; forcing `scale = 1` fails `yMax` and pitch.

### Step 3: Keep bounded slices on non-convergence

1. On non-convergence, do **not** publish the unstable `lastSlices` and do
   **not** restore page-rounded `basePageRects`. Instead build bounded uniform
   slices from `blockDirectionStart` to `solverContentEnd` with full page
   height (no reservation), set `m_footnoteReflowFallback = true`, and log.
   This avoids both the blank page and the dead-band mismatch.
2. Keep the base copy only for the case where no slice was produced.
3. The fallback painter then uses the bottom margin, consistent with no
   shortened band.
3. Add a fixture or unit-style probe that invokes the solver with a deliberately
   unstable reservation (e.g. a note whose call sits exactly on a boundary) and
   asserts no blank page, no dead band, and fallback painting. If a stable
   fixture cannot be produced, record it as untested and STOP rather than
   faking it.

**Verify**: scoped suite; the non-convergence path is exercised or recorded.

### Step 4: Make the weak tests falsifiable

1. `measured lines match painted lines`: also assert the painted baseline pitch
   equals `rec["line_spacing"] * 72/96` within 1.5 pt. The old `countLines()`
   pitch (14) differs from `lineSpacing` (~15.2) and must fail.
2. `two notes share the reserved band cumulatively`: for A5/15 mm the band is
   ~33 lines; use a 1–2 line first note and a second note around 32–33 lines so
   cumulative and non-cumulative allocation differ. Verify the window from the
   dump and record it; or assert the retained second-note height against
   `reserved`.
3. `fallback long note shrinks inside the margin`: assert painted word height
   (not only pitch) is below the unshrunk word height.
4. `footnote area does not overlap body content`: make the body fill most of
   the page so its last line sits near the note area, then compare note `y0`
   to the max body `y1`. A top-of-page two-line fixture would pass regardless.
5. `counter(pages)` on a footnote document: add the footer counter to the
   40-note fixture and assert it equals `pf`, not only the footnote-free doc.

**Verify**: for each changed test, the mutation named in Step 4 fails.

### Step 5: Regenerate series 0048 and run the full suite

1. Verify the snapshot is post-0047 by extracting a pristine 2.54.1 tarball,
   applying series 0001–0047, and comparing it with `/tmp/wk-pre-006`
   (`diff -qr`); then diff; STOP on added/deleted files.
2. Emit per-file diff with `diff --git`/`--label a/...` to `/tmp/0048.patch`
   (same loop as plan 005 Step 6), save as
   `engine/webkit-fork/patches/series/0048-footnote-ink-bound-and-fallback.patch`;
   append to `patches/webprint-paged-media-2.54.patch`; bump series 47→48 in
   `patches/MANIFEST.txt` (aggregate files stay 50).
3. Incremental apply check:
   `rm -rf /tmp/wk-check && cp -a /tmp/wk-pre-006 /tmp/wk-check; cd /tmp/wk-check && git apply --check /tmp/0048.patch`.
   Aggregate check: `curl -fsSL -o /tmp/webkitgtk-2.54.1.tar.xz
   https://webkitgtk.org/releases/webkitgtk-2.54.1.tar.xz`, extract to
   `/tmp/pristine`, `cd /tmp/pristine/webkitgtk-2.54.1 && git apply --check
   engine/webkit-fork/patches/webprint-paged-media-2.54.patch`.
4. Update plan 006, plan 005 status, `plans/README.md`, and the 47→48 strings in
   `UPSTREAM.md`/`webprint_status.md`.

**Verify**: apply checks exit 0; full suite `13/13`; `git status` only in-scope +
new patch.

## Test plan & coverage

- `page-height wrapper stays one page` — fails at `7ff5485` (2 pages).
- `full-page document with footnote keeps last word and no blank page`.
- `fallback >2x note stays on paper` — all words present, `yMax <= footerTop`.
- `fallback 1x–2x note shrinks` — pitch and word height.
- `measured lines match painted lines` — pitch assertion.
- `two notes share the reserved band cumulatively` — mid-window fixture.
- `footnote area does not overlap body content` — body fills most of the page.
- `counter(pages) matches page count on a footnote document`.
- Existing tests unchanged.

Falsifiability bar:

| Neuter this | Test must fail | Observed |
|---|---|---|
| remove ink-only rule / restore block-box fallback | `page-height wrapper stays one page` | |
| fallback scale floor restored to 0.5 | `fallback >2x note stays on paper` | |
| painter pitch diverges from `lineSpacing` | `measured lines match painted lines` | |
| non-cumulative allocation | `two notes share the reserved band cumulatively` | |
| counter(pages) forced to `pf-1` | `counter(pages) matches page count on a footnote document` | |

## Code review

- **Ink extent**: text display boxes may miss inline/replaced content. There is
  no block-box fallback; background-only content is deliberately not ink. Check
  a background-only page-height wrapper (1 page) and an image-only page.
- **Solver termination**: ink end can be inside a line; ensure the final slice
  still includes the line’s bottom and the last word.
- **Fallback scaling**: sub-0.25 text is unreadable; log and document. Hard clip
  must not hide the call marker.
- **Non-convergence**: bounded uniform slices plus fallback must not leave a
  dead band or a blank page; membership is recomputed from those slices.
- **What green tests miss**: vertical/RTL/tiled, rich notes, floats.

## Done criteria

- [x] page-height wrapper fixture renders 1 page.
- [x] full-page last word present; no blank page.
- [x] fallback >2x note stays on paper with all words.
- [x] weak tests fail under their named mutations.
- [x] patch 0048 applies incrementally and aggregate.
- [x] full suite `13/13`.
- [x] docs/plan statuses updated.
- [x] `git status` only in-scope + new patch.

## STOP conditions

- Ink extent cannot distinguish a page-height wrapper from real ink without
  dropping content.
- The final slice loses a line or word.
- Non-convergence cannot be made deterministic in a fixture.
- A step needs files outside Scope.
- Full suite regresses in an unrelated module.

## Maintenance notes

- Ink extent is the durable bound; do not revert to block-box bottoms.
- Fallback must never paint outside the paper; clip is the backstop.
- Non-convergence publishes bounded slices, not page-rounded base rects.
- Patch count strings must track series 48.
