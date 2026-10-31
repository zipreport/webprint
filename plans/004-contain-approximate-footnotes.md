# Plan 004: Contain the approximate footnote path (Route B)

> **Executor instructions**: Follow the steps in order. Run every verification
> and confirm the expected result before moving on. If a STOP condition occurs,
> stop and report. Do not claim true GCPM: this plan keeps the clip-window
> solver and makes its limits explicit.

## Status

- **Priority**: P1
- **Effort**: M
- **Risk**: MED
- **Depends on**: — (Route B selected in 003; no code dependency)
- **Category**: direction
- **Planned at**: commit `615562c`, 2026-10-31
- **Issue**: —
- **Premise verified**: 2026-10-31, by coding:review-plan
- **Review result**: BLOCKED after post-execution branch review (2026-10-31).
  Execution is green (13/13) but not landable:
  - HIGH: short footnote documents gain a blank trailing page. The solver
    slices to `documentRect().maxY()`, which is page-sized, so after reserving
    the last page it emits an empty slice. A one-page document with one note is
    2 pages, page 2 empty.
  - HIGH: the reservation test (`pf >= pw`) can pass with reservation removed
    and accepts the spurious page.
  - MED: a note truncated to zero lines still paints its call marker.
  - MED: the two-note test passes when the second note is dropped entirely.
  - MED: the warm "fallback flag resets" test cannot detect a missing reset.
  - LOW/MED: the fallback painter no longer shrinks long notes.
  The original "fallback flag resets" falsifiability row was removed for the
  same unobservable-reset reason. Changes are uncommitted/blocked for rework.
- **Execution status**: SUPERSEDED by plan 005 (2026-10-31). Plan 005 addresses
  the blank trailing page, dangling call marker, fallback shrink and hollow
  tests above; its rework is in the working tree pending review.

## Why this matters

Route A is an XL WebKit port. Route B keeps the working horizontal
approximation but stops pretending it is GCPM. The current path puts the call
marker at content left, reserves using a hidden-box height that the painter does
not use, and silently changes behavior on unsupported shapes. This plan restores
the call x for the supported inline case, makes measurement and paint share one
line model, makes the fallback predicate real, clamps paint to the content box,
and renames the feature to "approximate footnotes (horizontal single-column)".

## Current state

Repository `.`, branch
`feature/gcpm-footnotes`, HEAD `615562c`. WebKit source is untracked under
`engine/webkit-fork/build/`; tracked deliverables are the patch series.

- `CSSParser.cpp:2074-2079` pins the hidden note with
  `position:absolute; visibility:hidden; left:0; right:0`. `PrintContext.cpp:1017`
  derives `callX` from `absoluteBoundingBoxRect().x()`, so the synthetic
  `left:0` puts the call at content left. For an **inline-level** note, removing
  the pins lets modern inline layout record the static x after preceding content
  (`InlineLine.cpp:604-606`, `InlineDisplayContentBuilder.cpp:531-534`,
  `LayoutIntegrationLineLayout.cpp:657-672`); block-level notes still get the
  line start.
- `PrintContext.cpp:223` has a local `unsigned pageCount`; `:252` compares
  `m_pageRects.size() == pageCount` against that local. **The guard is not
  tautological** — it rejects horizontal tiling. It must be captured before
  slicing, not recomputed after.
- `PrintContext.cpp:253-260` reserves from hidden-box height; `:1021` stores
  `Footnote::height`, which the painter never reads.
- `WebPrintOperationGtk.cpp:1042` uses `lineH = 14 * DPI/96`; `:1049`/`:1109`
  re-wrap with `countLines()` using `fn.marker` style/text.
- `PrintContext.cpp:978-1027` builds notes from `textContent()` and pseudo
  styles; `elementTextForStringSet()` (`:886-904`) differs (adds spaces).
- Tests: `test_footnotes.py` call check is y-only (`:99-102`); reservation
  check is `:133-135`; duplicate `with_fn` is `:114-123`.
  `test_native_paged.py:628-651` (P10) and `test_vertical.py:80` remain valid
  contracts, not "old behavior".
- Series has 45 patches; `UPSTREAM.md:88` and `webprint_status.md:116,151` say
  "44-patch".

## Commands you will need

