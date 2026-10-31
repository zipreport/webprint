# Plan 005: Fix footnote blank pages, dangling calls and hollow tests

> **Executor instructions**: Follow the steps in order. Run every verification
> and confirm the expected result before moving on. If a STOP condition occurs,
> stop and report. This plan supersedes the remaining work in plan 004 and
> builds on branch `feature/gcpm-footnotes` at commit `a685586`.

## Status

- **Priority**: P1
- **Effort**: M
- **Risk**: MED
- **Depends on**: — (builds on `feature/gcpm-footnotes` @ `a685586`)
- **Category**: bug
- **Planned at**: commit `a685586`, 2026-10-31
- **Issue**: —
- **Premise verified**: pending — needs review-plan before dispatch.

## Why this matters

The Route B branch is green but not landable: a one-page document with one
footnote renders as two pages, the second empty, because the solver slices to the
page-sized `documentRect().maxY()` instead of the real content bottom. Three
tests are hollow: reservation accepts `pf >= pw`, the two-note test passes when
the second note is dropped, and the warm “flag reset” test cannot detect a
missing reset. A note truncated to zero lines still paints its call marker, and
the fallback painter no longer shrinks long notes. This plan fixes the behavior
and makes the tests able to fail for the stated reasons.

## Current state

Repository `.`, branch
`feature/gcpm-footnotes`, HEAD `a685586`. WebKit source is untracked under
`engine/webkit-fork/build/`; tracked deliverables are the patch series.

- `PrintContext.cpp:309` — `while (cursor < blockDirectionEnd)` with
  `blockDirectionEnd = documentRect().maxY()` (`:212`), which is page-sized in
  print; after reserving the last page the loop emits an empty slice.
- `PrintContext.cpp:1163-1180` — supported/fallback branches; fallback leaves
  lines untouched.
- `WebPrintOperationGtk.cpp:1060-1074` — computes total height and fallback
  `startY`; no shrink.
- `WebPrintOperationGtk.cpp:1077` — skips empty lines for the body; `:1110-1127`
  still paints the call marker unconditionally.
- `tests/render/test_footnotes.py:290-292` — reservation check is `pf >= pw`.
- `:228-230` — two-note check only asserts `FIRSTTAIL in` / `SECONDTAIL not in`.
- `:245-256` — warm reset test; `PrintContext` is per print job and the flag is
  re-derived, so the test cannot detect a missing reset.
- `:175-180` — body-overlap compares note `yMin` to body `yMin`.
- Series is 46 patches (`0046-approximate-footnotes.patch`).

## Commands you will need

| Purpose | Command | Expected |
|---|---|---|
| Snapshot | `rm -rf /tmp/wk-pre-005 && cp -a engine/webkit-fork/build/webkitgtk-2.54.1 /tmp/wk-pre-005` | `/tmp/wk-pre-005/Source` exists |
| Rebuild | `CONTAINER="$(docker ps --format '{{.Names}}' \| grep '^webkit-dev' \| head -1)"; test -n "$CONTAINER"; docker exec -w /build/build254 "$CONTAINER" ninja -j8` | exit 0 |
| Scoped | `./scripts/webprint-test.sh tests/render/test_footnotes.py` | `footnotes: N/N passed` |
| Full | `./scripts/webprint-test.sh` | `13/13 test modules passed` |
| Patch check | `rm -rf /tmp/wk-check && cp -a /tmp/wk-pre-005 /tmp/wk-check && cd /tmp/wk-check && git apply --check <patch>` | exit 0 |

Run the scoped test once before the first rebuild so the container exists.

## Scope

**In scope**:

- `.../Source/WebCore/page/PrintContext.cpp` / `.h`
- `.../Source/WebKit/WebProcess/WebPage/gtk/WebPrintOperationGtk.cpp`
- `tests/render/test_footnotes.py`
- `engine/webkit-fork/patches/series/`, `patches/MANIFEST.txt`,
  `patches/webprint-paged-media-2.54.patch`
- `engine/webkit-fork/UPSTREAM.md`
- `plans/`, `footnote_plan.md`, `webprint_status.md`, `README.md`

**Out of scope**: parser/model changes, Route A, vertical reflow, policies,
continuation, Paged.js.

## Git workflow

- Continue on `feature/gcpm-footnotes`; commit per step (`print:`, `tests:`,
  `docs:`).
- Do not push or open a PR unless the operator says so.
- Commit only source patch series, tests and docs; the build tree is ignored.

## Steps

### Step 0: Snapshot and reproduce the blank page

