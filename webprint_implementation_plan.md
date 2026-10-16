# WebPrint — High-Performance HTML/CSS-to-PDF Engine

**Status:** Proposed engineering plan  
**Primary language:** C++ (WebKit/WebCore integration), with optional Rust service wrapper  
**Target:** 100–500+ PDF pages/second aggregate throughput on a specified multicore benchmark host  
**Strategy:** Extend WebKit printing first; optimize and extract components only when profiling justifies it. A stock existing-engine baseline (§2) gates the build-vs-buy decision before any fork begins.

## 1. Mission and scope

Build a headless HTML/CSS-to-PDF engine optimized for large-scale server-side document generation, including invoices, reports, statements, and long paginated documents.

### Product requirements

- Modern HTML/CSS rendering using WebCore.
- Standards-oriented paged-media CSS, with namespaced extensions where needed.
- Searchable/selectable text and vector drawing where possible; avoid page-wide rasterization.
- Predictable page breaking, running headers/footers, repeated table headers, and page numbering.
- Deterministic, secure operation for untrusted HTML under explicit resource limits.
- Long-lived worker processes that amortize startup and font/resource initialization.
- PDF metadata, bookmarks, links, embedded/subset fonts, and optional later PDF/A or PDF/UA conformance.
- Performance observability at the document, page, layout, paint, and PDF-write stages.

### Non-goals for initial release

- A general-purpose interactive browser, JavaScript execution, audio/video, or browser extensions.
- Full CSS Paged Media conformance on day one.
- Guaranteed hundreds of pages per second for arbitrary input complexity.
- Removing JavaScriptCore before measuring its actual overhead.
- Guaranteed streaming of final PDF bytes before all cross-page dependencies are resolved.

## 2. Performance contract

**Measure throughput in pages per second, but always report document mix, page count, concurrency, CPU utilization, memory, and PDF size.**

Initial *aspirational* service-level targets, to be revised after the baseline:

| Metric | Prototype goal | Optimized goal |
|---|---:|---:|
| Aggregate throughput, simple text/report workload | 50 pages/s | 300+ pages/s |
| Aggregate throughput, mixed business documents | Establish baseline | 100–200+ pages/s |
| Per-worker peak resident memory | Measure | Bounded, workload-dependent |
| Startup overhead | Measure | Amortized across many documents |
| Layout/paint/PDF timing | Instrumented | Stage-specific budgets enforced |
| Output correctness | Golden PDF tests | Visual, structural, and semantic regression gates |

These are **targets, not established WebKit performance claims**. Do not commit to a hardware-independent performance guarantee.

### Measured baseline: existing engines

The plan was validated against stock HTML-to-PDF engines on the reference corpus before committing to an engine fork. Corpus, harness, and full report live in `benchmark/` (see `benchmark/results/RESULTS.md`). Measured on 28 vCPU / 62 GiB, Ubuntu 26.04:

| Engine | Cold pages/s | Warm pages/s (16 workers) | Warm peak RSS | Notes |
|---|---:|---:|---:|---|
| Headless Chrome 154 (Blink/Skia) | ~690 | ~1,176 | ~0.9–1.4 GB | Highest throughput and CSS fidelity; CDP `printToPDF` supports `@page` margin boxes, counters, named pages, tagged PDF; lacks `string-set` and outline/bookmarks |
**Excluded engines:** wkhtmltopdf (QtWebKit) is deprecated/abandoned and implements no modern paged-media CSS; WeasyPrint silently drops CSS the realistic sample relies on (`backdrop-filter`, `text-shadow`, `background-clip:text`). Neither renders the sample faithfully, so headless Chrome is the sole candidate baseline.

Figures above are the synthetic B1 text class. On the realistic B8 brochure, warm **single-instance** Chrome drops to ~21 pages/s (aggregate ~66 pages/s across workers); on the B7 report ~31 pages/s (aggregate ~81). Always benchmark with realistic documents, not synthetic text.

Baseline observations that shape the plan:

