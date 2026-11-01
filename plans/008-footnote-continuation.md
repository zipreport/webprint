# Plan 008: Footnote continuation across pages (auto policy)

> **Executor instructions**: Follow the steps in order. Run every verification
> and confirm the expected result before moving on. If a STOP condition occurs,
> stop and report. This plan builds on `feature/gcpm-footnotes` at `4c7c0a3`
> (series 0049) and implements GCPM `footnote-policy: auto` continuation inside
> the existing line-model approximation. It does **not** port the footnote
> subtree into layout; that remains a separate, operator-authorized XL plan.
>
> **Drift check (run first)**: `git diff --stat 4c7c0a3..HEAD -- tests/render/test_footnotes.py engine/webkit-fork/patches` — expected empty. The WebKit build tree is untracked; read the Current state excerpts against the live files anyway.

## Status

- **Priority**: P1
- **Effort**: L
- **Risk**: HIGH
- **Depends on**: 007 (series 0049, commit `4c7c0a3`)
- **Category**: feature
- **Planned at**: commit `4c7c0a3`, 2026-11-01
- **Issue**: —
- **Premise verified**: yes (Step 0, 2026-11-01) — qualified. The truncation
  and spec semantics are verified from the tree and `css-gcpm-3 §2.8`. The
  spill fixed point converges when the call page stays stable; a call pushed
  across a page boundary is the existing non-convergence case and routes to
  the fallback. Step 2 must add an explicit continuation-page budget.
- **Step 0 result**: PASS (2026-11-01, simulation with dumped real solver
  inputs; scratch instrumentation reverted). Long note: 38 lines → 23 + 15
  across two pages, stable in 2 passes. Two notes: 1 line + 22 + 16, stable in
  2 passes. Both repeat-match. The body-push fixture is already
  `meta nonconverged` at HEAD, so continuation must be disabled there and the
  existing fallback kept. The slice loop stops at the body ink end, so a
  carried part with no body page is lost unless Step 2 budgets continuation
  pages explicitly. Scoped 31/31 after revert.
- **Review result**: not yet reviewed.
- **Execution result**: COMPLETE (2026-11-01). Continuation parts, a five-part
  per-note cap, continuation-page reservation, and the boundary-call fallback
  are implemented. The dispatcher keeps the canonical line model for the dump
  and returns per-page parts to the painter; continuation parts carry no call
  geometry and are skipped by the call loop. Scoped footnotes 34/34; full suite
  13/13; patch 0050 applies incrementally and in the aggregate, and the
  aggregate reproduces the build tree. Three existing checks that encoded
  truncation were updated to continuation semantics. Committed in `2bd29db`
  (code/tests/patch) and `cac3fbf` (docs); not merged.

## Why this matters

The current model measures one line list per footnote and truncates the list to
the reserved band (`PrintContext.cpp:1296-1320`). A note longer than the band
loses its tail; the painter then enforces the same cut at `footerTop`. GCPM
`footnote-policy: auto` explicitly allows a footnote body to be placed on a
later page than its call, as long as it is never placed earlier. Implementing
that split closes the largest remaining content-loss gap for the supported
horizontal single-column shape **without** the render-tree/parser port that
plans 001 and 003 showed to be XL.

This plan is Route B+ (line-model continuation), not true GCPM. It keeps the
parser rewrite, the hidden note box, and the clip-window solver. True subtree
layout, a real inline call box, `footnote-policy: line|block`, vertical/RTL,
multi-column, `footnote-display`, and `@footnote` styling stay out of scope.

Step 0 also narrows the benefit: continuation works only when the call page
stays stable after reservation. A call that the reservation pushes across a
page boundary is the existing call-page non-convergence case; it must keep the
current fallback/truncation rather than oscillate. That is a deliberate limit,
not a solved case.

## Current state

Repository `.`, branch
`feature/gcpm-footnotes`, HEAD `4c7c0a3`. WebKit source is untracked under
`engine/webkit-fork/build/`; tracked deliverables are the patch series.

- `PrintContext.h:156-178` — `Footnote`: one `lines` vector, `reservedHeight`,
  `dropped`; `number` identifies the note but there is no part/continuation
  identity.
