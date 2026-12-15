# WebPrint — status, code management, and upstream strategy

_Last updated: 2026-10-31. Companion to `webprint_implementation_plan.md`;
architecture in `docs/architecture/overview.md`._

## 1. What WebPrint is

A server-side HTML/CSS→PDF engine for large-scale document generation
(invoices, statements, reports). The strategy is to build on a supported WebKit
port and extend its **print/paged-media** path, rather than write an engine from
scratch. Baseline work (`benchmark/`) established that a stock, warm engine pool
already meets the *throughput* targets on simple content, so the fork's
justification is **feature gaps** (native CSS Paged Media), not speed.

## 2. Where things stand

### 2.1 Benchmark / make-vs-buy (`benchmark/`)
- Deterministic corpus (B1–B8), including the realistic **B7** report and the
  zipreport **B8** brochure; harness for cold/warm/concurrency; `results/RESULTS.md`,
  `features/MATRIX.md`. WeasyPrint/wkhtmltopdf excluded (unfaithful/deprecated);
  Chrome is the reference competitor (~10–20% faster/slower, both Skia/PDF).

### 2.2 Engine (`engine/`, `api/`, `scripts/`)
- `zipreport/pyzwebkitgtk` (`engine.py`/`target_counter.py` bindings): headless
  **WebKitGTK** (now **6.0 / GTK4**) print path, vector **Skia/PDF**, embedded/subset
  fonts, selectable text. `WebKitSession` (reusable view) + `WebKitEngine`. Security
  policy (JS off by default; optional `--js`/`--ready-message`). `engine/webkit_engine.py` and
  `engine/target_counter.py` here are compatibility shims that import the sibling
  `pyzwebkitgtk` project (mounted at `/pyzwebkitgtk` in the container).
- `api/webprint_render.py`: CLI (`render in.html -o out.pdf …`).
- `scripts/`: `bootstrap.sh` (GI typelibs), `webprint.sh` (system 4.1, legacy),
  `webprint6.sh` (the from-source 6.0 build in Docker), `webprint-sandbox.sh`
  (bwrap, no network), `webprint-pdf.sh`, `webprint-doc.sh`, `webprint-overlay.sh`.

### 2.3 Security (untrusted HTML)
- Ephemeral context; JS off by default; `webprint://` bundle scheme
  (traversal- and symlink-safe, size caps); navigation lock; timeout that
  aborts the load/print (not just the wait) and drops partial output. WebKit
  cannot block network egress internally, so the "no network" guarantee holds
  **only when rendered under `scripts/webprint-sandbox.sh`** (bwrap
  `--unshare-net`) or a `--network=none` container — the plain
  `webprint6.sh`/Docker path is not isolated.
- Tests: `tests/security/test_policy.py` (8/8) and
  `tests/security/test_network_isolation.py` (egress detected unsandboxed;
  sandbox case skipped where bwrap namespaces are unavailable).

### 2.4 Warm worker (`runtime/worker.py`)
- Reused WebKit view, warmup, whole-process-tree RSS, recycling by count/memory;
  integrates post-processing (outline/PDF-A) and the styled-HTML overlay.
- Per-job page size/margins and overlay bands are re-applied in the warm
  session; covered by `tests/runtime/test_worker.py` (10/10).

### 2.5 PDF post-processing + validation (`pdf/`)
- `outline.py`, `postprocess.py` (Info metadata, nested bookmarks, **PDF/A-2b/3b**
  via Ghostscript + `PDFA_def.ps`, verified by **veraPDF PASS**), `validate.py`
  (veraPDF), `overlay.py` (styled header/footer bands).

### 2.6 Native paged media — the WebKit fork (the core deliverable)
Implemented **in WebKit** (WebCore/WebKitGTK **2.54.5**; older lines archived), JS off, no polyfill:
- **`@page` margin boxes** — all 16 (`@top-*`, `@bottom-*`, corners, rotated
  left/right), `counter(page)`/`counter(pages)`, per-box `font-size`/`color`,
  `:first`/`:left`/`:right`/`:nth(An+B)`/`:blank`, named pages
  (`page: name`), and margin-box-only `@page` rules. Exposed in the CSSOM as
  `CSSPageRule.cssRules` → `CSSMarginRule` (`name`, `style`). The
  `:first`/`:left`/`:right` cascade is resolved per box name (no overprint).
