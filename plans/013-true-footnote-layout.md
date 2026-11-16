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

#### P0 results (2026-11-14)

Fixture module: `tests/render/test_footnotes_gaps.py` (11 cases, all
`known limitation:` skips, so strict mode stays green). Probe: render, read the
`WEBPRINT_FOOTNOTE_DUMP` records, compare note words against the PDF text, and
(count for rich content) scan the note band for colour pixels. The colour probe
is itself validated: the same red run paints 170 px in the body and **0 px** in
a note.

| Case | Observed | Limitation reproduced? |
|---|---|---|
| rich inline note content (`<b>`, `<i>`, colour) | reservation, all words present, `red_px=0` | **yes** — words survive, styling is dropped; **fixed in P2a (0058)** |
| image inside the note | reservation, words present, `red_px=0` | **yes** — the image is not painted |
| author left/right insets | bottom-margin fallback (no reservation) | **yes** — whole note leaves the strict path |
| RTL call anchoring | bottom-margin fallback | **yes** |
| block-level note body (`<p>`, `<ul>`) | reservation, all words present | no — fixture too weak |
| multi-column body | reservation (21 pt) | no — print forces one column, note unaffected |
| tiled wide content | reservation (21 pt) | no — needs a tile-crossing case |
| note > four continuation parts | reservation, 462 pt, 1 page | no — note fits one page here |
| sub-8.5 mm bottom margin | reservation, 190 pt | no — the note did not need the clip path |
| `footnote-policy: line` | reservation | no — the policy is parsed-away, call did not straddle |
| `counter-reset: footnote` | reservation, numbering not asserted | no — the case does not verify numbers |

**Ranking by user-visible harm** (evidence above):

1. **Silent styling/image loss in notes** — the document renders, words are all
   there, and the note looks wrong. Highest harm because nothing signals it.
2. **Placement fallbacks** (insets, RTL) — the note is still readable but leaves
   the reserved band and can overprint margin boxes.
3. **Semantics** (`footnote-policy`, numbering) — correct pagination/numbering
   matters for legal and academic documents.
4. **Layout shapes** (multi-column, tiled) — large work, narrow audience, and the
   fallback is currently safe (no words lost).

**Revised execution order** (phase numbers kept for traceability):

`P0` → `P2` (rich note content: styling + images, confirmed harm) →
`P2b` (placement: insets and RTL anchoring) → `P1` (`footnote-policy`) →
`P3` (notes push body) → `P5` (numbering) → `P4` (multi-column/tiled, own
go-ahead). Each phase starts by turning its P0 case into a real check.

### P1 — `footnote-policy: line | block` (M)

#### Status (2026-11-15): P1a landed (patch 0063), behaviour pending

The property now parses and reaches the note end to end: `footnote-policy:
auto|line|block` is a real CSS property (JSON entry + hand-written enum + rare-
data bitfield + `StyleKeyword+Mappings.h` value mapping, which is what makes
`getComputedStyle` serialisation work). The dump reports it
(`meta callN_policy`: 0/1/2) and `test_footnotes` asserts all three values plus
an invalid value falling back to `auto`.

Measured (see below): `line` and `block` are **indistinguishable from `auto`**
in this solver, so no cut-point hook is shipped — an unproven hook that never
fires is worse than none.

Why: the reservation never splits a note that fits, and when the note does not
fit under its call the slice shrinks and the call already lands on the next
page. Across 16 fixtures (note lengths 15/25/40/70 words × body 10/14/18/22
paragraphs) the call's page and the page count were identical for `auto` and
`line`. A first cut-point implementation was written and then removed on that
evidence (it changed `reserved[]` by the same amount the split already did).

`line`/`block` therefore become meaningful only when a note may be broken
across a page boundary *while still fitting under the call* — i.e. after P3
gives the solver an explicit requested cut. Until then the property is accepted,
stored and reported, and behaves as `auto`.

**Third measurement (2026-11-16).** Tried the cut again now that calls are real
content (0064): with 500/900/1400-word notes the note fills the whole reserved
band (463 px) and still starts on the call's page, so `line` has nothing to
forbid — every note fits the band or is scaled, and the call never separates.
The hook was removed for the third time. Conclusion, now measured three ways:
`line`/`block` are **conservative no-ops** in this model; making them distinct
requires a different footnote model (P3 flow), not a solver cut.