- **On simple text (B1) a stock, warm engine pool already exceeds the 300+ pages/s stretch target — but realistic documents are 5–10x slower.** Warm Chrome measures ~197 pages/s on synthetic B1 text, but only ~31 pages/s on the hand-authored B7 report and ~21 pages/s on the B8 zipreport brochure (CSS-heavy: grid, gradients, shadows, charts). The plan's 100–200 pages/s mixed-document target is currently met **only on simple content**. Treat synthetic corpus results as ceilings; the WebKit fork must justify itself on feature and output-quality gaps, not raw throughput.
- **Warm workers are decisive:** on the 100x one-page invoice suite, cold Chrome = 1.7 pages/s vs warm = 21 pages/s (580 ms → 47 ms/doc). This matches ADR-004.
- **Memory, not CPU, is the binding constraint:** warm Chrome holds ~0.9–1.4 GB RSS per worker, rising then plateauing after ~60 documents. Budget must be expressed as pages per GB, not per worker.
- **Throughput saturates near cores/2** (16 on 28 vCPU); running 28 workers regressed Chrome (1,176 → 865 pages/s). The scheduler must cap worker count.
- **The feature gap is narrow and hybrid-closable.** A per-requirement matrix (`benchmark/features/MATRIX.md`) shows headless Chrome already supports `@page` size, margin-box headers, `counter(page)`/`counter(pages)`, repeating table header/footer, `break-before`, named pages, links, embedded fonts, grid, tagged PDF, and deterministic output. It lacks only `string-set` running content, PDF bookmarks/outline, and PDF/A — the last being unsupported by any evaluated engine.
- **Chrome does not meet the full requirement set** — but the gap (`string-set` running content, PDF bookmarks/outline, PDF/A) is dominated by PDF post-processing that does not require patching a rendering engine.

An engine that does not beat this baseline on features must be rejected; and because the unmet requirements are largely post-processing concerns, a hybrid (existing engine + PDF post-processing) must be evaluated before any WebKit fork.

### Reference benchmark host

Pin a specific Linux distribution, CPU model/core count, RAM, font packages, compiler version, WebKit commit, and graphics/PDF backend. Run cold and warm benchmarks separately. Publish raw results and methodology.

### Benchmark corpus

1. **B1: Text-heavy:** 1, 10, 100, 500, and 1,000 pages of paragraphs and headings.
2. **B2: Tables:** invoices and financial statements with long tables and repeating headers.
3. **B3: Mixed layout:** grid/flex, SVG charts, images, and complex fonts.
4. **B4: Short jobs:** 10,000 one- or two-page invoices; tests setup and scheduling overhead.
5. **B5: Adversarial:** pathological nesting, huge images, costly selectors, oversized resources, malformed HTML.
6. **B6: Pagination features:** named pages, running headers, counters, references, and footnotes when implemented.

Reference implementations for B1–B4 and B6 already exist in `benchmark/corpus/` (a deterministic generator, `gen_corpus.py`); B5 (adversarial) is not yet implemented and must be added before security fuzzing.

Record `pages / wall_clock_seconds` for the complete batch, and separately report p50/p95/p99 document latency, peak RSS, bytes/page, and CPU-seconds/page. Do not compare different hosts or workloads as if interchangeable.

## 3. Proposed architecture

```text
                 HTTP / CLI / library API
                          |
                  Request validation
                          |
                Worker pool / scheduler
                          |
           +--------------+---------------+
           | Persistent headless workers   |
           |                              |
           | HTML + CSS + resource loader  |
           |             |                |
           |      WebCore DOM/CSS          |
           |             |                |
           |      Layout + fragmentation   |
           |             |                |
           |      Print extension hooks    |
           |             |                |
           |       Paint/display list      |
           |             |                |
           |      Native vector PDF sink   |
           +--------------+---------------+
                          |
                PDF validation / output
```

**Baseline:** Use a supported WebKit port and its existing printing/PDF path. The exact port and platform PDF backend must be selected after a source/build spike; do not assume that WebCore alone provides a stable standalone API or that every port has equivalent PDF export.

**Later optimization:** Introduce a smaller host runtime or separate PDF sink only after benchmarks isolate meaningful overhead. Keep layout and fragmentation integrated: pagination cannot generally be implemented as a post-layout page slicer.

## 4. Architecture decisions (ADRs)

### ADR-001 — Retain JavaScriptCore initially

Disable page JavaScript, script URLs, and unnecessary browser features. Keep JSC linked until a dependency audit and startup/memory profiles justify removing it. WebCore bindings, lifecycle, and other integration points may depend on JSC.

**Exit criterion:** A measured case for removal, with a complete dependency map and a passing regression suite.

### ADR-002 — Extend print layout inside WebCore

Use existing print media and fragmentation code. Add print-specific hooks where the layout algorithm decides fragment boundaries, rather than attempting to split a final continuous layout into pages.

### ADR-003 — Native vector PDF backend

Reuse a supported PDF painting path at first. Preserve glyph positioning, embedded fonts, paths, links, and images. Avoid bitmap screenshots of pages. Benchmark PDF serialization and compression separately from layout.

### ADR-004 — Persistent, isolated worker processes

