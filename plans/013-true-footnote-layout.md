# Plan 013: True GCPM footnote layout (XL track)

> **Executor instructions**: this is an XL track split into phases. Land **one
> phase per PR**; each phase must pass its own gate before the next starts.
> Do not start a phase without the operator's go-ahead for that phase.
>
> **Drift check**: `git diff --stat aab1ef6..HEAD -- Source/WebCore/page/PrintContext.cpp tests/render/test_footnotes.py`
> on the fork tree — expected empty at the start of P1.

## Status

- **Priority**: P1
- **Effort**: XL (track), each phase M–L
- **Risk**: HIGH — pagination solver and painter share one line model; a change
  that desynchronises them corrupts every page after the first bad note.
- **Depends on**: 008 (continuation), 013-P0 (this document)
- **Category**: feature
- **Planned at**: `077c9bb`, 2026-11-13
- **Authorization**: operator authorized the XL track on 2026-11-13. Each phase
  still needs its own go-ahead; P0/P1 are bounded, P4 is not (see STOP).
- **Review result**: not yet reviewed.
- **Execution result**: not started.

## Why this matters

Footnotes are the one paged-media feature still described as *approximate*: the
engine reserves a measured band and paints the same stored lines into it, then
falls back to bottom-margin painting (scaling or truncating) whenever the shape
is not the supported horizontal single-column case. That is defensible, but it
means a long note can silently lose words, a note cannot push body content to
the next page, and `footnote-policy: line|block` is accepted nowhere.

This track turns the reservation model into a real bottom-anchored note flow,
one bounded phase at a time, with every phase falsifiable by the existing
harness (`tests/render/test_footnotes.py` + `tests/mutation/`).

## Current state (verify before starting)

- `PrintContext::computePageRects` runs a call→page solver: for each page it
  measures `reserved[p]` and cuts the page at `pageLogicalHeight - reserved[p]`,
  iterating until `nextSlices.size()` and `reserved` are stable
  (`Source/WebCore/page/PrintContext.cpp:272-345`).
- `m_footnoteReflowFallback` defaults to `true` and is cleared only for the
  supported shape; `m_nonconverged` marks an exhausted solver.
- The painter (`WebPrintOperationGtk.cpp`) paints the stored lines; it must not
  re-wrap or re-truncate, or reservation and ink desynchronise.
- Continuation: a note longer than its band continues on later pages, up to four
  parts; the call stays on the first part.
- Fallback: scaled whole-note fit (≥ 8.5 mm bottom margin) or first-line fit plus
  truncation (< 8.5 mm). Both are documented in `webprint_status.md` §5.
- Known unsupported shapes: vertical/flipped writing, RTL call anchoring, tiled
  pages, multi-column, block-level notes, author `left`/`right` insets, rich note
  content (images/bold runs), clip-window line cuts.

Tests that already pin behaviour (do not weaken them):
`measured lines match painted lines`, `note stays inside content box`,
`long note continues on the next page`, `non-convergent spill falls back`,
`truncating a note does not skip later notes`, `footnotes do not affect
pagination and are stable`.

## Phases

### P0 — Feasibility and fixtures (S, no production change)

1. Write one fixture per limitation above, as a scratch module
   `tests/render/test_footnotes_gaps.py`, each marked `c.skip(..., "known
   limitation: ...")`. These are the acceptance targets for P1–P5.
2. Measure each fixture: does it hit the fallback (`m_footnoteReflowFallback`),
   truncate words, or silently scale? Record the page count and the note's word
   coverage (compare PDF text to the source note text — a missing word is a
   failure, not a skip).
3. Rank the limitations by user-visible harm: dropped words > moved content >
   wrong numbering > styling.

**Gate**: the module reproduces every listed limitation; the ranking is recorded
here. No source change, no patch.

### P1 — `footnote-policy: line | block` (M)

1. Parse and compute the property (it is currently not implemented; `auto` is the
   only path). `line` keeps the call's line and its note together; `block` keeps
   the note with the block that contains the call.