1. Run the snapshot.
2. Create a host-visible fixture in `/tmp` (not the test's temp dir) and render it:
   `<style>@page{size:A4;margin:20mm}</style><body><p>Text<span style="float:footnote">FOOTNOTE</span> more</p></body>`.
   Use `./scripts/webprint-test.sh` with a temporary module or the engine CLI, then
   `pdfinfo` the output. It must report 2 pages with page 2 empty at this commit.
3. Add the failing test first (Step 4.1) before the code fix if possible.

**Verify**: snapshot exists; the host fixture reproduces 2 pages.

### Step 1: Bound the solver to the real content bottom

1. Add `int PrintContext::measuredContentBlockEnd(RenderView&)`:
   - walk `RenderBox`es; skip `RenderView`, the hidden footnote renderers
     (`isFootnoteStyle`), and out-of-flow boxes;
   - track the maximum `absoluteBoundingBoxRect().maxY()` of in-flow boxes **and
     their line boxes**, excluding `html`/`body` containers whose height equals
     the viewport;
   - for a document whose only content is positioned/floating, include those
     boxes if they are not the hidden footnote; if no box yields a value, fall
     back to `documentRect().maxY()`;
   - if `measured <= blockDirectionStart`, keep `blockDirectionEnd` unchanged
     (never emit zero page slices).
2. In `computePageRectsWithPageSizeInternal`, compute
   `solverContentEnd = min(blockDirectionEnd, measuredContentBlockEnd(*view))`;
   if `solverContentEnd <= blockDirectionStart`, use `blockDirectionEnd`.
   Use `solverContentEnd` in the solver’s `while (cursor < solverContentEnd)`.
3. Do not change uniform page-rect generation or the painter.
4. Rebuild; the host one-page fixture must now be **1 page** with the note on page 1.

**Verify**: scoped suite passes; `pdfinfo fn.pdf` → `Pages: 1`.

### Step 2: Do not paint a call marker for a dropped note

1. Add `bool dropped { false }` to `PrintContext::Footnote`, set when
   truncation leaves zero lines.
2. In the painter’s call-marker loop (`WebPrintOperationGtk.cpp:1110`), skip
   `fn.dropped` / `fn.lines.isEmpty()`.
3. Emit a zero-line dump record for a dropped note (`page reserved lineSpacing
   0 <dropped text>`) instead of skipping the page; update `read_dump()` to
   accept it.
4. Fixture: three notes, or a first note large enough that the 75% cap leaves
   no line for the second. Give the dropped note a unique
   `::footnote-call{content:"DROPCALL"}` and `::footnote-marker{content:"DROP "}`.
   Assert `DROPCALL` is absent from the PDF and the dump records `dropped` with
   zero lines.

**Verify**: scoped suite passes; the new test fails if the call skip is removed.

### Step 3: Restore shrink-to-fit in the fallback painter

1. In the fallback branch, compute the scale **before** using totalHeight:
   `scale = min(1.0f, available / totalHeight)`, floor 0.5; a note more than
   2x the available band is a STOP (do not silently clip).
2. Apply the scale consistently: multiply `totalHeight`, `startY`, the
   separator offset, `paintFontSize` and `lineSpacing * layoutToDevice` by
   `scale`. Do not re-wrap; draw the stored lines.
3. Test with a block-level footnote (unsupported shape) whose full height is
   between 1x and 2x the available margin. Assert the painted note's `yMax`
   is within `contentBottom` (not `footerTop`) and the drawn font/line height
   is smaller than the unshrunk size (use `pdftotext -bbox` word height or the
   dump). Do not assert `footerTop`, which is below the content bottom.

**Verify**: scoped suite passes; forcing `scale = 1` makes the fallback test
fail with text below `contentBottom`.

### Step 4: Replace the hollow tests

1. Import `PdfReader` at the top of `tests/render/test_footnotes.py`.
   `single-page footnote document stays one page`: render the host fixture;
   assert `len(PdfReader(...).pages) == 1` and the note is on page 1.
2. `footnotes reserve space`: change `pf >= pw` to `pf > pw` for the 40-note
   fixture (observed 27 > 25); keep stability (`pf == pf2`).
3. `two notes share the reserved band cumulatively`: assert both `FIRSTNOTE`
   and `SECONDNOTE` appear; only `SECONDTAIL` may be absent. A total drop of the
   second note must fail.
4. Remove `fallback flag resets between renders`: `PrintContext` is per print
   job and the flag is re-derived, so the test cannot detect a missing reset.
   Do not replace it with a duplicate reservation test.
5. `body does not overlap note area`: compare the first note’s `y0` to the
   maximum body word `y1`, not body `yMin`.
6. Keep CALLMARK, measured-lines, containment and `counter(pages)` tests.

**Verify**: scoped suite passes; removing reservation, dropping the second
note, or removing the call-marker skip makes the named test fail.

### Step 5: Gate and document the debug dump

1. Keep `WEBPRINT_FOOTNOTE_DUMP` test-only; add a comment in
   `PrintContext.cpp` that it is an operator-controlled debug sink, equivalent
   to `WEBPRINT_TARGET_PAGES_FILE`, and must not be exposed to untrusted input.
2. Mention the test-only env var in `webprint_status.md`/`footnote_plan.md` if
   the debug path is documented at all.

**Verify**: docs mention it as test-only; no production path reads it unless
the env var is set.

### Step 6: Regenerate the series and run the full suite

Use `/tmp/wk-pre-005`.

1. Check added/deleted files:
   `diff -qr /tmp/wk-pre-005 engine/webkit-fork/build/webkitgtk-2.54.1 | grep "Only in"`;
   STOP if any.
2. Emit a per-file diff with real labels; for each changed `Source/...` file:
   `diff -u --label a/$f --label b/$f /tmp/wk-pre-005/$f build/.../$f`
   and prefix each block with `diff --git a/$f b/$f`. Save as
   `patches/series/0047-footnote-pagination-fixes.patch`, append to
   `patches/webprint-paged-media-2.54.patch`, bump the series count (46→47) in
   `patches/MANIFEST.txt`. The aggregate file count stays 50.
3. Verify the incremental patch against `/tmp/wk-pre-005` and the aggregate
   patch against a pristine tarball (direct `curl`, not `build.sh`).
4. Update plan 005, plan 004 status and `plans/README.md`; reconcile the
   “46-patch” strings in `UPSTREAM.md` and `webprint_status.md`.

**Verify**: incremental apply exits 0; full suite `13/13`; `git status` shows
no build-tree files.

## Test plan & coverage

Layer: integration/render plus the debug dump.

- `single-page footnote document stays one page` — fails at `a685586` (2 pages).
- `footnotes reserve space` — `pf > pw`; fails if reservation is disabled.
- `two notes share the reserved band cumulatively` — both starts present.
- `zero-line note has no call marker` — dropped note’s call absent.
- `fallback long note shrinks inside the margin` — block-level note, no overflow.
- `body does not overlap note area` — max body `y1` < note `y0`.
- Existing CALLMARK/measured-lines/containment/counter tests unchanged.

Falsifiability bar:

| Neuter this | Test must fail | Observed |
|---|---|---|
| restore `solverContentEnd = blockDirectionEnd` | `single-page footnote document stays one page` | |
| force `reserved[p] = 0` | `footnotes reserve space` | |
| skip the dropped-note call check | `zero-line note has no call marker` | |
| force fallback `scale = 1` | `fallback long note shrinks inside the content box` | |
| force the second note’s lines empty | `two notes share the reserved band cumulatively` | |

## Code review

Reviewer should distrust:

- **`measuredContentBlockEnd`**: excluding `html`/`body` and footnote boxes is
  heuristic; a document whose content is only a float or positioned box could
  under-measure and drop content. Check with a one-line doc, a full-page doc and
  a doc with a trailing float.
- **Solver loop termination**: bounding to a smaller end can stop before the
  last body line if the measurement excludes a box. Verify the last word is
  present.
- **Fallback shrink**: scaling stored lines without re-wrapping can make text
  narrower than the margin but preserves lines; ensure the scale is applied to
  both font and advance.
- **Dropped-note call**: ensure a dropped note is dropped from both body and
  call, and numbering still follows document order.
- **What green tests miss**: vertical/RTL/tiled, rich note content.

## Done criteria

- [ ] the host one-page fixture renders as 1 page with the note on page 1.
- [ ] scoped suite passes with the new tests; full suite `13/13`.
- [ ] every falsifiability row executed and captured.
- [ ] patch 0047 applies to `/tmp/wk-pre-005`.
- [ ] docs/plan statuses updated.
- [ ] `git status` only in-scope + new patch.

## STOP conditions

- Content-bottom measurement cannot distinguish viewport height from real
  content.
- Bounding the solver drops a body line or note in a fixture.
- Fallback shrink still overflows or clips text.
- The dropped-note call cannot be suppressed without affecting numbering.
- A step needs files outside Scope.
- The full suite regresses in an unrelated module.

## Maintenance notes

- The solver is still a clip-window approximation; do not extend it to Route A.
- `measuredContentBlockEnd` must stay in sync with any new print container.
- Test-only env sinks must not be exposed to untrusted documents.
- Patch count strings must track the series (46→47).