Reuse initialized engines and cached immutable resources; reset document-scoped state rigorously. Use process isolation, timeouts, memory limits, and worker recycling. Assume that sharing a single DOM/render tree across concurrent threads is unsafe unless proven otherwise.

### ADR-005 — Standard CSS first

Implement standard `@page`, `break-*`, page counters, margin boxes, and named pages where supported or feasible. Reserve `-webprint-*` properties or `@webprint-*` rules for genuinely new behavior; document grammar and fallback behavior.

### ADR-006 — Baseline existing engines before forking

A stock engine pool (headless Chrome) already meets the throughput targets on simple text (§2), so the fork decision rests on feature and quality gaps, not speed. The baseline matrix (`benchmark/features/MATRIX.md`) shows the gap is narrow: no supported engine simultaneously provides `string-set` running content, tagged/accessible PDF, and PDF/A, but each of those is absent from only one or two engines and is largely a **PDF post-processing** concern rather than something that requires patching a layout engine.

Therefore, before any WebKit fork, evaluate a **hybrid** — headless Chrome plus a PDF post-processing stage for tagging, PDF/A, outlines, and cross-references — against the full requirement set.

**Exit criterion:** A published make/buy comparison showing (a) at least one product requirement that no supported engine meets, (b) that the hybrid does not close it at acceptable cost, and (c) that closing it requires layout/fragmentation changes inside the engine.

## 5. Implementation roadmap

### Phase 0 — Existing-engine baseline (0.5–1 week)

**Tasks**

- Fix the reference corpus, host, and measurement methodology (see `benchmark/`).
- Benchmark headless Chrome cold and warm across all workload classes; record the evaluated engines that were excluded and why (wkhtmltopdf deprecated, WeasyPrint unfaithful).
- Measure per-document latency, aggregate pages/s, peak RSS, bytes/page, page-count fidelity, and CSS feature coverage.
- Record the exact product requirements each engine fails (paged-media CSS, pagination, headers/footers, page counters, PDF features).
- Produce a make/buy recommendation.

**Deliverable:** Reproducible baseline report (`benchmark/results/RESULTS.md`) and a go/no-go recommendation on forking.

**Gate:** At least one product requirement is unmet by every supported engine; otherwise stop and adopt an existing engine instead of building one.

### Phase 0b — Source and feasibility spike (1–2 weeks)

**Tasks**

- Pin a WebKit revision and select a Linux build/port strategy.
- Build a minimal noninteractive HTML-to-PDF executable using the port's existing printing facilities.
- Confirm print media, page size, margins, embedded fonts, SVG, hyperlinks, and selectable text.
- Trace the call path: load → style → layout → pagination → paint → PDF writer.
- Inventory dependencies and identify where JSC, networking, GPU, and process management are initialized.
- Record licensing obligations, redistribution constraints, and upstream patch strategy.

**Deliverable:** Reproducible build, one-command PDF generator, architecture notes, and first baseline report.

**Gate:** A correct 100-page PDF with measurable per-stage timings.

### Phase 1 — Benchmark and profiling harness (1–2 weeks)

**Tasks**

- Build a corpus generator with fixed random seeds and reference assets.
- Instrument parsing, CSS resolution, layout, pagination, paint, font shaping, PDF serialization, and output I/O.
- Collect wall time, CPU time, allocations, peak RSS, page count, file size, and cache-hit metrics.
- Add warm/cold runs, single-worker runs, and concurrency scaling tests.
- Integrate flamegraphs and allocation profiling into CI/performance jobs.
- Define output comparison: rendered-page image diffs plus PDF structural assertions.

**Deliverable:** Automated performance dashboard and reproducible workload suite.

**Gate:** Bottlenecks ranked by measured CPU time and memory cost; no optimization without a before/after benchmark.

### Phase 2 — Minimal production headless runtime (2–4 weeks)

**Tasks**

- Provide `render(html, css, assets, options) -> PDF` through a C++ library and CLI.
- Disable document JavaScript and restrict navigation, external resource loading, and unsupported schemes.
- Implement resource manifests or explicit local/URL allowlists; cache fonts, stylesheets, and decoded images safely.
- Implement configurable page size, margins, orientation, metadata, and timeouts.
- Establish worker reset semantics; run repeated jobs to detect memory growth and cross-document state leakage.
- Add input limits and per-worker resource budgets.

**Deliverable:** Reliable HTML-to-PDF CLI/library with security controls and stable repeated execution.

**Gate:** 10,000 consecutive small documents without leaks, crashes, or cross-request contamination under test conditions.

### Phase 3 — Standards-oriented print features (3–6 weeks)

**Tasks**