- **`string-set` / `string()`** running content — new computed type
  `Style::NamedStrings`, per-page resolution from element `content()`, with
  `first`/`start`/`last` modes.
- **`content: element(name)`** — running elements paint their render subtree
  (backgrounds, gradients, borders, text, inline images, transforms). Wide
  running elements, including nested blocks and per-rule `width`/`min`/`max`
  overrides, get per-box layouts (third, corners, content-height side boxes)
  before print and reflow, with a height guard; the painter selects the nearest
  layout and never upscales. Clones keep id-scoped styles (duplicate ids are
  print-only). The width-candidate list is per-print: the margin-box widths and
  the document's per-rule candidates are merged into a local for each
  `PrintContext::begin()`, so a reused print context cannot accumulate widths
  from an earlier document (patch 0055).
- **`target-counter()`** — typed content plus a per-page element map for the
  engine's two-pass resolution.
- **Approximate footnotes (horizontal single-column)** — `float: footnote`,
  `::footnote-call`/`::footnote-marker`, one line model shared by reservation
  and paint, reserved content space, and cumulative truncation to the band.
  Unsupported shapes use the bottom-margin fallback (vertical/flipped, RTL call
  anchoring, tiled, multi-column, block-level notes, author insets, rich note
  content, overflow/continuation, clip-window line cuts).
- **Arbitrary `@page` sizes** (`size: 210mm 14mm`) for band documents.
- **Vertical writing modes** — pagination, rotated/wrapped margin boxes and
  footnotes.
- Milestones: M1 (parse+CSSOM) → M3a (paint spike) → M3 (all boxes + style) →
  M4 (`string-set`). Measured native speed (the earlier Paged.js fallback was retired 2026-12-15).

### 2.7 Styled HTML overlay
- `scripts/webprint-overlay.sh` + `pdf/overlay.py`: render header/footer as
  arbitrary HTML/CSS **band** documents with the engine and merge into the
  margins; tokens `{page}/{pages}/{section}/{title}/{date}`; first-page override.
  Wired into `runtime/worker.py`.

### 2.8 Test suite
- `scripts/webprint-test.sh` runs `tests/run_all.py` in the build container
  (WebKit 6.0 env + xvfb). Modules: `render/` (native margin boxes, string-set,
  `@page` sizes, target pages, footnotes, vertical), `security/` (policy,
  network), `runtime/` (warm worker), `pdf/` (outline, destinations, overlay,
  postprocess + veraPDF). State: **22/22 modules pass** (2026-12-15,
  `WEBPRINT_STRICT_TESTS=1`, 69-patch 2.54.5 GTK4 engine; the Paged.js fallback
  and its differential module were removed), plus the mutation catalogue below.
- **All 16 margin boxes** are asserted geometrically by
  `tests/render/test_margin_boxes.py`: horizontal boxes and corners via
  `pdftotext -bbox` word coordinates (band, third, corner square, anchor per box
  name, and a `@page :first` corner override that must not leak to later pages);
  side boxes from a 100 dpi raster ink profile, because poppler's text extractor
  drops 90-degree-rotated text — the left/right margins must show exactly their
  corner blocks plus one block at 1/6, 1/2 and 5/6 of the content height.
- **Golden page baselines** (`tests/render/test_golden.py`, `tests/_golden.py`)
  pin whole-page 24x24 ink grids for the margin-box and footnote layouts.
  Regenerate after an intended visual change with
  `WEBPRINT_UPDATE_GOLDEN=1 python3 tests/render/test_golden.py` and review the
  baseline diff. Baselines are per-build (font rendering included).
