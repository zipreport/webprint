# Plan 012: Running-content finish (id styles, per-rule widths, side boxes)

> **Executor instructions**: Follow the steps in order and run the named
> verification. This closes the known limits of plan 011. It builds on
> `master` at `33d55bf` (series 0053).
>
> **Drift check**: `git diff --stat 33d55bf..HEAD -- tests/render/test_native_paged.py engine/webkit-fork/patches` — expected empty.

## Status

- **Priority**: P1
- **Effort**: M
- **Risk**: MED
- **Depends on**: 011 (`33d55bf`, series 0053)
- **Category**: feature
- **Planned at**: commit `33d55bf`, 2026-11-01
- **Premise verified**: yes, 2026-11-01 (011's limits reproduced: clones lost
  `id`, per-rule widths used the nearest candidate, side boxes untested).
- **Review result**: not yet reviewed.
- **Execution result**: COMPLETE (2026-11-01). Clones keep the original `id`
  (duplicate is print-only); author/user page-rule `width`/`min-width`/
  `max-width` on `content: element(name)` boxes are added as layout candidates;
  the declared used width expands the box and becomes the wrap length; a side
  box test is added. Native paged 54/54; full suite 13/13; patch 0054, series
  54, aggregate 51 files. Committed on `feature/running-content-finish`.

## Why this matters

Plan 011 gives per-box layouts but:

- clones dropped the `id`, so id-scoped styles (`#hdr { ... }`) did not apply to
  the per-width copy;
- a margin rule such as `@top-left { content: element(hdr); width: 200px }` had
  no 200 px capture and fell back to the nearest candidate;
- side boxes (`@left-*`/`@right-*`) had no explicit test.

This plan closes those three gaps without changing the per-width architecture.

## Current state

- `PrintContext::begin` clones non-reflowable running elements per width; the
  clone kept its id removed (`removeAttribute(idAttr)`).
- `PrintContext::addRunningWidthCandidates` (now added) scans page rules.
- `WebPrintOperationGtk::drawBox` selects a layout by width; width overrides
  only adjusted the box when the used width was smaller than the band.
- `MarginBox::layouts` is built from the original + `__wprintN` clones.
- Plan 011 tests: `element() per-box layouts reflow independently`,
  `... are repeatable`.

## Steps

### Step 1: Preserve id-scoped styles on clones

1. Stop removing `id` from the clone. The duplicate id is print-only; the
   capture and painter use the render tree/string-set, not `getId`.
2. Add a test: `@top-left` + `@top-left-corner` use `element(hdr)`, with
   `#hdr { background:#00ffff; ... }`; assert the corner clone paints cyan as
   well as the original.

**Verify**: the id mutation (re-adding `removeAttribute`) makes the corner cyan
check fail.

### Step 2: Per-rule width candidates

1. Scan author and user page rules for margin rules whose `content` contains
   `element(`; parse `width`/`min-width`/`max-width` with the same
   `marginLengthValue` helper used by the painter; add deduplicated values to
   `m_runningElementWidths` before clone creation.
2. In `drawBox`, when a width override is present, let the used width expand the
   box (not only shrink it) and set `maxLength` to the used width so the layout
   wraps at the declared width.
3. Test `@top-left { content:element(hdr); width:200px }`: the text spans
   beyond the third-band width and fits 200 px.

**Verify**: disabling the candidate scan makes the per-rule test fail
(`max_x` ~156 vs >200).

### Step 3: Side-box test

Add `@left-middle { content:element(hdr) }` with a nested running element;
assert the text is painted and the page count is unchanged. This exercises the
content-height candidate and the rotated band.

**Verify**: text present, one page.

### Step 4: Patch 0054 and docs

Emit the two-file patch, append to the aggregate, bump series 53→54, update
`webprint_status.md`/`plans/README.md`, run the full suite, and apply checks.

## Test plan & coverage

- `element() per-box layouts reflow independently` — id-styled clone paints cyan
  in the corner (Step 1).
- `element() per-rule width gets its own layout` — 200 px override spans beyond
  the third band.
- `element() side box uses its own layout` — left-middle text, one page.
- `element() per-box layouts are repeatable` — cleanup/restore stable.
- Existing 009/010/011 checks unchanged.

Falsifiability:

| Neuter this | Test must fail | Observed |
|---|---|---|
| clone id preservation | per-box corner cyan | FAIL: `cyan=False` |
| per-rule candidate scan | per-rule width | FAIL: `max_x=156.2` |
| side-box content-height candidate | side box text | not separately mutated |

## Done criteria

- [x] Clones keep id-scoped styles; corner cyan test passes.
- [x] Per-rule width/min/max candidates are captured and used.
- [x] Width override expands the box and wraps at the declared width.
- [x] Side-box test passes.
- [x] Falsifiability rows reproduced.
- [x] Patch 0054 applies incrementally and in the aggregate.
- [x] Full suite `13/13`.
- [x] Docs/plan statuses updated.

## STOP conditions

- Preserving `id` changes pagination or causes duplicate-id style regressions
  outside the print copy.
- The page-rule scan cannot see author/user margin rules.
- Width overrides require changing the margin-box overlap rules beyond this
  slice.

## Maintenance notes

- Duplicate ids are print-only; do not use `getId` on the print DOM.
- Only author/user page rules are scanned; UA margin rules are not expected to
  use `element()`.
- Width overrides may overlap adjacent margin boxes; that is CSS behavior.
- Series count must track 54; aggregate unique files stay 51.
