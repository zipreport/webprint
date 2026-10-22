# WebPrint — status, code management, and upstream strategy

_Last updated: 2026-10-16. Companion to `webprint_implementation_plan.md`._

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
- `engine/webkit_engine.py`: headless **WebKitGTK** (now **6.0 / GTK4**) print path,
  vector **Skia/PDF**, embedded/subset fonts, selectable text. `WebKitSession`
  (reusable view) + `WebKitEngine`. Security policy; `--paged` (Paged.js) fallback.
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

### 2.5 PDF post-processing + validation (`pdf/`)
- `outline.py`, `postprocess.py` (Info metadata, nested bookmarks, **PDF/A-2b/3b**
  via Ghostscript + `PDFA_def.ps`, verified by **veraPDF PASS**), `validate.py`
  (veraPDF), `overlay.py` (styled header/footer bands).

### 2.6 Native paged media — the WebKit fork (the core deliverable)
Implemented **in WebKit** (WebCore/WebKitGTK **2.54.1**; 2.52.6 support dropped), JS off, no polyfill:
- **`@page` margin boxes** — all 16 (`@top-*`, `@bottom-*`, corners, rotated
  left/right), `counter(page)`/`counter(pages)`, per-box `font-size`/`color`,
  `:first`/`:left`/`:right`, and margin-box-only `@page` rules. Exposed in the
  CSSOM as `CSSPageRule.cssRules` → `CSSMarginRule` (`name`, `style`).
  **Not** implemented: named pages (`page: name`) and `:blank`/`:nth()`
  (tracked in `patch_plan.md`). The `:first`/`:left`/`:right` cascade is
  resolved per box name (no overprint).
- **`string-set` / `string()`** running content — new computed type
  `Style::NamedStrings`, per-page resolution from element `content()`.
- **Arbitrary `@page` sizes** (`size: 210mm 14mm`) for band documents.
- Milestones: M1 (parse+CSSOM) → M3a (paint spike) → M3 (all boxes + style) →
  M4 (`string-set`). Measured ~2.7x faster than Paged.js, native speed.

### 2.7 Styled HTML overlay
- `scripts/webprint-overlay.sh` + `pdf/overlay.py`: render header/footer as
  arbitrary HTML/CSS **band** documents with the engine and merge into the
  margins; tokens `{page}/{pages}/{section}/{title}/{date}`; first-page override.
  Wired into `runtime/worker.py`.

### 2.8 Test suite
- `scripts/webprint-test.sh` runs `tests/run_all.py` in the build container
  (WebKit 6.0 env + xvfb). Modules: `render/` (native margin boxes, string-set,
  `@page` sizes, Paged.js), `security/` (policy, network), `runtime/` (warm
  worker), `pdf/` (outline, overlay, postprocess + veraPDF). State: 9/9 modules.
- Remaining gaps are gated (shown as SKIP) and tracked in `patch_plan.md`
  (e.g. `:first` margin-box cascade = H7; bwrap sandbox case needs host/CI
  privileges).

## 3. How the new code is managed

**Application code** (`engine/`, `api/`, `runtime/`, `pdf/`, `scripts/`,
`benchmark/`, `tests/`) is plain files in this repository. **This repository is
not currently under git** (a follow-up should move it into its own repo).

**The WebKit fork is a git repository:**
`git@github.com:zipreport/zwebkitgtk.git` (**private**). History:

```
06d163d0  css: string-set / string() running content
2644b542  css,print: native @page margin boxes (parse -> CSSOM -> paint)
77f91282  WebKitGTK 2.52.6 (upstream base for the WebPrint fork)   [tag: webkitgtk-2.52.6]
                                                                    [tag: webprint-2.52.6-r1]
```

- Base = pristine `webkitgtk-2.52.6.tar.xz` (sha256 pinned), committed as the
  upstream snapshot and tagged `webkitgtk-2.52.6`.
- Our changes are **two logical commits** on `master` (not one blob), so rebases
  and review are manageable.
- The Docker toolchain (`zwebkitgtk:dev`) and the in-tree build remain; the
  tarball patch `patches/webprint-paged-media.patch`
  (`patches/MANIFEST.txt`, **31 files / ~1.4k lines**) is kept as a portable
  artifact equivalent to the two commits.

## 4. Upstream merge strategy (proposed)

Goal: keep our delta **small, isolated, and rebasable** so we can track WebKit
releases with bounded effort, and upstream what is generally useful.