- **CSS robustness** (`tests/render/test_css_fuzz.py`): seeded mutations of
  `@page` selectors, margin at-rule names and declaration values must never
  crash or hang the renderer, a curated invalid corpus must not paint, and a
  repeated render must be byte-stable in text. The corpus found a parser gap:
  `@top-left corner { … }` / `@top-left, @top-right { … }` were accepted and
  painted as `@top-left`. Patch 0056 rejects a non-empty margin at-rule prelude.
- **Python coverage** (`docs/test-coverage.md`, measured 2026-11-16): 64% over
  all 24 modules then present with child-process tracing (engine 89%, outline 92%,
  overlay 88%, postprocess 89%, stamp 99%, validate 99%, CLI 98%, worker 83%;
  **90% total**). `WEBPRINT_COVERAGE=1` makes the harness flush coverage before its
  intentional hard exit.
- **Mutation harness** (`tests/mutation/run_mutations.py`): each entry in
  `mutations.json` applies a semantic edit and requires the named test to fail;
  the JSON also lists the manual C++ mutations (`tests/mutation/cpp/README.md`)
  that need a rebuild. This replaces the ad-hoc plan-time mutation runs with a
  repeatable command (`--list`, `--only`, `--allow-survivors`).
- Remaining gaps are gated (shown as SKIP) and tracked in `patch_plan.md`
  (e.g. bwrap sandbox case needs host/CI privileges). `tests/security` and the
  WebKit-independent `tests/pdf` modules also run on GitHub-hosted runners.
- Test-only debug sink: `WEBPRINT_FOOTNOTE_DUMP=<path>` writes a
  `page reserved lineSpacing lines text` record per page with footnotes; it is
  operator-controlled and must never be exposed to document input.

## 3. How the new code is managed

**Application code** (`engine/`, `api/`, `runtime/`, `pdf/`, `scripts/`,
`benchmark/`, `tests/`) is plain files in this repository, tracked in git at
`git@github.com:zipreport/webprint.git`. `engine/webkit.lock` pins the fork
release consumed by the engine.

**The WebKit library fork is `zipreport/zwebkitgtk` (ZWebKitGTK).** Current state:

```
master                          integrated fork (2.54.5 base + delta)
webprint/paged-media-2.54       reviewable feature branch on 2.54.5
webkitgtk-2.54.5 (tag)/upstream pristine upstream base
zwebkitgtk-2.54.5-r2 (tag)      fork release (69 patches)
```

- Base = pristine `webkitgtk-2.54.5.tar.xz` (sha256 pinned), committed as the
  upstream snapshot and tagged `webkitgtk-2.54.5`. `zwebkitgtk/PIN` names the
  release; the fork tooling and patch series live under `zwebkitgtk/` in that repo.
- Our changes are **logical commits** (not one blob), so rebases and review are
  manageable. `zwebkitgtk/UPSTREAM.md` records the branch layout.
- The Docker toolchain (`zwebkitgtk:dev`) and the fork build tree remain in the
  zwebkitgtk checkout; the patch series `zwebkitgtk/patches/series/` (**69
  patches**) and the aggregated `zwebkitgtk/patches/webprint-paged-media-2.54.patch`
  (**52 files**) are kept as portable artifacts equivalent to the commits.

## 4. Upstream merge strategy (proposed)

Goal: keep our delta **small, isolated, and rebasable** so we can track WebKit
releases with bounded effort, and upstream what is generally useful.

1. **Git-based fork (done).** The fork is cloned from tag `webkitgtk-2.54.5`
   with the delta on `webprint/paged-media-2.54`; the patch series is generated
   from those logical commits. The tarball flow (`rebase.sh`) is the fallback.
2. **Keep the delta surgical.** Prefer additive files (`CSSMarginRule.*`,
   `StyleNamedStrings.*`); the only wide-reaching edits are
   `StyleRule.h`, `StyleComputedStyleBase.h`, and `CSSProperties.json` (regenerate
   the style system), plus localized parser/print changes. No refactors.