| Purpose | Command | Expected |
|---|---|---|
| Snapshot | `rm -rf /tmp/wk-pre-004 && cp -a engine/webkit-fork/build/webkitgtk-2.54.1 /tmp/wk-pre-004` | `/tmp/wk-pre-004/Source` exists |
| Start/refresh test container | `./scripts/webprint-test.sh tests/render/test_footnotes.py` | creates/reuses `webkit-dev-*`, runs tests |
| Rebuild | `CONTAINER="$(docker ps --format '{{.Names}}' \| grep '^webkit-dev' \| head -1)"; test -n "$CONTAINER"; docker exec -w /build/build254 "$CONTAINER" ninja -j8` | exit 0 |
| Scoped | `./scripts/webprint-test.sh tests/render/test_footnotes.py` | `footnotes: N/N passed` |
| Vertical | `./scripts/webprint-test.sh tests/render/test_vertical.py` | `vertical: N/N passed` |
| Full | `./scripts/webprint-test.sh` | `13/13 test modules passed` |

Run the scoped test once before the first rebuild so the container exists.

## Scope

**In scope**:

- `.../Source/WebCore/css/parser/CSSParser.cpp` (remove synthetic `left:0`/`right:0` only)
- `.../Source/WebCore/page/PrintContext.cpp` / `.h`
- `.../Source/WebKit/WebProcess/WebPage/gtk/WebPrintOperationGtk.cpp`
- `tests/render/test_footnotes.py`, `test_native_paged.py`, `test_vertical.py`
- `engine/webkit-fork/patches/series/`, `patches/MANIFEST.txt`,
  `patches/webprint-paged-media-2.54.patch`, `engine/webkit-fork/UPSTREAM.md`
- `plans/`, `footnote_plan.md`, `webprint_status.md`,
  `docs/upstream-proposal.md`, `README.md`

**Out of scope**: render-tree/layout model changes, true GCPM, overflow policies,
continuation, vertical reflow, `target-counter` convergence, Paged.js, screen.

## Git workflow

- Continue on `feature/gcpm-footnotes`; commit per step (`print:`, `docs:`).
- Do not push or open a PR unless the operator says so.
- Commit only patch-series, tests and docs; the build tree is ignored.

## Steps

### Step 0: Snapshot

Run the snapshot; verify `/tmp/wk-pre-004/Source` exists.

**Verify**: `test -d /tmp/wk-pre-004/Source && echo OK` → `OK`.

### Step 1: Share one line model between solver and painter

1. Extend `PrintContext::Footnote` with `Vector<String> lines`,
   `float lineSpacing { 0 }` (layout px), `float paintFontSize { 0 }` (CSS px
   after shrink), and `float reservedHeight { 0 }` (layout px).
2. Move footnote data collection **before** page slicing:
   - add `collectFootnoteData(float contentWidth)` called after the base page
     size is known and **before** the solver. It walks the render tree, builds a
     preliminary `Footnote` (element, text, marker style/text via
     `applyFootnotePseudo`, call top) and calls `measureFootnoteLines` with
     `contentWidth = pageLogicalWidth` (`pageSizeInPixels.width()` before any
     `pageRect` exists);
   - the solver uses that vector's measured heights; `computeFootnotes()` only
     assigns pages and truncates. It does not measure again.
3. Add `measureFootnoteLines(Footnote&, float contentWidthCssPx)`:
   - build the font from `fn.marker` using the **CSS** values (default 12 px,
     first family, quotes stripped, weight/italic); no `m_yDPI` in WebCore;
   - string = `makeString(fn.marker.text, fn.text)`;
   - split on ASCII whitespace, wrap with `FontCascade::width` at
     `contentWidthCssPx` (use `pageRect.width()`, the layout width);
   - call `font.update(nullptr)` before measuring;
   - line spacing = `font.metricsOfPrimaryFont().lineSpacing()` (CSS px);
   - `height = lines.size() * lineSpacing` (layout px; WebCore font metrics and
     `pageRect` are both layout px, so no conversion here).
