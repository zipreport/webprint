# Plan 001: True CSS GCPM footnotes

> **Status: SUPERSEDED — Route A selected.** This decision record is replaced by
> `plans/002-a1-inline-call-out-of-flow-body.md` (A1). A2 (pagination reflow and
> policies) and A3 (vertical/selectors/target-counter) will be planned after A1
> lands.

## Status

- **Priority**: P1
- **Effort**: L
- **Risk**: HIGH
- **Depends on**: operator decision (Route A vs Route B)
- **Category**: direction
- **Planned at**: commit `615562c`, 2026-10-31
- **Issue**: —
- **Premise verified**: n/a — blocked; the premise verifier rejected the
  incremental fix (see "Why this is blocked").

## Why this is blocked

The branch `feature/gcpm-footnotes` implements a **clip-window approximation**:
a hidden note box is measured, page clip rectangles are shortened, and notes are
painted in the freed band. Three independent verifier passes found that this
cannot be turned into true GCPM with localized fixes:

1. **The call marker cannot be recovered from the hidden box.** The parser
   pins the note with `left:0; right:0` (`CSSParser.cpp:2064-2082`), so its
   absolute x is the containing-block left. `RenderLayer::staticInlinePosition()`
   is the *line start*, not the inline reference point
   (`RenderBlockFlow.cpp:1340-1344,1433-1471`). The only correct source of the
   call position is an inline sentinel / generated `::footnote-call` box, which
   is the deferred out-of-flow model.
2. **Page slices can cut lines and violate forced breaks.** Layout runs once at
   the full page size (`LocalFrameView.cpp:6262-6298`); the solver only mutates
   clip rects (`PrintContext.cpp:247-328`). `break-before/after` and line boxes
   were computed for the old height. True reflow needs `RenderBlockFlow` /
   `FloatingObjects` / `LocalFrameView` page layout, not a clip snap.
3. **Measurement and paint are different engines.** Reservation uses the hidden
   box height; the painter re-derives lines with `countLines()`
   (`WebPrintOperationGtk.cpp:1049,1104`). `Footnote::height` is assigned but
   never read (`PrintContext.h:167`).
4. **Overflow policies cannot be implemented here.** `footnote-policy:
   auto|line` means moving a block or line; clip rectangles cannot move content.
5. **Supported shapes are silently skipped.** Vertical, flipped, tiled and
   multi-column documents bypass the solver (`PrintContext.cpp:252`) while notes
   still paint. `m_pageRects.size() == pageCount` is tautological because
   `pageCount()` returns `m_pageRects.size()` (`PrintContext.h:69`).

Shipping the current path would make a horizontal single-column invoice look
right while corrupting lines in other layouts. A plan that claims otherwise is
not executable.

## Current state

Repository `.`, branch
`feature/gcpm-footnotes`, HEAD `615562c`. The WebKit source under
`engine/webkit-fork/build/` is untracked (`.gitignore:20`); the tracked
deliverable is `engine/webkit-fork/patches/series/` (45 patches).

- `CSSParser.cpp:2064-2082` — `float: footnote` rewritten to synthetic
  `string-set: wpfootnote`, `position:absolute`, `visibility:hidden`,
  `left:0`, `right:0`.
- `PrintContext.cpp:247-328` — 4-pass slice solver; no re-layout, no
  non-convergence fallback.
- `PrintContext.cpp:1000-1025` — `callX` from absolute x (wrong for call site).
- `PrintContext.h:156-169` — `Footnote::height` assigned, never read.
- `WebPrintOperationGtk.cpp:1040-1165` — paints notes; `countLines()`, shrink to
  50%, can enter the footer margin.
- `tests/render/test_footnotes.py` — 9 checks; call test asserts y only; the
  reservation check compares page counts and a `counter(pages)` substring;
  `with_fn` is written twice (`:114-123`).
- `engine/webkit-fork/UPSTREAM.md:88` says "44-patch"; the series has 45.

## The decision

Route A was selected on 2026-10-31. The routes are kept below as rationale; A1 is
now `plans/002-a1-inline-call-out-of-flow-body.md`.

### Route A — implement true GCPM (correct, large)

Own footnote layout and print pagination in WebKit. Minimum shape:

1. **Inline call + out-of-flow body.** Remove the `CSSParser.cpp` rewrite; make
   `Float::Footnote` a real used-float value; insert an inline call sentinel via
   `RenderTreeUpdaterGeneratedContent`; move only the note body out of flow.
   Files: `CSSParser.cpp`, `RenderStyleConstants.h`, `StyleComputedStyle.cpp`,
   `RenderBox.cpp`, `RenderBlockFlow.cpp`, `FloatingObjects.cpp`,
   `RenderTreeUpdaterGeneratedContent.cpp`.
2. **Footnote area layout.** Lay the body out at page content width in a
   per-page footnote container; measure real height; support block/inline
   content (not `textContent()`).
3. **Pagination reflow.** Integrate the area with WebKit's print fragmentainer /
   page layout so breaks are computed after reservation, not by mutating clip
   rects. This is the blocker: it touches `RenderBlockFlow`, `LocalFrameView`,
   and `PrintContext`.
4. **Policies and continuation.** `footnote-policy: auto|line|block`,
   continuation onto the next page, overflow.
5. **Vertical/flipped and page-dependent outputs.** Solver along the block axis;
   `counter(pages)`, `target-counter()`, `:blank`, named pages recomputed after
   the final pagination.
6. **Contracts.** `engine/webkit_engine.py` / `target_counter.py` must verify
   that the post-injection page map still matches.

This is an XL effort and should itself be split into:
- **A1**: inline call + out-of-flow body + area layout (no pagination change).
- **A2**: pagination reflow and policies.
- **A3**: vertical, selectors, `target-counter`, WPT.

### Route B — keep the approximation, stop calling it true GCPM

Keep the clip-window solver for horizontal single-column documents, but:

- fix or explicitly document the call-marker regression (an inline sentinel is
  still the only correct fix);
- make the solver's supported-shape predicate real: store the uniform page count
  before slicing, exclude multi-column and RTL inline-flip, and expose a
  fallback flag reset in `begin()`;
- make the painter consume `Footnote::height` (not `countLines()`) and clamp to
  the content box;
- add failing-first tests for the boundary cut, call x, and containment;
- rename status/docs to "approximate footnotes"; keep overflow/vertical/
  `target-counter` out of scope.

This is an M effort but does **not** satisfy the original goal.

## Commands (for whichever route is chosen)

| Purpose | Command | Expected |
|---|---|---|
| Snapshot build tree | `rm -rf /tmp/wk-pre && cp -a engine/webkit-fork/build/webkitgtk-2.54.1 /tmp/wk-pre` | `/tmp/wk-pre/Source` exists |
| Rebuild | `CONTAINER="$(docker ps --format '{{.Names}}' \| grep '^webkit-dev' \| head -1)"; docker exec -w /build/build254 "$CONTAINER" ninja -j8` | exit 0 |
| Scoped tests | `./scripts/webprint-test.sh tests/render/test_footnotes.py` | `footnotes: N/N passed` |
| Full suite | `./scripts/webprint-test.sh` | `13/13 test modules passed` |
| Build-tree diff | `diff -qr /tmp/wk-pre engine/webkit-fork/build/webkitgtk-2.54.1` | only intended files |

## What the next plan must contain

Before dispatch, the chosen route needs a new plan with:

- exact in-scope files and STOP conditions for `RenderBlockFlow` /
  `FloatingObjects` / `LocalFrameView`;
- a failing-first test and mutation row for the call marker that does **not**
  rely on `staticInlinePosition()`;
- a real pagination test (line boxes, forced breaks, page membership), not a
  page-count comparison;
- explicit unsupported-shape handling (vertical, flipped, tiled, multicol, RTL);
- a patch-series regeneration step using the Step-0 snapshot, including files
  added/deleted and the combined `webprint-paged-media-2.54.patch` apply check;
- a premise-verifier pass recorded in Status.

## Done criteria for this decision record

- [ ] Operator has chosen Route A or Route B.
- [ ] A new executable plan exists for that route and passes review.
- [ ] No source changes are made under this blocked plan.

## STOP conditions

- Do not implement either route from this document.
- Do not claim the current branch is true GCPM.
- Do not fix the call marker with `staticInlinePosition()` alone; it returns the
  line start.
- Do not add `footnote-policy` or continuation to the clip-window solver.

## Maintenance notes

- The clip-window solver remains a documented approximation until Route A
  lands. Its tests must not claim "no overlap" for vertical, flipped, tiled or
  multi-column documents.
- `string-set: wpfootnote` must not be reintroduced as a public contract.
- Reconcile the "44-patch" strings in `engine/webkit-fork/UPSTREAM.md:88` and
  `webprint_status.md:116,151` when the next patch is added (series is 45).