- `PrintContext.cpp:1173-1244` — `collectFootnoteData()`: one entry per note,
  page 0 placeholder; `reservedHeight` is the full measured height.
- `PrintContext.cpp:1252-1295` — `computeFootnotes()`: assigns exactly one page
  per note from `callY`, makes `callX/callY` page-local.
- `PrintContext.cpp:1296-1320` — cumulative truncation: `remainingByPage`
  shrinks each note's `lines` to the band, sets `dropped` when no line fits.
- `PrintContext.cpp:290-370` — 4-pass slice solver; on non-convergence it
  publishes bounded uniform slices and sets `m_nonconverged`.
- `WebPrintOperationGtk.cpp:1111-1170` — painter draws the stored lines and
  truncates at `footerTop`; `:1188-1207` draws one call marker per footnote
  that still has lines.
- `CSSParser.cpp:2064-2082` — `float: footnote` rewrite to `string-set`,
  `position:absolute`, `visibility:hidden` (out of scope; plan 009).
- No `footnote-policy` parser exists (`grep -r footnote-policy Source/WebCore`
  is empty). `auto` is therefore the only behavior this plan needs.
- `tests/render/test_footnotes.py` — 31 checks; the `two notes share the
  reserved band` and `fallback ... truncates` checks pin today's truncation.
- Series is 49 patches; 0049 is latest; aggregate touches 50 unique files.

## Commands you will need

| Purpose | Command | Expected |
|---|---|---|
| Snapshot | `rm -rf /tmp/wk-pre-008 && cp -a engine/webkit-fork/build/webkitgtk-2.54.1 /tmp/wk-pre-008` | `/tmp/wk-pre-008/Source` exists |
| Rebuild | `CONTAINER="$(docker ps -a --format '{{.Names}}' \| grep '^webkit-dev' \| head -1)"; docker start "$CONTAINER" >/dev/null; docker exec -w /build/build254 "$CONTAINER" ninja -j8` | exit 0 |
| Scoped | `./scripts/webprint-test.sh tests/render/test_footnotes.py` | all checks pass |
| Full | `./scripts/webprint-test.sh` | `13/13 test modules passed` |
| Incremental patch | `rm -rf /tmp/wk-check && cp -a /tmp/wk-pre-008 /tmp/wk-check && cd /tmp/wk-check && git apply --check /tmp/0050.patch` | exit 0 |
| Aggregate patch | extract `/tmp/webkitgtk-2.54.1.tar.xz`, `patch -p1 <` the aggregate in a scratch tree | exit 0 |

## Scope

**In scope**:

- `.../Source/WebCore/page/PrintContext.cpp` / `.h`
- `.../Source/WebKit/WebProcess/WebPage/gtk/WebPrintOperationGtk.cpp`
- `tests/render/test_footnotes.py`
- `engine/webkit-fork/patches/series/0050-*.patch`,
  `patches/MANIFEST.txt`, `patches/webprint-paged-media-2.54.patch`,
  `engine/webkit-fork/UPSTREAM.md`
- `plans/`, `footnote_plan.md`, `webprint_status.md`, `README.md`

**Out of scope**:

- Removing the `CSSParser.cpp` rewrite; `Float::Footnote` model;
  `RenderObject`/`LayoutBox` state; real inline call box.
- `footnote-policy: line|block` (they require forced breaks/re-layout).
- `footnote-display`, `@footnote` styling, `max-height`.
- Vertical/flipped, RTL anchoring, multi-column, tiled, rich note content.
- `content: element()` reflow and the upstream WPT submission.

## Steps

### Step 0: Snapshot, reproduce, and gate the fixed point

1. Snapshot and build at `4c7c0a3`.
2. Add a failing fixture first: A5, 20 mm margin, one note long enough to need
   roughly two footnote bands (e.g. 120 words). Render at HEAD and record that
   the tail word is absent from `pdftotext` and the note ends at `footerTop`.
3. Spike the allocation: with a scratch change (not committed), build a
   per-page band allocator that splits `fn.lines` at line boundaries and spills
   the remainder to the next page, then feeds the spilled height back into
   `footnoteEntries` as an explicit page reservation. Run the fixture plus a
   two-note and a body-push fixture for 4 passes.