4. The painter must draw the stored lines **at the layout width scaled by the
   existing `layoutToDevice` factor** (`WebPrintOperationGtk.cpp:1082-1085`),
   not re-wrap at the GTK width. Add `drawFootnoteLines(...)`:
   - gate on `!footnoteReflowFallback()`; when the flag is true, keep the old
     margin fallback block (`[contentBottom, footerTop]`) and do not clip;
   - build the device font with
     `makeFont(fn.paintFontSize * layoutToDevice * 96.0 / m_yDPI, ...)` because
     `makeFont` already multiplies by `m_yDPI/96`; use
     `font.metricsOfPrimaryFont().ascent()` for the baseline;
   - start at `usableBottom + ascent`;
   - advance by `fn.lineSpacing * layoutToDevice`;
   - clip only the note-body loop to `[usableBottom, contentBottom]`;
   - do **not** use `drawBox` (it centers lines and uses `fontSize * 1.2`);
   - delete only the horizontal `countLines()`/`totalHeight`/`drawBox` block
     (`:1091-1114,1122`); keep `lineH` and the vertical path at `:1136`.
5. Solver reservation must use `lines.size() * lineSpacing` (layout px), not
   `rect.height()`. Delete that hidden-box read.
6. Shrink is line-preserving: scale font size and line spacing together, keep
   the stored lines; log that the note was shrunk.
7. Debug dump: when `WEBPRINT_FOOTNOTE_DUMP` is set, truncate that file on the
   first record written (not on page number 0, which may be outside a print
   range), then append one record per page
   (`page reserved lineSpacing lines text`) after truncation. Do not open `"w"`
   per page.
8. Test: assert the dump's `lines` equals the number of distinct painted `y`
   values for the note in `pdftotext -bbox`, and that
   `lines * lineSpacing <= reserved`. Do not compare against an unrelated
   paragraph.

**Verify**: scoped suite passes; the long-note test is updated to assert the
starting text is present and that the dump either contains `FNLONGEND` or
records a truncated tail; dump/painted line counts agree.

### Step 2: Restore the call x for the supported inline case

1. Add a **failing** test: `<p>CALLHERE<span style="float:footnote">NOTE</span>
   tail</p>` with
   `::footnote-call{content:"CALLMARK"}` and
   `::footnote-marker{content:"NOTEMARK "}`. Select the `CALLMARK` word by
   exact text (not digit), assert `xMin` is within ±3 pt of `CALLHERE`'s
   `xMax`. It must fail at HEAD.
2. Remove `CSSPropertyLeft`/`CSSPropertyRight` from the parser rewrite
   (`CSSParser.cpp:2078-2079`). Do not remove `position:absolute` or
   `visibility:hidden`.
3. Restrict support to notes whose `style().originalDisplay().isInlineType()` is
   true and whose computed `left()`/`right()` are `auto` (author insets are
   rejected by the predicate in Step 3). Block-level notes keep the fallback.
4. Rebuild; the CALLMARK test passes.
5. Check document width/page count did not change (the hidden box is now
   shrink-to-fit): render the existing multi-page fixture and compare
   `nofn` vs `withfn` page counts; both an increase and a decrease are a STOP.

**Verify**: scoped suite passes; CALLMARK x test fails if `left:0` is restored;
page counts unchanged.

### Step 3: Make the supported-shape predicate real

1. Capture booleans outside the solver block, with conservative defaults:
   - `m_basePageHeight = pageLogicalHeight` (layout px);
   - `m_oneTilePerPage = (m_pageRects.size() == pageCount)` using the local
     `pageCount` (`PrintContext.cpp:223`), captured **after** the slicing loop
     and before the solver (`:252`), not before slicing;
   - `m_pageBlockFlipped` / `m_pageInlineFlipped` from the view writing mode;
   - `m_allFootnotesSupported`: every note has
     `originalDisplay().isInlineType()`, computed `position:absolute`,
     `visibility:hidden`, `left()/right()` auto, zero margin/border, and the
     note's **own** writing mode is horizontal and not inline-flipped.
2. `footnoteReflowSupported()` = horizontal page && `!m_pageBlockFlipped` &&
   `!m_pageInlineFlipped` && `m_oneTilePerPage` && `m_allFootnotesSupported`.
   Multi-column is not checked: print forces one column
   (`RenderBlockFlow.cpp:428-431`); record it as an untested limitation.
3. Set `m_footnoteReflowFallback` **outside** the solver gate whenever the
   predicate is false (including tiled/vertical docs that skip the solver), and
   on non-convergence. Reset this flag **and every predicate boolean** in
   `begin()` before the early `if (!frame()) return;` (`PrintContext.cpp:345`).