1. **Move to a git-based fork.** `git clone` WebKit at tag `webkitgtk-2.52.6`,
   create branch `webprint/paged-media`, and land the change set as **logical
   commits** (see the split below). Derive them from the generated patch; the
   tarball flow becomes a fallback only.
2. **Keep the delta surgical.** Prefer additive files (`CSSMarginRule.*`,
   `StyleNamedStrings.*`); the only wide-reaching edits are
   `StyleRule.h`, `StyleComputedStyleBase.h`, and `CSSProperties.json` (regenerate
   the style system), plus localized parser/print changes. No refactors.
3. **Rebase cadence.** Track WebKitGTK stable tags (2.52.x → 2.54.x → …). Rebase
   `webprint/paged-media` onto the next tag; resolve conflicts in the ~10
   non-additive files; run the full test/benchmark suite; publish a rebase report.
   A scheduled CI job does this and opens a PR on the fork.
4. **Upstream the standards-shaped parts.** `CSSMarginRule`/`CSSPageRule` group
   rule, `string-set`/`string()`, and the margin-box paint are spec-defined; propose
   them to WebKit (bugzilla) and add WPT cases. Smaller fork = cheaper rebases.
5. **CI in Docker.** Cached ccache image → build → paged-media fixtures (golden
   image + PDF-structural + text) → **Blink differential** (Chrome is the only
   other engine with native margin boxes) → veraPDF → security + perf gates.
6. **Patch hygiene.** Ship `git format-patch` output rather than an extracted
   tree; tag fork releases (`webprint-2.52.6-r1`) so engine and worker pin a
   known WebKit revision + patch series.
7. **Licensing.** WebCore is **LGPL-2.1** (some BSD/MIT). A modified fork imposes
   source-availability obligations on redistribution; track them before any
   commercial ship (dynamically link or isolate as needed).

### Commit split (landed)
- `2644b542` **css,print: native @page margin boxes** — `@page` margin at-rules →
  `StyleRuleMargin`, `StyleRulePage : StyleRuleGroup`, `CSSMarginRule`,
  `CSSPageRule : CSSGroupingRule`; plus `PrintContext::marginBoxesForPage` and
  `WebPrintOperationGtk` paint (all 16 boxes, counters, font/color).
- `06d163d0` **css: string-set / string() running content** — `Style::NamedStrings`,
  the `string-set` property, the `string()` function/keyword, and per-page
  resolution in `PrintContext`.

## 5. Remaining work

- **`content: element()` box transplant** — a running element that fits the margin
  box is painted as its real render subtree (backgrounds, gradients,
  background images, borders, text, inline images, transforms). Wider elements
  fall back to captured geometry/flow wrapping (text, backgrounds, borders,
  `<br>`); re-layout at the box width is the remaining step for wide content.
- **Warm workers** re-apply per-render page sizes and render overlay bands
  in-session (no dedicated process). `--paged` works with an explicit
  `base_uri`; inline `style=` multicol heights are normalised.
- **`target-counter()`** stays two-pass: forward references make a true
  single-pass resolution circular.
- **CI + rebase automation**, WPT/upstream proposals, licensing sign-off.

### Known limitations (deferred)

- **Vertical margin boxes/footnotes** rotate with the page writing mode and wrap
  into lines/columns. Page content handles upright text, ruby and bidi; upright
  typography inside margin boxes is not implemented.
- **Footnotes** are painted in the bottom page margin (above the footer) and do
  not change content pagination; long notes shrink and fall back to upward
  overlap rather than continuing onto the next page.
- **Fixed-height multi-column fragmentation.** The native engine neutralises a
  fixed `height`/`max-height` on multicol rules with visible overflow (inline
  `<style>`, linked CSS, and inline `style=` attributes) so the box fragments
  across pages. Explicit clipping (`overflow: hidden/clip/scroll/auto`) is
  preserved.
- **Full-suite CI on forks (F-03).** The self-hosted `build-test` job runs on
  pushes, manual runs, same-repository PRs, and fork PRs labelled
  `run-full-suite` (untrusted code is not run automatically on the runner).

## 6. How to run (quick reference)

```
# build the WebKit fork (Docker); GTK4=ON builds the 6.0 ABI we use
cd engine/webkit-fork && GTK4=ON ./build.sh
# render (container, from-source 6.0)
./scripts/webprint6.sh render page.html -o out.pdf [--paged]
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
```
