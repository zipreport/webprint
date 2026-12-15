# Native CSS Paged Media (margin boxes) in WebKitGTK — implementation plan

> Historical plan. The Paged.js fallback (`--paged`) was retired on 2026-12-15;
> native ZWebKitGTK is the only paging path.

**Goal:** render standards CSS paged-media — `@page` margin boxes, page counters,
running content — **natively** in the WebPrint WebKit port, so headers/footers
are stylable, authored in the document's own CSS, work with JavaScript **off**,
and run at native print speed.

This is ADR-002 ("extend print layout inside WebCore"); it supersedes the
Paged.js polyfill as the primary path. `--paged` (Paged.js) stays as a fallback.

## 1. Why native (measured)

| Approach | Stylable H/F | Speed (B7 report, 6 pp) | JS | Engines |
|---|---|---:|---|---|
| Native print (today) | no margin boxes | 0.20 s/doc | off | WebKit |
| Paged.js polyfill | yes | 1.16 s/doc | on | WebKit |
| **Native margin boxes (this plan)** | **yes** | **target ≤ 0.25 s/doc** | **off** | WebKit |
| Chrome (Blink) reference | yes | 0.23 s/doc | off | Blink |

Target: margin-box support adds **≤ 25%** to native print time (no DOM
re-pagination, no JS), while matching the accepted CSS semantics.

## 2. Scope

**In scope (v1):** `@page` size/margins/`bleed`/`marks` (already partly handled),
the 16 margin boxes, page context selectors (`:first`, `:left`, `:right`,
`:blank`, `:nth()`, named pages), `content` with strings/counters/`env()`,
`counter(page)`/`counter(pages)`, `string-set` + `string()`, and running elements
(`position: running()` / `element()`).

**Out of scope (later):** footnotes/floats-to-page, cross-reference targets,
tagged-PDF structure for margin content, `@page` groups and advanced pagination.

**Non-goals:** changing fragmentation/breaks (already native), or the PDF sink
(already Skia vector).

## 3. Baseline / constraints

- Port: **WebKitGTK 2.52.x** (pinned tag), Linux, Skia/PDF backend.
- Build: **Docker** (source build; no host root), toolchain gcc/clang + cmake/ninja.
- Existing engine: `engine/webkit_engine.py` (print via `WebKitPrintOperation`);
  benchmark corpus and golden harness in `benchmark/`.
- Reference implementation to port *design* from: **Blink** (Chrome's margin
  boxes) — same CSSOM shape; do not copy code blindly (licensing/port drift).
- Licensing: WebKit is LGPL/BSD; the fork and redistribution obligations are
  tracked in the main plan (ADR/Phase 0).

## 4. Design

### 4.1 CSS surface

```css
@page report {
  size: A4; margin: 20mm 16mm;
  @top-left   { content: "ACME — Confidential"; }
  @top-right  { content: string(section); }
  @bottom-center { content: "Page " counter(page) " of " counter(pages); }
}
h2 { string-set: section content(); }
.brand { position: running(head); }        /* arbitrary styled HTML */
@page { @top-center { content: element(head); } }
```

### 4.2 Page box model

Three nested boxes per page, per CSS Paged Media L3: **page box** (size) →
**page area** (content) → **margin boxes** (16 regions: 4 corners + 4 edges ×
{start,center,end}). Each margin box has its own style (from the matching
`@top-*` etc. rule), is laid out in its region, and clips. Sizing follows the
spec's precedence (fixed size > margin-box widths > content).

### 4.3 Data flow (print time)

```
parse @page rules ─┐
                   ├─> PageStyle (size/margins) + MarginBoxStyle[16] per page-context
resolve page style ┘
fragmentation ──> N page fragments (existing native path)
   │
   ├─ prepass: page count N (for counter(pages)) + per-page string-set values
   │           + running-element snapshots
   └─ per page i:
        select margin boxes for page i (context: first/left/right/blank/named)
        lay out + paint each non-empty margin box into the margin region
        paint page content (existing)
spool/paint ──> PDF (Skia)
```

Counters (`counter(page)`/`counter(pages)`) and `string()` need page-context
values; `counter(pages)` and cross-refs require a **prepass** (bounded multipass;
see risks). Static content needs no prepass.

## 5. Where to change (candidate locations — confirm in M1)

| Concern | Candidate location (WebKit) |
|---|---|
| Parse `@page` margin at-rules + their declarations | `Source/WebCore/css/CSSParser.cpp` (`parsePageRule`/`parseAtRule`), `CSSProperties.json` |
| Rule storage / CSSOM | `Source/WebCore/css/CSSRule.h/.cpp`, `StyleRule`*, `StyleSheetContents` |
| Page + margin-box style resolution | `Source/WebCore/style/` (`PageRuleCollector`, `StyleResolver`, `MatchResult` for page context) |
| Password box layout/sizing | new `RenderPageBox` / `RenderMarginBox` under `Source/WebCore/rendering/` (or reuse `RenderBlockFlow`) |
| Print orchestration/spool | `Source/WebCore/rendering/PrintContext.cpp/.h`, `RenderView` print path |
| Painting margin content | `PrintContext::spoolPage` + `RenderView::paintContents` (GraphicsContext into margin rect) |
| string-set / running elements | `Source/WebCore/rendering/` + `RenderStyle` (named strings/flow) |
| WebKitGTK print bridge | `Source/WebKit/UIProcess/API/gtk` (verbatim; verify page setup passes through) |