**Contract pinned (0067, tests only).** `line` and `block` are now checked to
keep the note with its call and to lose no words on a 500-word note
(`footnote-policy: line|block keeps the note with its call`, both pass with
`note499` present). That is the conservative guarantee this solver can make.

**Second measurement (2026-11-16).** Re-tested with a mid-page call and notes of
280/340/500 words in a 630 px page: 280 and 340 fit (one page, no split, no
difference); 500 makes the note 780 px — taller than a page — so it splits for
*both* policies and moving the call cannot help. The requested-cut hook was
re-added, measured again, and removed again: there is no fixture in this solver
where it can change the outcome. Making `line` observable requires `auto` to
start splitting notes that would fit later, which is a policy change to `auto`
itself, not a gate on the existing splitter.

#### Feasibility (2026-11-15): plumbing is larger than it looks

Attempted the smallest version (a `CSSProperties.json` entry alone) and it
does **not** compile: the style system's enum storage expects hand-written
plumbing that the generator does not derive from the JSON. All five pieces are
now in patch 0063; the list below is what it took.

Two concrete failures, in order:

1. `StyleComputedStyleProperties.h: 'FootnotePolicy' does not name a type` — the
   enum must be forward-declared in `style/computed/StyleComputedStyleBase.h`
   and defined in `rendering/style/RenderStyleConstants.h`, exactly like
   `BreakInside`.
2. After adding both: `'NonInheritedRareData' has no member named
   'footnotePolicy'` and `invalid use of incomplete type
   'Style::ValueRepresentation<FootnotePolicy>'` — the rare-data field and the
   value representation are hand-written too.

So P1 needs, in this tree: JSON entry + forward declaration + enum definition +
rare-data member with its initial value + `ValueRepresentation` specialization +
CSSOM serialisation, and only then the solver cut-point preference. That is its
own slice (and a rebase-sensitive one: these are the generated/handwritten
boundary files the series already touches).

Kept out of the tree deliberately: a parsed-but-inert `footnote-policy` would be
worse than none, because an author could rely on it while nothing paginates
differently. The attempt was reverted and the tree rebuilt green.

Order for the slice: land the plumbing with a CSSOM-parse test (`auto` behaves
exactly as today), then `line` (move the call's line to the next page when the
note cannot stay), then `block`, each with its own falsifiability row.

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

Status: **P2 complete 2026-11-14** (P2a styled runs 0058, P2c images 0060).

1. [done] Capture the note's inline runs with `collectRunningTextRuns` and wrap
   them into styled lines (`Footnote::runs`, `Footnote::lines` is now a list of
   run vectors). The reservation solver and the painter consume the same line
   model, so wrapping never disagrees with the ink.
2. [done] Paint per run: bold/italic/colour survive, with the marker run keeping
   `::footnote-marker` styling. Words were always preserved; the styling was the
   silent loss.
3. [done, P2c] Inline images inside a note: an image is an atom in the wrap,
   scaled to the line box (`lineSpacing`) at wrap time so the reservation and
   the painted height agree, and drawn on the baseline by the painter.

**Verify**: `note keeps inline colour` (red run in the note band > 20 px at
144 dpi, with a plain-note control asserting 0), `note keeps inline text`.
Falsifiability: removing the `collectRunningTextRuns` call reverts the note to
`textContent()` and the colour check fails (red_px=0).

### P2b — Placement: author insets and RTL anchoring (M)

Status: **complete 2026-11-15** — insets (0059) and RTL call anchoring (0061).

Split out of P2 because P0 measured it as a separate failure: the note is not
mis-painted, it leaves the reserved band entirely.

Insets: the support predicate used to reject any non-zero margin, so a note with
`margin-left`/`margin-right` dropped to the bottom-margin fallback. The note now
records `insetLeft`/`insetRight`, wraps at `contentWidth - insets`, and offsets
the painted line start; a 20 mm inset shifts the note from 19.8 mm to 41.1 mm and
keeps it in the reserved band.

RTL call anchoring: `WritingMode::isInlineFlipped()` is true for
`direction: rtl`. The note still falls back to the bottom margin (the predicate
is unchanged), but the **call marker** now anchors at the note box's
inline-start edge: left edge for LTR, right edge for RTL (`callWidth` +
`callRtl`, drawn with `Anchor::Right`). Both directions are asserted to the
measured box within 4 mm (`LTR call marker anchors at the note box left edge`,
`RTL call marker anchors at the note box right edge`), against call geometry
exposed in the test-only footnote dump.

Still open (documented, not implemented):