4. Capture a copy of the base `m_pageRects` before the solver clears it
   (`PrintContext.cpp:320`). On non-convergence restore that copy and log
   `RELEASE_LOG(Printing, "WebPrint footnotes: pagination did not converge")`.
5. Painter gates on a new `PrintContext::footnoteReflowFallback()` accessor
   (WEBCORE_EXPORT), not a recomputed predicate. Add the getter to
   `PrintContext.h`.
6. Delete dead `collectFootnoteCalls()`/`m_footnoteCallYs`.
7. Tests:
   - vertical-rl note stays in the block-end margin;
   - tiled and multi-column are **not reproducible** in the current harness
     (wide content is clipped to one tile at `LocalFrameView.cpp:6291-6308`;
     print forces one column at `RenderBlockFlow.cpp:428-431`). Record both as
     untested limitations; do not claim fixtures.

**Verify**: scoped + vertical pass; both limitations are recorded; no test
claims tiled/multi-column coverage.

### Step 4: Truncate note text to the content box

1. Store the reserved band in **layout px**: in `computeFootnotes()`,
   `reserved = m_basePageHeight - pageRect.height()` where `m_basePageHeight`
   is the uniform layout page height captured before the solver. Apply
   truncation **only** when `footnoteReflowFallback()` is false and
   `reserved > 0`; otherwise leave lines untouched for the margin fallback.
   (Do not use GTK `contentBottom`; WebCore does not have it.)
2. After measuring, process the page's notes in order against a **cumulative**
   remaining band (`remaining = reserved`): if
   `lines.size() * lineSpacing > remaining`, scale font/line spacing once (to a
   floor of 50%); if still too tall, drop trailing lines until they fit; set
   `paintFontSize` and subtract the final height from `remaining`. Store the
   truncated `lines` before the dump. A single-note fixture will not catch
   per-note band sharing; add a two-note fixture.
3. The painter draws only the stored lines. It must not re-truncate or re-wrap.
   If zero lines fit, log and skip the note; this is a documented limitation,
   not a STOP.
4. Add a fixture whose note exceeds the solver's 75% cap (many long lines), so
   the reserved band is genuinely short; assert the dump contains only fitting
   lines, the dropped tail is absent, and no note word has
   `yMax > page_h - bottom_margin`.
5. Remove the duplicate `with_fn` write; keep `counter(pages)` in a separate
   document and assert its extracted word equals the page count.

**Verify**: scoped suite passes; the containment test fails if the line-drop is
removed (dump shows the dropped line).

### Step 5: Rename and document

1. Call the feature **"approximate footnotes (horizontal single-column)"** in
   `footnote_plan.md`, `webprint_status.md`, `docs/upstream-proposal.md` and
   `README.md`. List unsupported shapes: vertical/flipped, RTL call anchoring,
   tiled, multi-column, block-level notes, author insets, rich note content,
   overflow/continuation, clip-window line cuts.
2. Leave `test_native_paged.py` P10 and `test_vertical.py:80` as-is unless the
   change actually alters them; their current contracts are valid.
3. Reconcile patch counts: `UPSTREAM.md:88` and `webprint_status.md:116,151`
   → 46 after the new patch.

**Verify**: `grep -rn "true GCPM" README.md webprint_status.md
docs/upstream-proposal.md footnote_plan.md` returns no claim that the current
path is true GCPM.

### Step 6: Regenerate the patch series

Use `/tmp/wk-pre-004`.

1. Check for added/deleted files **before** writing:
   `diff -qr /tmp/wk-pre-004 engine/webkit-fork/build/webkitgtk-2.54.1 | grep -E "Only in|^Only in"`.
   STOP if any file is added or deleted; the loop below cannot express them.
2. Emit `diff --git` + `diff -u --label a/...` for each changed source file into
   `/tmp/0046-approximate-footnotes.patch`.
3. Save as `patches/series/0046-approximate-footnotes.patch`, append to
   `patches/webprint-paged-media-2.54.patch`, bump the **series count** in
   `patches/MANIFEST.txt` (45→46) and the "44-patch" strings in
   `engine/webkit-fork/UPSTREAM.md:88`, `webprint_status.md:116` (says
   "**44 patches**") and `:151` (says "44-patch"). The aggregate file count
   stays 50 when no files are added.
