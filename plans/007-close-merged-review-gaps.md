# Plan 007: Close the second merged-review footnote gaps

> **Executor instructions**: Follow the steps in order. Run every verification
> and confirm the expected result before moving on. If a STOP condition occurs,
> stop and report. This plan builds on source state `7edd24c` (branch HEAD
> `0c68965`) and fixes the second merged-review findings against plan 006.
>
> **Drift check (run first)**: `git diff --stat 7edd24c..HEAD -- tests/render/test_footnotes.py engine/webkit-fork/patches` — expected empty for source/test state. The WebKit build tree is untracked; read the Current state excerpts against the live files anyway.
>
> **Execution mode (operator override, 2026-11-01):** run directly in the main
> checkout `.` against the existing
> `engine/webkit-fork/build` tree. Do **not** create a worktree. Do **not**
> commit or push; leave changes in the working tree for the reviewer.

## Status

- **Priority**: P1
- **Effort**: M
- **Risk**: MED
- **Depends on**: — (builds on source state `7edd24c`; branch HEAD `0c68965`)
- **Category**: bug
- **Planned at**: commit `7edd24c`, 2026-11-01
- **Issue**: —
- **Premise verified**: 2026-11-01, by manual premise review (review-plan skill unavailable).
- **Review result**: BLOCKED by execution review (2026-11-01). Full suite 13/13
  and the new tests pass, but a fallback note at the documented 8.5 mm margin is
  dropped entirely: `available = max(lineH, footerTop - contentBottom)` floors
  the band above the real margin, then the line-truncation check drops the first
  line. A manual render at 8.5 mm produced `Body\n1` with no note text. Also,
  truncating one note uses `break`, skipping later notes on the same page.
  (Committed after the fix in `429a0d3` / `4c7c0a3`.)
  **Fixed 2026-11-01** in the same non-isolated checkout: `available` is the
  real band for supported margins (the `lineH` floor now applies only below
  8.5 mm), so an exact 8.5 mm note is scaled to fit instead of being dropped;
  truncation no longer breaks the footnote loop, so a later note with a smaller
  line advance is still painted. Two regression checks were added
  (`fallback 8.5 mm margin keeps the note`, `truncating a note does not skip
  later notes`); both fail when the respective defect is reinstated, and the
  skip check also pins that the first note really was truncated (`BIGEND`
  absent) and that both notes stay on one page. A third check
  (`fallback just below the limit keeps the first line`) closes the 8.4 mm
  cliff: below the limit the first line is now scaled into the band instead of
  being dropped with the whole note. All falsifiability rows were reproduced
  against the fixed build. Scoped 31/31, full 13/13; patch 0049 reapplied
  incrementally and in the aggregate. Committed in `429a0d3` / `4c7c0a3`;
  awaiting merge.
- **Execution result**: COMPLETE (2026-11-01, operator-authorized non-isolated
  run against the existing build tree). 5 mm fallback truncates at the footer;
  non-convergence publishes an observable `meta nonconverged` flag and bounded
  slices; background/image/hidden-text fixtures isolate their ink rules; pitch
  and cumulative height use the painter's dumped points-per-layout-unit; a
  call-only final line keeps its call and note together. Scoped footnotes suite
  31/31; full suite 13/13; patch 0049 applies incrementally and in the
  aggregate to pristine 2.54.1. Committed in `429a0d3` (code) / `4c7c0a3`
  (docs).

## Why this matters

The second merged review accepted the ink bound and fallback design but found
that the tests and docs still overclaim: below the supported 8.5 mm bottom
margin the fallback can clip text, the non-convergence test does not reliably
exercise the branch it names, the background/image fixtures contain text that
supplies their ink, the pitch assertion absorbs a unit error, and a long
fallback note can overprint bottom margin boxes. This plan closes those gaps and
makes the guarantees measurable, then ships series 0049.

## Current state

Repository `.`, branch
`feature/gcpm-footnotes`, HEAD `7edd24c`. WebKit source is untracked under
`engine/webkit-fork/build/`; tracked deliverables are the patch series.

- `PrintContext.cpp:875-927` — ink-only `measuredContentInkEnd`; no call-marker
  ink, no visibility/opacity check.
- `PrintContext.cpp:341-363` — non-convergence publishes bounded slices and
  sets fallback, but the dump has no `nonconverged` marker.
- `WebPrintOperationGtk.cpp:1069-1094` — fallback `footerTop = midBottom - 2`,
  no margin-box clearance; separator drawn at `startY - 4`.
- `tests/render/test_footnotes.py:121-139` — “background-only” wrapper contains
  text; `:178-189` “image-only” page contains a text paragraph.
- `:146-170` — non-convergence fixture passes with a 0.008 pt margin and does not
  assert the branch/flag.
- `:298-305` — pitch tolerance ±1.5 pt absorbs the `layoutToDevice` unit error.
- `:488-501` — two-note height bound allows +25 pt slack; observed painted
  height exceeds reserved by ~21 pt.
- `webprint_status.md:196-198` — claims long fallback notes keep all words with
  no margin caveat.