- **RTL note body order.** The note's own text is painted in logical order
  left-to-right; Arabic/Hebrew note text is therefore visually reversed. Fixing
  it needs bidi level resolution in the note wrap/painter — an XL-sized slice,
  not a predicate change.
- **Call advance is not reserved (measured 2026-11-15).** The note element is
  taken out of flow by the parser (`position:absolute; visibility:hidden`), so
  the `::footnote-call` advance never enters layout. Proof: the body text extent
  is byte-identical with and without a note (17.3–38.2 mm for `AAAAnoteBBBB`
  with a `MARK` call vs `AAAABBBB` alone), so the painted marker necessarily
  sits on top of the text that follows the call. Recorded as a gap fixture.

  **Prerequisite (measured, 2026-11-15): real call generation.** The obvious
  patch — keep the element in flow at `font-size: 0` — does **not** reserve
  anything: with no author `::footnote-call` rule the pseudo inherits the zero
  size, so its advance is still 0. Reserving the call requires the fork to
  *generate* the call as inline content at a real size, which is a feature, not
  a transform tweak.

  Two viable designs, both feature-sized:

  1. **Synthesised rule (preferred).** When `float: footnote` is parsed, emit a
     default `::footnote-call { content: counter(footnote); font-size: .6em;
     vertical-align: super }` rule, then keep the note element in flow with
     `font-size: 0` for the body. The call becomes real layout content, so its
     advance is reserved and the painter stops drawing it. Needs a counter for
     `footnote` and rule synthesis from the declaration parser.
  2. **DOM replacement before layout.** Capture the note text, replace the
     element's children with the call marker and a real size, then re-layout.
     Simpler in CSS terms but invasive: it mutates the document tree before
     print layout and must be undone afterwards.

  Either way pagination shifts by the call width, so exact-count footnote tests
  change and the slice needs its own plan gate. It is also what a true
  `footnote-policy` and true call placement need, so it belongs with P3 rather
  than being a drive-by patch. Tracked as `plans/014-real-footnote-calls.md`.
- **Vertical/RTL combinations** are untested; vertical notes are a separate
  supported path with their own tests.

#### RTL body order — design (2026-11-15)

The note runs carry a font and colour but no direction, and the wrapper emits
runs in logical order, so Arabic/Hebrew note text paints left-to-right. Doing it
properly:

1. Capture the bidi level per run (`TextRun`/`InlineIterator` already computes
   levels in the layout tree; the collector would store the level, not re-derive
   it).
2. At line build, order runs by level (or emit the line as a single bidi-aware
   text run and let `TextRun`/`BidiRun` handle reordering) and set `TextRun`'s
   direction; widths must use the same shaping as the painter or the
   reservation drifts.
3. Keep the call anchoring done in 0061 (it is direction-correct already).
4. Fixtures: Arabic and Hebrew notes, mixed-direction notes (Latin word inside
   Arabic), and a numeric marker inside RTL text. The existing gap case is the
   acceptance target.

Risk: this touches the shared line model, so it lands after P1/P3 settle the
line representation; doing it first would force a second rewrite of the wrap.

**Spike (2026-11-16): the primitives exist.** `TextRun` already carries a
`TextDirection` and `FontCascade` shapes by it, so direction-aware painting needs
no new text machinery. What is missing is the data and the ordering:

1. `RunningTextRun` has no direction field; add one and set it from the style's
   writing mode (`isInlineFlipped()`), per run.
2. The wrap emits runs in logical order; an RTL note must place them
   right-to-left and align lines to the note area's inline-end edge (the right
   edge for horizontal RTL), mirroring the body's alignment.
3. Mixed-direction notes (a Latin word inside Arabic) need bidi levels, not a
   single per-run flag — that is the part that makes this L rather than S.
   ICU's bidi is already a WebKit dependency, so the work is in the wrap/paint
   model, not in adding a library.