4. **STOP** if the spill assignment oscillates across passes, requires moving
   body content/re-layout, or cannot be bounded by a constant cap. Record the
   observed pass heights in the plan before proceeding.

**Verify**: tail absent at HEAD; the spike converges deterministically for all
three fixtures (same page counts and same line split on a repeat run).

### Step 1: Extend the footnote model with parts

1. Add continuation identity to `Footnote`: `part` (0 = first), `continued`,
   and `firstLine`/`lineCount` (or an equivalent line-range slice). Keep
   `number` stable across parts and keep `callX/callY/call` only on part 0.
2. Make `footnotesForPage()` return the parts assigned to that page in document
   order, with the concatenation of `lines` across parts exactly equal to the
   original model.
3. Preserve `dropped`: a part is dropped only when not even one line fits and
   no later page can take it.

**Verify**: a unit-style dump/assert shows part 0 + part 1 line ranges partition
the original list; `number` is identical.

### Step 2: Spill in the solver

1. Build per-page note groups from `callY` as today.
2. For each page in order, allocate `pageLogicalHeight - minimumPageHeight`
   to that page's first parts and incoming continuations in document order.
   Split at line boundaries; carry leftover lines to the next page as a
   continuation part. A line that cannot fit on an empty page falls back to the
   current truncation/`dropped` behavior and logs it.
3. Feed every part's height into the next solver pass with an explicit target
   page (not a `callY` membership test), so continuation reservation really
   shortens the destination page. Keep the existing bounded pass loop.
4. **Budget continuation pages beyond `solverContentEnd`.** The current slice
   loop stops at the body ink end; Step 0 showed a carried part with no body
   page is silently lost. Extend the slice list with an explicit,
   constant-capped continuation-page budget and include those pages in the
   fixed point.
5. On non-convergence, disable continuation for the fallback path: keep the
   bounded slices, set `m_nonconverged`, and let the painter use the existing
   bottom-margin fallback. A boundary call that oscillates is this case, not a
   continuation candidate. Continuation must never place a note part before
   its call.
6. Cap total continuation pages (constant, e.g. 4) so a pathological note
   cannot grow the document without bound; on cap, truncate and log.

**Verify**: the Step 0 fixtures stay stable; the call's page is `<=` every
part's page; the destination page's content is pushed, not overlapped.

### Step 3: Painter

1. Draw each part's lines in its page's band with the existing scale/truncation
   rules; only part 0 draws the call marker and the separator belongs to the
   page that has notes.