- Series is 48 patches; 0048 is latest.

## Commands you will need

| Purpose | Command | Expected |
|---|---|---|
| Snapshot | `rm -rf /tmp/wk-pre-007 && cp -a engine/webkit-fork/build/webkitgtk-2.54.1 /tmp/wk-pre-007` | `/tmp/wk-pre-007/Source` exists |
| Rebuild | `CONTAINER="$(docker ps --format '{{.Names}}' \| grep '^webkit-dev' \| head -1)"; test -n "$CONTAINER"; docker exec -w /build/build254 "$CONTAINER" ninja -j8` | exit 0 |
| Scoped | `./scripts/webprint-test.sh tests/render/test_footnotes.py` | all checks pass |
| Full | `./scripts/webprint-test.sh` | `13/13 test modules passed` |
| Patch check | `rm -rf /tmp/wk-check && cp -a /tmp/wk-pre-007 /tmp/wk-check && cd /tmp/wk-check && git apply --check /tmp/0049.patch` | exit 0 |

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
2. Add the failing tests first (Steps 1–4) and run them to confirm they fail at
   `7edd24c`.

**Verify**: snapshot exists; new tests fail for the stated reasons.

### Step 1: Make the fallback margin limit explicit and testable

1. Define the supported fallback bottom margin as **≥ 8.5 mm**. Below it, the
   painter must not claim “all words kept”: log, shrink, and clip to `footerTop`.
2. Fallback must **truncate the local line list** at `footerTop`, not rely on
   a graphics clip: `pdftotext` ignores clip paths, so a clipped tail is still
   extracted. In the painter, drop trailing `fn.lines` whose bottom would
   exceed `footerTop` (or stop drawing before them). A `clipped` dump flag is
   optional; the load-bearing assertions are:
   - no note word has `y1 > footerTop`;
   - the fixture's tail word is absent from `pdftotext`;
   - the docs state the 8.5 mm limit.
3. Update `webprint_status.md`/`footnote_plan.md`: “all words kept” applies only
   to supported margins ≥8.5 mm; below that the tail may be truncated.

**Verify**: 5 mm fixture stays on paper; docs contain the limit; the new test
fails if the clip/meta flag is removed.

### Step 2: Make non-convergence observable and falsifiable

1. Add a dedicated `m_nonconverged` flag (do not reuse
   `m_footnoteReflowFallback`, which is also set for unsupported shapes) and a
   dump meta record when it is set. Keep the existing five-field page records;
   update `read_dump()` to skip/parse the meta line.
2. Change the non-convergence fixture so reverting to `basePageRects` produces a
   **different page count**: add a tall empty block so `docRect > pageHeight`
   but ink end is below one page (bounded = 1 page, base = 2 pages), plus a
   boundary call that oscillates membership.
3. Assert the meta flag is set, the note is painted once, and no page is blank.
4. If a deterministic non-convergence fixture cannot be produced, mark the
   branch **untested** and STOP; do not keep a test that passes for the wrong
   reason.

**Verify**: the new test fails when the bounded-slice branch is replaced by
`basePageRects`; it passes at HEAD.

### Step 3: Isolate the ink fixtures

1. Background-only fixture: remove text from inside the `height:100%` wrapper;
   put the footnote call/text in a sibling paragraph outside the wrapper.
   Assert 1 page and that removing the ink-only rule gives 2 pages.
2. Image-only fixture: put the image on a later page and the call text on an
   earlier page; assert the image page is preserved. Removing `RenderReplaced`
   handling must change the page count.
3. Add a hidden-text wrapper case: `visibility:hidden;position:absolute;
   bottom:0` text in a page-height wrapper must not count as ink (fix
   `measuredContentInkEnd` to skip non-visible text). Place it at the wrapper
   bottom so removing the visibility skip changes the page count.

**Verify**: each fixture fails when its named ink rule is removed.

### Step 4: Tighten pitch and cumulative tests

1. Dump a **points-per-layout-unit** factor (`layoutToDevice * 72 / DPI`) with
   each page record or a meta line. Compute the expected pitch as
   `line_spacing * points_per_layout_unit`; tighten tolerance to ±0.5 pt. A
   painter that drops `layoutToDevice` must fail.
2. Two-note test: convert `reserved` to points with `points_per_layout_unit`
   (observed 478 * 0.8002 ≈ 382.5 pt) and assert painted height ≤ reserved + 2
   pt. The reported +21 pt excess was the wrong `72/96` conversion, not a
   reservation bug; do not change reservation semantics unless the corrected
   units still exceed it.
3. Add a call-only final-line fixture: a footnote call on the last line with no
   other text. Extend `measuredContentInkEnd` to include the call’s reference
   line-height so the call stays on the call page.

**Verify**: the pitch mutation and the two-note mutation fail; the call-only
fixture keeps the call and note on the same page.

### Step 5: Regenerate series 0049 and run the full suite

1. Verify `/tmp/wk-pre-007` is post-0048 via pristine 2.54.1 + series 0001–0048;
   diff; STOP on added/deleted files.