3. **Rebase cadence.** Track WebKitGTK stable tags (2.54.x → 2.56.x → …). Rebase
   `webprint/paged-media-2.54` onto the next tag; resolve conflicts in the ~10
   non-additive files; run the full test/benchmark suite; publish a rebase report.
   A scheduled CI job detects drift and runs the patch-application dry run.
4. **Upstream the standards-shaped parts.** `CSSMarginRule`/`CSSPageRule` group
   rule, `string-set`/`string()`, and the margin-box paint are spec-defined; propose
   them to WebKit (bugzilla) and add WPT cases. Smaller fork = cheaper rebases.
5. **CI in Docker.** Cached ccache image → build → paged-media fixtures (golden
   image + PDF-structural + text) → **Blink differential** (Chrome is the only
   other engine with native margin boxes) → veraPDF → security + perf gates.
6. **Patch hygiene.** Ship the `patches/series/` series (or `git format-patch`
   output) rather than an extracted tree; tag fork releases
   (`webprint-2.54.5-r1`) so engine and worker pin a known WebKit revision +
   patch series.
7. **Licensing.** WebCore is **LGPL-2.1** (some BSD/MIT). A modified fork imposes
   source-availability obligations on redistribution; track them before any
   commercial ship (dynamically link or isolate as needed).

### Feature split (landed)
The 69-patch series is grouped by concern rather than as one blob:
- **Page model** — margin at-rules, `CSSMarginRule`/`CSSPageRule`, cascade,
  named pages, `:nth()`/`:blank`, sizing and `vertical-align`.
- **Running content** — `string-set`/`string()` modes and
  `content: element(name)` (styled runs, images, boxes, positions, subtree).
- **Cross-references** — typed `target-counter()` and the per-page element map;
  patch 0069 makes pass 1 measure-only and reuses the loaded page for pass 2
  (showcase render CPU ~278 → ~194 ms, ~30%).
- **Footnotes** — parsing/pseudos, page-bottom area, call marker, reflow
  reservation, fit and margin layout.
- **Writing modes** — vertical margin boxes and vertical footnotes.
- **Engine fixes** — 2.54.x API adaptation, multicol height normalisation,
  margin-content hang, and page-declaration ordering.

## 5. Remaining work

- **True GCPM footnotes (XL track, `plans/013`).** Authorized 2026-11-13 and
  split into five gated phases: P0 gap fixtures, P1 `footnote-policy:
  line|block`, P2 rich note content, P3 notes that push body content, P4
  multi-column/tiled (needs its own go-ahead), P5 numbering/markers. Today's
  contract is the approximation documented under "Known limitations" below.
- **Full detached `content: element()` re-layout** — per-box layouts are in
  place (plans 010–012); a detached subtree re-layout remains open.
- **`target-counter()`** stays two-pass by design: forward references make a
  single-pass resolution circular.
- **Upstreaming is not a deliverable for this fork.** `docs/upstream-proposal.md`
  is kept as an optional artifact; project-owner licensing sign-off was recorded 2026-12-14 (external counsel review recommended where required).

### Known limitations (deferred)

- **Vertical margin boxes/footnotes** rotate with the page writing mode and wrap
  into lines/columns. Page content handles upright text, ruby and bidi; upright
  typography inside margin boxes is not implemented.