- Audit and improve `@page`, named pages, page margins, and margin boxes.
- Validate `break-before`, `break-after`, `break-inside`, `orphans`, and `widows` behavior.
- Support page counters, total page count, and consistent header/footer placement.
- Improve repeated table header/footer behavior and row fragmentation.
- Add a compatibility test suite with explicit supported/unsupported CSS features.
- Ensure all pagination features are covered by multi-page regression cases.

**Deliverable:** Print CSS feature matrix and paged-media conformance suite.

**Gate:** No critical visual/structural regressions on benchmark corpus; core business documents paginate correctly.

### Phase 4 — WebPrint-specific extensions (3–8 weeks)

Implement incrementally based on customer workload and measured need:

1. **Page templates:** reusable page regions, named page layouts, first/left/right-page variants.
2. **Running content:** section titles and dynamic headers/footers.
3. **Keep rules:** keep-with-next, keep-together, and bounded grouping behavior.
4. **Cross-references:** target page numbers, links, bookmarks, and table-of-contents support.
5. **Footnotes:** layout-aware footnote placement and continuation (high complexity; schedule separately).
6. **PDF controls:** outlines, metadata, attachment support, and form fields where required.

Example **proposed syntax, not implemented or standardized**:

```css
@page report {
  size: A4;
  margin: 18mm;
  @top-center { content: string(section-title); }
  @bottom-right { content: counter(page) " / " counter(pages); }
}

section { page: report; }
h2 { string-set: section-title content(); }
.keep-group { -webprint-keep-together: always; }
```

Prefer established CSS mechanisms such as `string-set` when implementing their specified semantics; vendor extensions must have versioned tests and a documented compatibility story.

**Gate:** Feature-specific golden documents pass, including overflow, blank-page, and long-table edge cases.

### Phase 5 — Throughput optimization (4–8 weeks, iterative)

**Priority order: profile first, then optimize the dominant cost.**

- **Startup:** keep workers warm; avoid repeated font configuration and engine initialization.
- **Parsing/style:** reuse immutable stylesheets and resource data; avoid unsafe cross-document DOM sharing.
- **Layout:** optimize pathological invalidations and unnecessary relayout; preserve fragmentation correctness.
- **Pagination:** avoid avoidable global repagination; handle page-count-dependent content with bounded multipass algorithms.
- **Painting:** reduce redundant drawing commands; batch compatible operations where fidelity is preserved.
- **Fonts:** cache font discovery/shaping data appropriately and subset/embed efficiently.
- **Images:** cache decoded assets; avoid unnecessary color conversions and resampling.
- **PDF writing:** tune compression, object allocation, output buffering, and parallelizable precomputation.
- **Scheduling:** benchmark process counts against physical cores and memory bandwidth; apply backpressure.
- **Memory:** pool short-lived allocations where beneficial, release document state promptly, and recycle workers.

**Deliverable:** Per-optimization benchmark records and throughput scaling report.

**Gate:** Meet the defined benchmark target on the pinned host without correctness regressions or unacceptable p95 latency/memory growth.

### Phase 6 — Service/API and deployment (2–4 weeks)

**Tasks**

- Provide CLI, C/C++ API, and optional HTTP/gRPC service.
- Support document batches, explicit asset bundles, cancellation, deadlines, and backpressure.
- Add metrics, tracing, structured errors, and worker health/recycling.
- Containerize with pinned fonts, libraries, locale, and WebKit revision.
- Implement sandboxing, no-network mode, and controlled asset access.
- Add versioned rendering profiles for deterministic output.

**Deliverable:** Deployable worker service, SDK examples, and operations runbook.

### Phase 7 — Advanced conformance and maintenance (ongoing)

- Evaluate PDF/A, PDF/UA, tagged PDF, accessibility, and color management as separate workstreams.
- Add fuzzing for HTML/CSS, image decoders, fonts, pagination, and PDF output.
- Maintain upstream WebKit rebasing strategy and patch isolation.
- Establish compatibility/performance release gates and published support matrix.

## 6. Parallel workstreams

| Workstream | Responsibilities |
|---|---|
| Engine integration | WebKit port, headless lifecycle, dependency management |
| Print layout | Fragmentation, page styles, tables, running content |
| PDF backend | Vector paint, fonts, links, metadata, serialization |
| Performance | Profiling, caches, worker pools, memory, scheduling |
| Validation | Golden PDFs, visual diffs, semantic checks, fuzzing |
| Platform | CLI/API, sandbox, packaging, observability |

A small initial team can combine roles, but print fragmentation and WebCore integration need deep engine expertise.

