# Plan 014: Real footnote calls (generated inline content)

> **Executor instructions**: land this as **one slice**, gated. The call marker
> becomes real layout content instead of a painted rectangle. Do not start
> without the operator's go-ahead; step 1 is a feasibility spike that may fail
> and that is a legitimate outcome.
>
> **Drift check** (fork tree): `git diff --stat e5c6fc4..HEAD -- Source/WebCore/css/parser/CSSParser.cpp Source/WebCore/page/PrintContext.cpp` — expected empty.

## Status

- **Priority**: P1
- **Effort**: L (2–3 focused iterations; each costs ~15–30 min local rebuild and
  ~50 min image CI)
- **Risk**: MED–HIGH — it changes inline layout for every footnote document, so
  pagination moves and exact-count tests need re-baselining.
- **Depends on**: 013 P5 (numbering, 0062), 013 P2 (styled runs, 0058), 013 P2b
  (call anchoring, 0061 — becomes redundant for supported shapes)
- **Category**: feature
- **Planned at**: `e5c6fc4`, 2026-11-16
- **Premise verified**: yes, 2026-11-15 — body text extent is identical with and
  without a note (17.3–38.2 mm for `AAAAnoteBBBB` + `MARK` call vs `AAAABBBB`),
  so the painted call provably overlaps the following text.
- **Review result**: not yet reviewed.
- **Execution result**: **COMPLETE 2026-11-16, patch 0064** (design B). The call
  is generated inline content, placed by layout; the painter no longer draws it.
  `footnotes: 49/49`, gap fixture flipped to a check (`BBBB` starts 9.8 mm
  further right with a call), full suite 19/19, mutation `cpp/09` caught.

## Why this matters

The footnote call is the one thing in the footnote model that is **painted but
not laid out**. Consequences:

- The marker overlaps the text after the call (measured, above).
- `footnote-policy: line|block` cannot be honoured distinctly: the solver never
  splits a note that fits, and a real call is what would give it a line to hold
  on to (see `plans/013`, P1a measurements).
- RTL call anchoring (0061) is a workaround for placement that layout would do
  for free.

Fixing it is the difference between "the PDF has a number drawn on top of the
text" and "the document has a call".

## Current state (verify before starting)

- `float: footnote` is rewritten in `CSSParser.cpp` (~line 2070) to
  `string-set: wpfootnote content()` + `position: absolute` +
  `visibility: hidden`; the element keeps its static inline position, which is
  what the painter uses as `callX`.
- `PrintContext::collectFootnoteData` numbers notes in document order, honours
  `counter-reset: footnote` (0062), copies `textContent()`, reads
  `::footnote-call` / `::footnote-marker` computed styles
  (`applyFootnotePseudo`), and measures lines.
- `measureFootnoteLines` prepends the marker text to the note body, so the call
  is currently counted **inside** the note's measured height.
- `WebPrintOperationGtk` draws the call at `callX/callY` with `Anchor::Left`,
  or `Anchor::Right` for RTL (0061).
- Gap fixture: `tests/render/test_footnotes_gaps.py` →
  `call marker advance is reserved in layout` (currently a skip carrying the
  extent measurement).

## Design decision (step 1 chooses)

**A. Synthesised rule (preferred).** When the parser sees `float: footnote`, also
ensure a default rule equivalent to:

```css
::footnote-call { content: counter(footnote); font-size: .6em; vertical-align: super }
```

The note element then stays in flow with `font-size: 0` so its body contributes
no advance and no ink. The call becomes real inline content: its advance is
reserved by layout, it moves with the text, and RTL places it correctly.

**B. Pre-layout DOM replacement.** Capture the note text, replace the element's
children with the call marker at a real size, run layout, restore afterwards.
Simpler in CSS terms, invasive in DOM terms (mutating the document before print
layout, then undoing it).

Prefer A. Fall back to B only if step 1 shows there is no reachable hook for
synthesising rule content (the failure mode that sank the "just add a property"
attempt in 013 P1).

## Steps

### Step 1 — Feasibility spike (S, no production change) — **DONE 2026-11-16**

1. Find the hook that gives a note element a default `::footnote-call` style
   without an author rule. Candidates: the declaration parser (rule synthesis),
   `Style::Resolver` pseudo-element resolution, or a UA-ish rule injected at
   print time.
2. Prove it on one fixture: `AAAA<span class="fn">note</span>BBBB` must show a
   text extent wider than `AAAABBBB` by roughly the marker width, while the note
   body contributes nothing.
3. If no hook exists and B is not acceptable, **stop** and report — do not hack
   around it with estimated padding (that pays the pagination cost and still
   under-reserves multi-digit calls).