- **Footnotes are approximate (horizontal single-column), not true GCPM.** They
  reserve measured space, share one line model with the painter, and truncate to
  the reserved band. Vertical/flipped writing, RTL call anchoring, tiled pages,
  multi-column, block-level notes, author `left`/`right` insets, rich note
  content (images/bold runs), overflow/continuation and clip-window line cuts
  use the bottom-margin fallback or remain unsupported. Measured in plan 013 P0:
  inline styling and inline images in notes are kept (patches 0058/0060),
  author `left`/`right` insets stay in the reserved band (0059), and RTL call
  markers anchor at the note box's inline-start edge (0061), and
  `counter-reset: footnote` restarts numbering with `::footnote-marker` styling
  (0062), and `footnote-policy: auto|line|block` parses and reaches the note
  (0063). `line`/`block` are accepted but measured equivalent to `auto` in the
  current solver (it never splits a note that fits, and moves the call when it
  does not); a distinct behaviour needs the flow rework. Supported-shape notes
  do push body content (pinned by a page-spill test). Footnote calls are now real
  inline content (0064): the advance is reserved, so the marker no longer
  overlaps the following text, and RTL placement comes from layout. Pure-RTL note
  bodies are laid out right-to-left *and reserve their band* (0065 + 0066), with
  runs segmented by script so Latin words inside Arabic are not reversed.
  Multi-column bodies, tiled documents and mixed-direction notes keep every note
  word in the reserved band (all pinned as checks); what remains unsupported is
  a note inside a column-wise note area. Bidi ordering inside a mixed line is
  handled by level reordering (0068), so RTL notes are complete for the shapes
  we support. `line`/`block` are pinned by checks that keep the note with its
  call and lose no words; measured three ways, they cannot differ from `auto`
  in this model. The 8.5 mm bottom
  margin is a policy limit, not a geometric equality: at or above it the
  painter scales the whole note into the real band with no minimum scale, so
  all words are kept (a very long note may become unreadably small; the applied
  scale is logged). Below it the painter scales the first line into the band
  and truncates the trailing lines at the footer instead of relying on a clip
  (so those words are absent from the PDF text, not merely hidden). A supported
  note that exceeds its reserved band continues on later pages
  (`footnote-policy: auto`), up to four continuation parts, with the call on the
  first part only. A call that reservation pushes across a page boundary is
  non-convergent and keeps the fallback. `footnote-policy: line|block` is not
  implemented. Truncating one note does not skip the remaining notes on the
  page. Fallback notes are
  painted in the bottom margin and may overprint bottom margin boxes. Tiled and multi-column
  fallbacks are untested limitations: print forces one column
  (`RenderBlockFlow.cpp`) and wide content is clipped to one tile
  (`LocalFrameView.cpp`). See `plans/001-true-gcpm-footnotes.md`; the XL track
  that replaces this contract phase by phase is
  `plans/013-true-footnote-layout.md` (authorized 2026-11-13).
- **Fixed-height multi-column fragmentation.** The native engine neutralises a
  fixed `height`/`max-height` on multicol rules with visible overflow (inline
  `<style>`, linked CSS, and inline `style=` attributes) so the box fragments
  across pages. Explicit clipping (`overflow: hidden/clip/scroll/auto`) is
  preserved.