4. Verify:
   - incremental: `cp -a /tmp/wk-pre-004 /tmp/wk-check && cd /tmp/wk-check && git apply --check /tmp/0046-…`;
   - aggregate: fetch the tarball directly with
     `curl -fsSL -o /tmp/webkitgtk-2.54.1.tar.xz https://webkitgtk.org/releases/webkitgtk-2.54.1.tar.xz`
     (do **not** run `build.sh`, which starts a Docker build, or `rebase.sh`,
     which deletes the build tree); extract under `/tmp/pristine`, `cd /tmp/pristine/webkitgtk-2.54.1`,
     then `git apply --check engine/webkit-fork/patches/webprint-paged-media-2.54.patch`;
   - equivalence: apply `patches/series/*` to the pristine tree and
     `diff -qr` against the build tree.
   If the tarball cannot be obtained, record "aggregate check not run" in the
   report; continue only with the incremental check and mark the done criterion
   as partial.
5. Update plan 004 and the index.

**Verify**: incremental and aggregate checks exit 0 (or the aggregate is
recorded as not run); full suite `13/13`; `git status` shows no build-tree
files.

## Test plan & coverage

Layer: integration/render plus the `WEBPRINT_FOOTNOTE_DUMP` debug path.

- `call marker x matches CALLMARK` — unique call text; fails at HEAD.
- `measured lines match painted lines` — dump line count equals painted lines after clustering `yMin` values within 2 pt; compare line text too.
- `vertical footnote stays in block-end margin`.
- `note stays inside content box` — `yMax <= page_h - bottom_margin`.
- `body does not overlap note area` — same-page body max < note min.
- `page counts do not shrink after removing left pins`.
- `fallback flag resets between renders` — warm `WebKitSession`, two documents,
  dump flag; if reuse is not feasible, drop this case and say so.

Coverage bar: supported inline path, each fallback that has a reproducible
fixture, line-drop/shift, and the call x. Do not claim multi-column,
flipped, or non-convergence coverage without a fixture.

Falsifiability bar:

| Neuter this | Test must fail | Observed |
|---|---|---|
| restore `left:0` | `call marker x matches CALLMARK` | |
| painter uses `countLines()` instead of `fn.lines` | `measured lines match painted lines` | |
| remove line-drop truncation | `note stays inside content box` | |

## Code review

Reviewer should distrust:

- **The shared line model**: marker font, marker text, whitespace split and
  line spacing must match the painter exactly. The riskiest hunk is
  `measureFootnoteLines` plus the painter's use of `fn.lines`.
- **Static x**: only inline-level notes get the reference x; block-level notes
  must fall back. Author `left/right` insets are rejected.
- **Predicate timing**: capture `m_oneTilePerPage` after the slicing loop and
  before the solver; after the solver `m_pageRects.size()` is the slice count,
  not the tile count. Other booleans are independent of slicing.
- **Fallback restore**: non-convergence restores base slices, not last stable,
  or page count can drift.
- **What green tests miss**: rich notes (images/bold), RTL, block-level notes,
  and the GTK-vs-layout width mismatch on non-default margins.

## Done criteria

- [x] scoped footnotes suite passes, including CALLMARK x and containment.
- [x] vertical suite passes.
- [x] full suite prints `13/13 test modules passed`.
- [x] every falsifiability row with a reproducible fixture executed and captured.
- [x] incremental patch applies to the snapshot; aggregate check run or
      recorded as partial with the tarball limitation.
- [x] docs call the feature approximate and list limitations.
- [x] `git status` only in-scope + new patch.
- [ ] index updated.

## STOP conditions

- Removing `left/right` changes document width or page count (increase or decrease).
- The shared line model cannot match painter output for a custom
  `::footnote-marker` style/content.
- A block-level note or author inset cannot be detected reliably.
- The incremental patch cannot be verified.
- A step needs files outside Scope.

## Maintenance notes

- This is an approximation. If true GCPM is attempted, replace the solver and
  painter, not extend them.
- Keep one line model for reservation and paint; do not reintroduce
  `countLines()` in the painter.
- Unsupported shapes must use the margin fallback and be named in docs/tests.
- Patch count strings must track the series (currently 47).