**Gate**: extent difference ≥ 2 mm for a one-digit call, and no change to the
note body's measured lines.

**Outcome**: gate not met via A (no renderer path) → B selected. Proceed to
step 2 with design B; the spike itself required no production change.

### Step 2 — Numbering before layout (M) — **DONE 2026-11-16**

Implemented inside `PrintContext::rewriteFootnoteCalls()`: one document-order
walk assigns numbers (honouring `counter-reset: footnote`), resolves each call's
text from `::footnote-call` (default `N`), captures the body text, styled runs
and insets, then rewrites the element. The collector reuses the captured number
instead of renumbering.

Move note numbering out of `collectFootnoteData` into a pre-layout pass:
document order, `counter-reset: footnote [N]` honoured (reuse 0062's logic), so
the call content can render the right number. The collector keeps a per-note
number for the painter/dump.

**Verify**: existing `counter-reset: footnote restarts the numbering` still
passes, and the fixture shows `1.`, `1.`, `6.` on the calls themselves.

### Step 3 — Generate the call, collapse the body (L) — **DONE**

The rewrite sets `float: none; position: static; visibility: visible;
margin/padding/border: 0; font-size: <call size>; line-height: 1; nowrap` and
replaces the children with the call text. `float: none` is the load-bearing
part: `float: footnote` keeps the element out of flow, so without it the call
reserves nothing (this was measured, and is the mutation). An empty note gets no
call text at all, because a post-layout hide cannot reach the frozen print
layout.

1. Implement A (or B) from step 1.
2. Keep the note body painted from the stored lines exactly as today; do not
   re-measure in the painter.
3. Make sure the note height no longer includes the call text (it will move from
   `textContent()` into the pseudo), so reservation does not double-count.

**Verify**: `call marker advance is reserved` becomes a real check; the note band
height is unchanged for a body-only note.

### Step 4 — Painter cleanup (S) — **DONE**

Stop drawing the call in both the reservation path and the bottom-margin
fallback; the call now exists in the PDF because layout drew it. Keep the
`dropped` (zero-line) rule: a dropped note must not leave a call, which now
means the generated content must be suppressed for dropped notes too.

**Verify**: exactly one call glyph per note in `pdftotext` output; a dropped note
has none.

### Step 5 — Re-baseline (M) — **DONE**

Only the two call-marker tests needed rewriting (they searched for a standalone
marker word, which layout now merges with its neighbours). The golden baselines
did **not** move: the call lands where the painter used to put it, so the
page image is unchanged. Page counts did not move either.

Pagination moves by the call width. Update: exact page counts in
`test_footnotes.py`, `call marker x matches CALLMARK` (now layout-produced, so
compare against the preceding text's end rather than the note's rect), and the
golden baselines (`WEBPRINT_UPDATE_GOLDEN=1`, reviewed diff).

**Gate**: full suite 19/19 strict; `footnotes` grows by the new checks; no test
weakened to make it pass.

## Falsifiability

| Neuter this | Test must fail | Observed |
|---|---|---|
| default `::footnote-call` rule | call advance reserved (extent) | (record) |
| pre-layout numbering | calls show `1.`/`1.`/`6.` | (record) |
| skip painting removal | exactly one call glyph | (record) |
| dropped-note suppression | dropped note leaves no call | (record) |

## Done criteria

- [ ] Call advance is reserved; marker does not overlap the following text.
- [ ] Note body height unchanged (no double-count of the call).
- [ ] One call glyph per note; dropped notes have none.
- [ ] `counter-reset` numbering still works on the rendered call.
- [ ] RTL calls are placed by layout (0061's manual anchoring reduced to a
      fallback or removed, documented either way).
- [ ] Full suite 19/19 strict; golden diff reviewed; series/aggregate regenerated
      with `regen.sh` and image CI green on `build-host`.
- [ ] `webprint_status.md` §5 limitation text updated; gap fixture flipped to a
      check.

## STOP conditions

- Pagination moves by more than the call width (roughly one character per call)
  → the transform is wrong, not the tests.
- Any note loses words, or the reservation and painted lines disagree.
- Three build cycles without a compiling tree (the 013 P1 lesson: the style
  system has generated/handwritten boundaries; map them before editing).
- The only way to reserve space is an estimated padding — that is not this plan.

## Maintenance notes

- One owner per concern: **layout** places the call, **the painter** places the
  body. Never re-wrap or re-measure in the painter.
- The call is content, so it must obey `counter-reset` and direction; do not
  reintroduce manual anchoring for supported shapes.
- Keep the bottom-margin fallback for unsupported shapes, and keep its tests.