## 6. Milestones

| # | Deliverable | Acceptance criteria | Est. |
|---|---|---|---|
| **M0** | Docker WebKitGTK source build; baseline HTML→PDF + golden harness; pin revision | one-command build; baseline 100-page PDF; timings recorded | 1–2 wk |
| **M1** | Parse `@page` margin at-rules into CSSOM (round-trip, no paint) | CSSOM exposes margin rules; parser unit tests; no regressions | 1–2 wk |
| **M2** | Page context + margin-box style resolution; select boxes for `:first/:left/:right/:blank/named` | correct box selected per page in layout dump | 1–2 wk |
| **M3** | Static `content` + `counter(page)` painted into margins; `counter(pages)` via prepass | paged-media fixture suite passes; `Page X of N` correct | 2–3 wk |
| **M4** | `string-set` + `string()` running content | running header tracks sections across pages | 1–2 wk |
| **M5** | `position: running()` / `element()` (styled HTML in margin) | arbitrary styled header renders in margin | 2–3 wk |
| **M6** | Page context completeness (`env()`, `nth()`, page groups), hardening | differential parity with Blink on the fixture suite | 2–4 wk |

Each milestone ships behind a runtime flag (`WebPrintPagedMedia`) and keeps the
`--paged` fallback selectable.

## 7. Testing strategy

- **Parser/unit:** margin at-rule parsing, CSSOM serialization, style resolution.
- **Golden rendering:** extend `benchmark/` with a `paged-media` fixture suite
  (margin boxes, counters, running content, `:first/:left/:right`, named pages,
  long tables). Visual (image) + PDF-structural + text assertions.
- **Differential oracle:** compare against **Blink** (Chrome) `printToPDF` output
  for the same CSS (both implement the spec) — page geometry, box placement,
  counters.
- **Perf gate:** margin-box overhead ≤ 25% vs native on B7/B8; no regression on
  the existing corpus.
- **Security:** keep the existing policy tests green; margin boxes must not
  require JS; sandbox suite unchanged.
- **Fuzz:** malformed `@page`/margin CSS must not crash the parser or printer.

## 8. Performance targets

| Metric | Target |
|---|---|
| Margin-box overhead vs native print | ≤ 25% |
| `counter(pages)` prepass overhead | ≤ 10% on ≤ 500-page docs |
| Memory | no material increase to per-page spool |
| Output | vector, selectable text, fonts embedded, PDF/A still passes (veraPDF) |

## 9. Risks & mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| WebKit source build complexity / deps | schedule slip | M0 first, Docker, pinned tag; measure build early |
| Rebase burden vs upstream WebKit | ongoing cost | keep patch small + isolated; prefer upstreamable design; CI rebase test |
| Multipass (page count/cross-refs) | perf/throughput loss | bounded passes, cache per-page strings, prepass only when needed |
| Margin-box sizing/clipping edge cases | wrong layout | follow spec + Blink differential tests |
| Fragmentation vs running content interleaving | wrong values | compute named strings during fragmentation, snapshot per page |
| Divergence from Blink semantics | customer-visible diffs | differential oracle in CI |
| LGPL/redistribution of the fork | legal | source-availability plan per main plan Phase 0 |

## 10. Build / rebase strategy

- Vendor WebKit as a pinned subtree/tag; apply the margin-box work as a small,
  isolated patch series (parser → style → render → paint), each independently
  testable.
- CI: build on every change (Docker, cached layers); run golden + differential
  tests; a scheduled job rebases onto the next WebKitGTK tag and runs the suite.
- Ship the built engine as the runtime artifact (`engine/`), with `--paged`
  (Paged.js) retained as fallback.

## 11. Decisions to confirm during M0/M1

1. Implement inside WebCore (full native) vs embedder-level (native pagination +
   engine-rendered margin content). This plan assumes **inside WebCore**.
2. Exact page-context selector set for v1.
3. How far to match Blink vs the letter of CSS Paged Media L3 where they differ.
4. Patch upstream-submission intent (affects rebase strategy).

## 12. Rollout

1. Land M0–M3 behind a flag; validate on the golden corpus + Blink differential.
2. Switch the engine default to native margin boxes; keep `--paged` fallback.
3. M4–M6 expand running content and context; publish a compatibility matrix.
4. Retire Paged.js once native matches the fixture suite at native speed.

---

**First action:** M0 — Docker WebKitGTK source build + baseline print path, then a
throwaway spike that hard-codes one `@bottom-center { content: "Page N" }` box to
de-risk the paint integration before committing to the full plan.