## 7. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| A supported engine + hybrid post-processing already meets requirements | Wasted multi-month fork effort | Baseline engines and evaluate a render-engine + PDF-post-processing hybrid before forking (ADR-006) |
| WebCore is tightly coupled to its host and JSC | Extraction delays | Begin with a functioning WebKit port; defer extraction |
| Complex pagination requires repeated layout | Throughput loss | Instrument reflow, limit passes, prioritize predictable document features |
| Total-page counters/cross-references depend on future pages | Prevents simple streaming | Use two-pass or bounded multipass planning; cache intermediate results |
| Tables/flex/grid fragment incorrectly | Wrong PDFs | Targeted engine tests and visual regression corpus |
| Font shaping/embedding dominates CPU | Low throughput | Cache immutable font data and profile subset generation |
| Worker reuse leaks state | Security/correctness issue | Strict reset contract, process isolation, recycling |
| Untrusted assets trigger expensive parsing or resource exhaustion | Availability/security issue | Sandboxing, allowlists, quotas, timeouts, fuzzing |
| WebKit upstream changes break patches | High maintenance | Minimize fork delta, isolate extension modules, pin/rebase regularly |
| Fast but rasterized output | Poor quality/large files | Assert searchable text, vectors, links, and embedded fonts |
| Benchmarks overfit trivial pages | Misleading throughput claims | Publish multiple workload classes and end-to-end results |

## 8. Repository structure (proposed)

```text
webprint/
  engine/                 # WebKit integration, adapters, patches
  print/                  # paged-media extensions and fragmentation hooks
  pdf/                    # PDF backend adapters and validation
  runtime/                # worker lifecycle and resource policy
  api/                    # C++/C interfaces, CLI, optional service
  benchmarks/
    corpus/
    harness/
    reports/
  tests/
    rendering/
    pagination/
    security/
    performance/
  docs/
    architecture/
    css-extensions/
    compatibility/
    operations/
  third_party/
  scripts/
```

## 9. Definition of done for v1

- A documented, reproducible build on the selected platform.
- A headless API and CLI that produce valid PDFs with selectable text.
- Reliable page sizing, margins, breaks, tables, headers/footers, and page numbering for supported cases.
- Automated visual, PDF-structural, security, and performance regression tests.
- Warm worker pool, bounded resource usage, and cancellation/deadline support.
- Public benchmark report for the pinned hardware and six workload classes.
- **Throughput:** at least 100 pages/second aggregate on the agreed mixed business-document workload, with a stretch target of 300+ pages/second on simple documents, subject to baseline feasibility. A stock warm headless-Chrome pool already measured ~690 (cold) to ~1,176 pages/s (warm, 16 workers) on the B1 class (§2), so this is a floor the fork must not regress, not a differentiator.
- No significant correctness regressions relative to the chosen WebKit printing baseline.

## 10. First engineering tasks

1. Benchmark existing engines on the reference corpus and publish the make/buy recommendation (Phase 0).
2. Choose WebKit port, OS, compiler, PDF backend, and pinned commit.
3. Build WebKit from source with reproducible instructions.
4. Export one 10-page HTML/CSS document to PDF using the existing print path.
5. Validate selectable text, SVG, fonts, links, and print CSS.
6. Instrument parse/style/layout/paginate/paint/write stages.
7. Extend the corpus to the remaining workload classes (B4–B6) and run cold/warm baselines.
8. Add a persistent worker prototype and measure per-document overhead.
9. Audit the printing call graph and fragmentation extension points.
10. Prototype one small print extension with a golden test.
11. Review measured bottlenecks and update the throughput forecast before committing to a WebCore extraction.

## 11. Go/no-go checkpoints

- **After Phase 0 (baseline):** Do any supported engines meet the product requirements, and does a fork beat using them on features/quality rather than throughput? If a stock pool suffices, do not fork.
- **After Phase 0b:** Can the chosen WebKit port export correct PDFs in a reproducible headless environment?
- **After Phase 1:** Is the bottleneck in startup, layout, painting, fonts, or PDF serialization?
- **After Phase 2:** Does worker reuse improve batch throughput without leaks or contamination?
- **After Phase 3:** Can the required document classes paginate correctly without unacceptable multipass costs?
- **After Phase 5:** Are the 100–500+ pages/second targets feasible on the reference host and specified workload? If not, adjust the architecture or product target based on measured evidence.

---

**Core principle:** Optimize the entire document pipeline, not just the PDF writer. Keep the WebKit integration functional while making performance-driven architectural changes. Treat pagination correctness, resource isolation, and repeatable benchmarks as first-class requirements.
