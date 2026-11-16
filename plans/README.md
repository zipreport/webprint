# Implementation Plans

Maintained by the plan reviewers. Execute in order unless dependencies say
otherwise.

## Audit coverage

- **Run**: 2026-10-31, effort level `standard`, at commit `615562c`
- **Audited**: plan 001 against the live WebKit fork branch
  `feature/gcpm-footnotes`; three cold reads and three adversarial
  premise-verifier passes.
- **Not audited**: no repository-wide audit; this index tracks plan 001 only.
- **Verification**: Route A was rejected as XL. Route B plan 004 was tightened
  through multiple cold reads and premise-verifier passes; the final pass
  confirmed the fallback, font scaling, truncation, predicate timing and patch
  checks, and recorded `Premise verified: 2026-10-31`. Post-execution branch
  review then found a HIGH blank-page regression and hollow tests; 004 is
  BLOCKED.
- **Branch review**: run 2026-10-31 at `2c7068b` vs `origin/master`; findings in
  plan 004. Not a merged review.
- **Plan 006**: written for the merged-review fixes (ink-extent bound, fallback on-paper, non-convergence, weak tests, patch 0048).
- **Second merged review**: run 2026-11-01 over `615562c..7edd24c`; findings in plan 006.
- **Plan 007**: written for the second merged-review gaps (fallback margin limit, non-convergence observability, fixture isolation, pitch/height units, margin-box clearance, patch 0049).
- **Merged review**: run 2026-10-31 over `615562c..7ff5485`
  (`feature/gcpm-footnotes`), no merge conflicts (plans stacked on one branch).
  Findings: MED/HIGH blank trailing page for page-height wrappers; MED fallback
  notes >2x the margin band paint below the media box; MED non-convergence
  restores page-rounded slices; MED `measured lines` test passes with old
  re-wrap; MED two-note cumulative fixture is <1 line from a hollow pass; LOW
  silent truncation/numbering gaps.

## Execution order & status

| Plan | Title | Priority | Effort | Depends on | Status | Issue |
|------|-------|----------|--------|------------|--------|-------|
| 001  | True CSS GCPM footnotes (decision record) | P1 | L | — | SUPERSEDED — replaced by 004 (Route B) | — |
| 002  | Route A1: real inline call and out-of-flow footnote body | P1 | L | 001 + design decision | REJECTED — Route A abandoned; superseded by 004 | — |
| 003  | RFC for a native footnote render state (A1a) | P1 | XL | operator authorization | REJECTED — Route A XL scope not authorized; Route B selected | — |
| 004  | Contain the approximate footnote path (Route B) | P1 | M | — | SUPERSEDED — post-review fixes moved to 005 | — |
| 005  | Fix footnote blank pages, dangling calls and hollow tests | P1 | M | — | SUPERSEDED — merged-review defects fixed by 006 | — |
| 006  | Fix merged-review footnote defects | P1 | M | — | BLOCKED — second merged review REVISE: fallback margin docs/tests, non-convergence test, fixture/pitch gaps; commit `042d60f`, not merged | — |
| 007  | Close the second merged-review footnote gaps | P1 | M | — | REVIEW — execution-review defects fixed 2026-11-01; committed `429a0d3`/`4c7c0a3`; scoped 31/31 at the time (34/34 after 008), full 13/13; not merged | — |
| 008  | Footnote continuation across pages (auto policy) | P1 | L | 007 | COMPLETE — continuation landed 2026-11-01 (patch 0050): five-part cap, boundary calls keep the fallback; committed `2bd29db`/`cac3fbf`; scoped 34/34, full 13/13; merged to `master` | — |
| 009  | Reflow wide running content at the margin-box width | P1 | M | — | COMPLETE — reflow landed 2026-11-01 (patch 0051): merged `421214a`; native paged 47/47, full 13/13 | — |
| 010  | Re-layout the running element subtree at the margin-box width | P1 | XL | 009 | COMPLETE — bounded in-place subtree reflow landed 2026-11-01 (patch 0052): nested content width-constrained, height-guarded; merged `c8bf054`; native paged 50/50, full 13/13 | — |
| 011  | Per-box running-element layouts | P1 | L/XL | 010 | COMPLETE — per-width clones landed 2026-11-01 (patch 0053): nearest ≤ target, no upscale, corner height guard; merged `33d55bf`; native paged 52/52, full 13/13 | — |
| 012  | Running-content finish (id styles, per-rule widths, side boxes) | P1 | M | 011 | COMPLETE — id-scoped clones, width/min/max candidates, side test 2026-11-01 (patch 0054); native paged 54/54, full 13/13; on `feature/running-content-finish` | — |
| 013  | True GCPM footnote layout (XL track, gated phases) | P1 | XL | 008 | IN PROGRESS — P0 gaps, P2 styled runs 0058, P2c images 0060, P2b insets 0059 + RTL anchoring 0061, P5 numbering 0062, P1a `footnote-policy` plumbing 0063, P3 verified for supported shapes (push test); next P3 fallback shapes / bidi design | — |
| 014  | Real footnote calls (generated inline content) | P1 | L | 013 P5 + P2 | PLANNED — premise measured 2026-11-15 (call advance is never reserved: 17.3–38.2 mm identical with/without a note); step 1 is a feasibility spike for synthesised `::footnote-call` content | — |