2. Emit `/tmp/0049.patch` with GNU `diff -u --label a/... --label b/...`
   (not `git diff --no-index --label`), save as
   `engine/webkit-fork/patches/series/0049-footnote-fallback-test-gaps.patch`,
   append to `patches/webprint-paged-media-2.54.patch`, bump series 48→49 in
   `patches/MANIFEST.txt` (aggregate files stay 50).
3. Incremental apply check; aggregate check against a pristine 2.54.1 tarball.
4. Update plan 007, plan 006 status, `plans/README.md`, and the 48→49 strings.

**Verify**: apply checks exit 0; full suite `13/13`; `git status` only in-scope +
new patch.

## Test plan & coverage

- `fallback 5 mm margin truncates explicitly` — no note word has `y1 > footerTop`; tail absent.
- `fallback 8.5 mm margin keeps the note` — the note and every word survive at the documented limit.
- `fallback just below the limit keeps the first line` — an 8.4 mm single-line note is scaled into the band, not dropped.
- `truncating a note does not skip later notes` — a later small-font note is still painted, on the same page.
- `non-convergence is observable` — meta flag + no blank page; fails on
  `basePageRects` revert.
- `background-only wrapper isolates ink` — no text inside wrapper.
- `image-only later page isolates RenderReplaced` — call text on page 1.
- `hidden text is not ink` — page-height wrapper with hidden text stays 1 page.
- `pitch uses layout_to_device` — ±0.5 pt.
- `two-note painted height ≤ reserved + 2 pt`.
- `call-only final line keeps call and note together`.
- Existing 25 footnote checks unchanged.

Falsifiability bar:

| Neuter this | Test must fail | Observed |
|---|---|---|
| fallback truncation | `fallback 5 mm margin truncates explicitly` | FAIL: `max_y=588.4` > footerTop 585.9 |
| `lineH` floor on the supported band | `fallback 8.5 mm margin keeps the note` | FAIL: note absent, `words=5` |
| outer `break` after a truncated note | `truncating a note does not skip later notes` | FAIL: `small=False` |
| bounded-slice non-convergence branch | `non-convergence is observable` | FAIL: `pages=2 nonempty=1` |
| ink-only rule (block boxes count) | `background-only page-height wrapper stays one page` | FAIL: `pages=2` |
| `RenderReplaced` ink | `image-only later page isolates RenderReplaced` | FAIL: `pages=1` |
| visibility skip | `hidden text is not ink` | FAIL: `pages=2` |
| pitch `layout_to_device` | `measured lines match painted lines` | FAIL: pitch 19.00 vs expected 15.20 |
| cumulative reservation | `two notes share the reserved band cumulatively` | FAIL: `second_retained=149` (>140) |

All rows reproduced 2026-11-01 against the fixed build: each mutation was
rebuilt and the named test failed; the restored tree is 31/31.

## Code review

- **Fallback margin policy**: 8.5 mm is a chosen product limit; the code must
  truncate the line list at `footerTop`, not merely clip, and docs must not
  overclaim.
- **Non-convergence meta**: keep the page dump parseable; do not break
  `read_dump()`.
- **Fixture isolation**: no text inside the background wrapper; image page must
  be the only ink on that page.
- **Pitch/height units**: `layout_to_device` is a device factor; compare in the
  same units.
- **Margin boxes**: fallback notes may overprint bottom margin boxes; this is a
  documented limitation, not part of this plan.
- **What green tests miss**: vertical/RTL/tiled, rich notes.

## Done criteria

- [x] 5 mm fallback fixture stays on paper; tail is absent and no word exceeds `footerTop`.
- [x] 8.5 mm margin keeps the note (fails with the `lineH` floor reinstated).
- [x] Below-limit short note keeps its first line (8.4 mm fixture).
- [x] Truncating one note does not skip later notes (fails with the outer `break` reinstated).
- [x] non-convergence test fails on `basePageRects` revert.
- [x] background/image/hidden-text fixtures fail when their ink rule is removed.
- [x] pitch and two-note assertions use device units; mutations fail.
- [x] patch 0049 applies incrementally and aggregate.
- [x] full suite `13/13`.
- [x] docs/plan statuses updated.
- [x] `git status` only in-scope + new patch.

## STOP conditions

- A deterministic non-convergence fixture cannot be produced.
- The 8.5 mm product limit is rejected (operator decides).
- Pitch/height unit reconciliation changes the reserved band semantics.
- A step needs files outside Scope.
- Full suite regresses.

## Maintenance notes

- Supported fallback margin is ≥8.5 mm; document it and keep the clip honest.
  The `lineH` floor must stay scoped to unsupported margins, or the documented
  limit regresses to a dropped note. Below the limit, scale the first line to
  the real band so the floor cannot drop the whole note.
- After truncating one note, keep iterating: a later note with a smaller line
  advance may still fit above `footerTop`.
- Fallback notes may overprint bottom margin boxes; recorded as a limitation.
- Non-convergence must remain observable; do not remove the meta record.
- Ink is text/replaced content only; background-only is deliberately not ink.
- Series count must track 49.