Bounded first slice: pure-RTL notes only (every run shares the note's direction),
with the mixed case kept as a gap fixture. That delivers correct Arabic/Hebrew
notes without pretending to solve full bidi.

**Status (2026-11-16): RTL note bodies landed (0065 painting, 0066 path).**

0065 gave runs a direction and made the painter start at the note area's
inline-end edge. Measurement then showed the correction this entry needed: those
notes were still on the **bottom-margin fallback** (`reserved = 0`), because
`writingMode.isInlineFlipped()` still disqualified the reservation path. 0066
removes that disqualifier, so RTL notes reserve their band (22 pt) and no longer
overprint body content.

0066 also segments a text node by script, so each run carries the direction of
its own characters. Before that, a Latin word inside an Arabic note was one run
marked RTL and was drawn reversed (`droWdexiM`); now `MixedWord` extracts
correctly. The mixed-direction fixture flipped from a skip (word lost) to a
check (words kept, `reserved = 21 pt`).

Still approximate: **ordering** of runs inside a mixed line. Runs are placed in
logical order from the right edge, so a Latin word inside Arabic keeps correct
glyphs and position-by-logical-index, not true bidi visual order. That needs
levels, and is the only remaining RTL gap.

1. Author `left`/`right` insets on the note shrink the note box without
   disqualifying the reservation path.
2. RTL call anchoring: the call marker sits on the inline-end side of the call,
   and the note's inline direction follows the note element, not the page.
3. Keep the fallback for shapes that still cannot be supported, and assert it is
   safe (no word loss).

**Verify**: `footnote honours author insets`, `RTL call anchors at the inline
end`; both must fail when the placement handling is removed.

### P3 — Notes push body content (L)

#### Status (2026-11-15): verified for supported shapes

Measured: a note **does** push body content on the supported path — the same
twelve-paragraph document ends on page 1 without a note and spills to page 2
when a 30-word note reserves space at the top. That is now pinned by
`a note pushes body content to the next page` in `test_footnotes.py`.

What remains is the *unsupported* side: shapes that take the fallback
(vertical/flipped, tiled, multi-column, insets beyond the supported set) still
scale or truncate instead of moving content, and the call marker stays at the
note's original inline box (so it can overlap adjacent text — see P2b).

#### Feasibility (2026-11-15)

The solver reserves a band per page and cuts the flow at
`pageLogicalHeight - reserved`. For supported shapes that is enough to move
body content (measured above). It is not enough to honour
`footnote-policy: line|block` distinctly (measured under P1a: both are
equivalent to `auto` because a fitting note is never split), nor to place the
call at its true position.

True flow needs the solver to treat the note area as part of the page's block
size during packing: when a note grows, the cut moves up by the note's height,
and the call's line or block moves with it (this is also where
`footnote-policy` becomes meaningful). Concretely:

1. Give `allocateFootnoteParts` a "requested cut" per page instead of only
   `reserved[]`, so the outer loop can shrink a page by the note height.
2. Keep one line model: the painter must still draw exactly the measured lines.
3. Delete the scale-to-fit path only for shapes the new packing covers; keep the
   fallback (and its tests) for the rest.

Risk: the loop is a fixed-point solver with a 4-pass bound; changing the cut
input can oscillate. The existing `non-convergent spill falls back` test is the
guard. Do not start P3 before P1's plumbing exists, or the policy hooks will be
rewritten twice.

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

#### Status (2026-11-16): tested contract, not a rewrite

Print forces one column (`RenderBlockFlow.cpp`) and wide content is clipped to
one tile (`LocalFrameView.cpp`). Measurement says a multi-column *body* and a
tiled document both keep the note's words in the reserved band (21 pt reserved,
no missing words), so the user-visible gap is narrower than the limitation text
claimed. Both fixtures are now **checks** pinning that contract
(`note keeps its words in the reserved band`), not skips.

What remains unsupported is a note *inside* a multi-column note area (column-wise
note distribution) — no fixture we can build today exercises it, because print
collapses the body to one column. A real implementation would have to revisit the
print multicol normalisation, so it is deferred until a document shape demands it.

1. Print currently forces one column (`RenderBlockFlow.cpp`) and clips wide
   content to one tile (`LocalFrameView.cpp`). Decide per shape: column-wise note
   areas, or an explicit "unsupported, falls back" contract that is *tested*.
2. This phase must not regress the single-column path — run the full footnote
   module before and after.

**STOP** if tiling requires re-architecting the print pass; in that case ship the
documented limitation plus a fixture that proves the fallback is safe.

### P5 — Numbering and markers (L)

Status: **landed 2026-11-15 (patch 0062)** — `counter-reset: footnote [N]` is
honoured in document order (default reset 0, so the next note is 1; `5` makes it
6), and `::footnote-marker` colour reaches the painted marker. `counter-increment`
needs no author rule (the note is the increment). Marker *content* still comes
from `::footnote-marker`/default `N. `; RTL marker order is part of the open bidi
slice.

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