2. A `continued` part must not draw a call marker (the call already exists on
   the first part's page).
3. Keep the unsupported-shape and non-converged paths unchanged: no
   continuation, bottom-margin fallback, no duplicated calls.

**Verify**: the call marker appears exactly once for a continued note; the
continuation pages show the remaining words; no page paints a call for a part
with `continued = true`.

### Step 4: Document the policy and limits

1. `footnote_plan.md` / `webprint_status.md`: `auto` continues a body across
   pages; `line|block` are not parsed and remain unsupported; a note longer
   than the cap is truncated with a logged warning; non-convergence disables
   continuation.
2. State the fixed-point cap and the single-line-fit fallback so the limits are
   testable, not folklore.

**Verify**: docs contain the `auto`-only statement, the cap, and the
non-convergence behavior; no claim of true GCPM or `line|block` support.

### Step 5: Tests, series 0050, and full suite

1. Add the tests in "Test plan & coverage" and run them against the mutation
   rows; record each failure.
2. Emit `/tmp/0050.patch` with GNU `diff -u --label a/... --label b/...` (three
   source files), save as
   `engine/webkit-fork/patches/series/0050-footnote-continuation.patch`, append
   to the aggregate, bump series 49→50 in `patches/MANIFEST.txt` (aggregate
   unique files stay 50).
3. Incremental apply check; aggregate apply against a pristine 2.54.1 tarball;
   full-tree diff (excluding `__pycache__` and the broken `Cargo.toml` symlink).
4. Update plan statuses, `plans/README.md`, and the 49→50 strings.

**Verify**: apply checks exit 0; full suite `13/13`; `git status` only
in-scope plus the new patch.

## Test plan & coverage

- `long note continues on the next page` — tail word present; part 1 on page 1,
  part 2 on page 2; no blank page.
- `continuation reserves space on the next page` — body content on page 2 is
  pushed, not overlapped; the last body word survives.
- `continuation keeps the call on the first part` — the continuation page has
  no standalone call token or note marker.
- `two notes continue in document order` — the first note's parts precede the
  second note's; numbering unchanged.
- `note stays inside content box` — the five-part cap truncates the tail and
  every painted part stays inside its page's content box.
- `non-convergent spill falls back` — `meta nonconverged` set, one page, body
  and note words kept by the fallback, no duplicate call.
- Three existing checks that encoded truncation were updated to continuation
  semantics (`note stays inside content box`, `zero-line note has no call
  marker`, `two notes ...`); the rest are unchanged. Suite 34/34.

Falsifiability bar:

| Neuter this | Test must fail | Observed |
|---|---|---|
| spill (keep truncating at the band) | `long note continues on the next page` | FAIL: `pages=1 tail=False` |
| continuation call suppression | `long note continues on the next page` | FAIL: `call_on_cont=True` |
| continuation reservation feedback | `continuation reserves space on the next page` | FAIL: `tail=False note2=0` |
| continuation-page cap | `note stays inside content box` | FAIL: `pages=7 tail=True` |
| non-convergence disable | `non-convergent spill falls back` | FAIL: `start=False tail=False` |

The call-suppression row was reproduced by giving a continuation part page
geometry and dropping the `fn.continued` guard; the guard alone is masked by
the zeroed call geometry, so both are kept.

## Code review

- **Fixed point**: the spill height changes the destination slice, which can
  move the call and the spill again. The pass loop must be bounded and
  deterministic; record the pass count.
- **Reservation accounting**: a part's height is reserved on exactly its target
  page; no double count with the first part.
- **Ordering**: parts are document order; a part is never before its call.
- **Numbering/counter**: `counter(footnote)` uses the original `number`, not
  the part index.
- **Painter**: continuation must not draw a call; the separator is per page.
  Two guards exist: `continued` is checked in the call loop, and continuation
  parts have zeroed call geometry. Keep both; either alone is easy to remove
  without a visible failure until the other changes.
- **Fallbacks**: unsupported shapes and non-convergence keep today's behavior
  and must not gain continuation.
- **Test shape**: assert text presence/order and page membership, not exact
  line counts; keep the 8.5 mm/8.4 mm tests.

## Done criteria

- [x] Step 0 passed: stable-call fixtures converge in 2 passes; boundary calls
      are classified as the existing non-convergence fallback.
- [x] Continuation pages are budgeted beyond the body ink end and capped.
- [x] A long note keeps every word, split across pages at line boundaries.
- [x] Continuation reserves space on the destination page; no overlap.
- [x] Call marker appears once; no call on continuation parts.
- [x] Multi-note order and numbering unchanged.
- [x] Page-long note is capped and truncated deterministically.
- [x] Non-convergence disables continuation and keeps the fallback.
- [x] All falsifiability rows reproduced.
- [x] Patch 0050 applies incrementally and in the aggregate.
- [x] Full suite `13/13`.
- [x] docs/plan statuses updated; `git status` in scope.

## STOP conditions

- A spill oscillation cannot be classified as the existing call-page
  non-convergence and routed to the fallback.
- Continuation pages beyond the body ink end cannot be budgeted without an
  unbounded page count.
- Continuation requires moving body content or re-layout (that is plan 009,
  Route A, and needs operator authorization).
- A note part can land before its call.
- A page-long note cannot be capped without hanging or blank pages.
- A step needs files outside Scope.

## Maintenance notes

- `auto` is the only implemented policy; do not claim `line|block`.
- Continuation parts must never draw a call marker; both the `continued` guard
  and the zeroed call geometry are load-bearing.
- Non-convergence and unsupported shapes disable continuation.
- Keep the five-part per-note cap and the single-line-fit fallback documented
  and tested; do not let a pathological note grow the document without bound.
- Series count must track 50; aggregate unique files stay 50.