- **Full-suite CI on forks (F-03).** The self-hosted `build-test` job runs on
  pushes, manual runs, same-repository PRs, and fork PRs labelled
  `run-full-suite` (untrusted code is not run automatically on the runner).
  Until a runner is registered (`vars.WEBKIT_RUNNER_AVAILABLE` unset), the same
  job runs **manually** with `GTK4=ON ./scripts/ci-build-test.sh`: it builds the
  pinned image (`zwebkitgtk:2.54.5-gtk4-ON`), starts container `webkit-ci`
  with the worktree mounted at `/work`, installs the test tooling, and runs
  `tests/run_all.py` under xvfb. Requirements: Docker, a `zipreport/zwebkitgtk`
  checkout beside this worktree (`../zwebkitgtk`, or `ZWEBKITGTK_DIR`) with the
  verified tarball in `zwebkitgtk/cache`, and headroom for the WebKit build
  (`ninja -j8` peaks well above 8 GB; set `JOBS=2` on a memory-tight host).
  The build context must include the tarball — the repository root `.dockerignore`
  excludes source/build trees while keeping `zwebkitgtk/cache/` and patches. First full image run (2026-11-14): built the pinned
  image and passed **19/19 modules inside it**, with the golden baselines
  matching at zero cell delta; re-run after the footnote patches (0058–0060,
  60-patch series) stays 19/19. Also validated on a dedicated build host
  (a dedicated 16-core build host) over SSH on the 61-patch series: **19/19**, with the
  golden baselines matching at `max=0` except one cell at `max=1` (mean 0.0) —
  the tolerance absorbs cross-host rasterisation noise. That host keeps the built
  image, so follow-up runs skip the compile. Latest run (2026-11-16, 68-patch
  series, includes real footnote calls, RTL notes, both CLI modules and the
  engine/PDF unit modules): **24/24**,
  `footnotes: 51/51`, `footnote_gaps: 10 passed, 5 skipped` (the call-advance and
  multi-column/tiled cases now pass as checks), same single-cell golden delta.
  That first run also exposed a
  missing `python3-gi` in the tooling step (every engine-backed module died at
  `import gi`); the script and `setup-runtime.sh` now install `python3-gi`,
  `gir1.2-gtk-4.0` and `fonts-dejavu-core`.
  **WebKitGTK 2.54.5 run (2026-12-14, 68-patch rebased series):** image built
  from the new pin, **24/24** modules, `footnotes: 57/57`,
  `footnote_gaps: 11 passed, 4 skipped`, `postprocess: 12/12`, `golden: 4/4`
  (same single-cell tolerance), zero `FAIL` lines. The run also exposed a
  pypdf 7.4 break: it renamed `PdfWriter._ID` to `_file_identifiers`, so the
  `writer._ID` assignment became a no-op and PDF/A-2b failed clause 6.1.3
  (missing trailer `/ID`); `pdf/postprocess.py` now calls
  `generate_file_identifiers()` when present and the trailer `/ID` is pinned
  directly in `tests/pdf/test_postprocess.py`.
  The interactive dev container has been rebuilt at 2.54.5 (`/build/build254`;
  the old 2.54.1 build is kept at `/build/build254-2.54.1`).
  **Patch 0069 (target-counter measure-only pass + page reuse)** was verified
  locally on the 2.54.5 build: 24/24 modules at the time (the Paged.js fallback
  was since removed; now 22/22), target_pages 11/11. The clean 69-patch image
  was built and the full suite re-run against it (24/24 before fallback
  removal, 22/22 after; 0 FAIL lines) and published to GHCR:
  `ghcr.io/zipreport/zwebkitgtk:2.54.5-r2@sha256:47db51607ce55c0991b823bd63b7c9e2f7561baf307e808cca6ccada898d52c3`
  (pinned in `engine/webkit.lock`). WebPrint CI now pulls that image digest by
  default (`WEBPRINT_SKIP_BUILD=1`), checking out public `pyzwebkitgtk` for the
  bindings. Note: the GHCR org package visibility must be set to public in the
  GitHub UI for anonymous pulls.

## 6. How to run (quick reference)

```
# build the ZWebKitGTK fork (Docker); GTK4=ON builds the 6.0 ABI we use
(cd ../zwebkitgtk/zwebkitgtk && GTK4=ON ./build.sh)
# render (container, from-source 6.0)
./scripts/webprint6.sh render page.html -o out.pdf [--js]
# styled header/footer overlay
./scripts/webprint-overlay.sh page.html out.pdf header.html footer.html
# post-process (metadata/outline/PDF-A) + validate
./scripts/webprint-pdf.sh apply in.pdf -o out.pdf --source-html page.html --outline auto --pdfa 2b
./scripts/webprint-validate.sh out.pdf --flavour 2b
# warm worker
WEBPRINT_ENTRY=/work/runtime/worker.py ./scripts/webprint6.sh --jobs jobs.json \
  --overlay-header header.html --overlay-footer footer.html
# untrusted content: render with no network (bwrap --unshare-net)
./scripts/webprint6-sandbox.sh render page.html -o out.pdf
# test suite (container + xvfb)
./scripts/webprint-test.sh
# CI job equivalent (pinned image build + full suite in container)
GTK4=ON ./scripts/ci-build-test.sh          # JOBS=2 on memory-constrained hosts
# mutation check: every listed edit must make its test fail
python3 tests/mutation/run_mutations.py
```