2. In the solver, add a preference to the cut point: when the call's line would
   be pushed to the next page, prefer cutting after the previous line (for
   `line`) or after the previous block (for `block`) instead of splitting the
   call from its note.
3. Paint unchanged: the same stored lines, no re-wrap.

**Verify**: `test_footnotes.py` gains `footnote-policy: line keeps call and note
together` and `... block ...`; both must fail when the new preference is removed
(add the mutation to `tests/mutation/mutations.json`).

**Falsifiability**:

| Neuter this | Test must fail | Observed |
|---|---|---|
| cut-point preference for `line` | line policy keeps call+note | (record) |
| block-boundary preference | block policy keeps note with block | (record) |

### P2 — Rich note content (L)

1. Let the note flow contain inline runs (bold/italic), inline images and
   positioned text instead of falling back. The painter already handles running
   subtrees; reuse that path for the note box.
2. Keep the height guard: a note taller than its reserved band still continues
   (P0 fixture) rather than overprinting the body.

**Verify**: `footnote keeps inline runs and images`; falsifiability row removes
the inline-run capture and must fail.

### P3 — Notes push body content (L)

1. Replace "measure a band, then cut" with page packing that treats the note
   area as part of the page's block size: a note that grows must move body
   content to the next page instead of truncating.
2. Remove the scale-to-fit fallback for shapes this phase supports; keep it for
   the remaining ones and log which path was taken.

**Verify**: `a long note pushes body text instead of truncating` (text of both
the note and the body must be complete), plus the existing
`non-convergent spill falls back` (must still hold for the unsupported shapes).

**Gate**: no page may lose words; if a shape still truncates, it must be on the
documented fallback list.

### P4 — Multi-column and tiled notes (XL, needs its own go-ahead)

1. Print currently forces one column (`RenderBlockFlow.cpp`) and clips wide
   content to one tile (`LocalFrameView.cpp`). Decide per shape: column-wise note
   areas, or an explicit "unsupported, falls back" contract that is *tested*.
2. This phase must not regress the single-column path — run the full footnote
   module before and after.

**STOP** if tiling requires re-architecting the print pass; in that case ship the
documented limitation plus a fixture that proves the fallback is safe.

### P5 — Numbering and markers (L)

1. `counter-reset: footnote` on an element, `::footnote-marker` styling, and
   per-document (not per-page) numbering by default.
2. RTL call anchoring is out of scope unless P4 lands first.

**Verify**: `footnote numbering resets per document`, `::footnote-marker style
applies`; falsifiability rows remove the reset handler and the marker style.

## Done criteria (per phase)

- [ ] Fixture from P0 flips from SKIP to PASS (or to a documented, tested
      fallback with the reason recorded).
- [ ] No page loses note words; `pdftotext` coverage equals the source note text.
- [ ] Existing footnote checks still pass, including `measured lines match
      painted lines` and `non-convergent spill falls back`.
- [ ] Mutation entry added and caught (or a C++ entry in
      `tests/mutation/cpp/README.md` with a recorded result).
- [ ] Patch appended to `patches/series/`, aggregate regenerated and verified
      against the pristine tarball.
- [ ] Full suite 17/17 with `WEBPRINT_STRICT_TESTS=1` in the rebuilt container.
- [ ] `webprint_status.md` §5 limitation text updated to match reality.

## STOP conditions

- Reservation and painted ink desynchronise in any fixture (the painter must
  never re-wrap): stop, revert, and re-derive the line model first.
- A phase changes pagination for documents without footnotes: that is a
  regression by definition.
- P4 needs changes outside the print pass.
- Any phase pushes the full suite over ~2× its current runtime (the perf module
  in `tests/render/test_perf.py` is the tripwire).

## Maintenance notes

- One line model, one owner: the solver measures, the painter draws. Any change
  that re-measures in the painter is a bug even if the output looks right.
- Fallbacks are part of the contract: every supported shape that still falls back
  needs a test asserting the fallback is safe (no words silently dropped).