## Dependency notes

- 005 fixes the issues found by the post-execution branch review: blank trailing
  pages, dangling calls for dropped notes, fallback shrink, and hollow tests.
  It builds on `feature/gcpm-footnotes` @ `a685586`.
- 008 implements GCPM `footnote-policy: auto` continuation inside the existing
  line model. It does not port the footnote subtree; `line|block` policies and
  true GCPM remain a separate XL plan (see 001/003).
- 009 reflows wide `content: element()` text at the margin-box width. It is a
  bounded refinement of the existing subtree paint; gradients, transforms and
  nested boxes keep the exact-scaling path, and full subtree layout is plan 010.
- 010 is XL and feasibility-gated: Step 0 must prove the out-of-flow running
  element can be laid out at the box width without changing pagination or
  requiring a detached `FrameView`/`LayoutContext`. A STOP keeps the 009
  exact-scaling fallback.
- 011 follows 010: one third-width is not correct for corners, side boxes, or
  width-overridden margin boxes. It adds per-width captures keyed by
  `(name, width)`; 010 remains the fallback when a capture is absent.
- 003 is superseded: Route A1a requires an XL render-tree/layout port.
- A2 (pagination reflow + policies) and A3 (vertical/selectors/
  `target-counter`/WPT) are not planned; they depend on A1's model.
- Route B is selected; 004 is the containment plan.

## Findings considered and rejected

- **Fix the marker with `RenderLayer::staticInlinePosition()`.** Rejected: that
  returns the line start (`RenderBlockFlow.cpp:1340-1344,1433-1471`), not the
  inline reference. The only correct source is an inline sentinel/generated
  call box.
- **Snap page slices to line boxes while keeping clip-window slicing.**
  Rejected: layout runs once at the full page size; line boxes and forced breaks
  were computed for that height. A clip snap cannot reflow content.
- **Implement `footnote-policy: auto|line` in the clip-window solver.**
  Rejected: moving a block or line requires re-layout; clip rectangles cannot
  move content.
- **Treat `UsedFloat::Footnote` as an out-of-flow identity.** Rejected: every
  consumer maps non-`Left` to right, and `FloatingObject` asserts.
- **Create `::footnote-call` through `RenderTreeUpdaterGeneratedContent`.**
  Rejected: the pseudo backing only stores before/after.
- **Measure a detached `RenderBlockFlow` at content width in A1.** Rejected: it
  needs a `FrameView` layout context, which is page re-layout.
