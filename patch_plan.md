# WebPrint — prioritized patch plan (from the adversarial review)

Companion to the adversarial review. Priorities: **P0** = correctness/security
blocker, **P1** = high, **P2** = medium, **P3** = low / hardening.
`[v]` = defect re-confirmed in source during review.

Each item names its area, the change, and the test that proves the fix.

## P0 — blockers

### C1 `[v]` Warm worker freezes `bundle_root` from the first job
- Area: `engine/webkit_engine.py`, `runtime/worker.py`
- Change: recompute `bundle_root` on every `render()` when no `base_uri` is
  given (reset, don't keep the first); expose `blocked_assets` so a job fails
  loudly instead of emitting a blank page.
- Test: `tests/runtime/test_worker.py::test_jobs_in_different_dirs`.

### C2 `[v]` `@page` containing only margin boxes is dropped  — **done**
- Area: fork `Source/WebCore/style/PageRuleCollector.cpp` (`properties()->isEmpty()` filter)
- Change: collect page rules that carry margin child-rules even when they have
  no page declarations; apply the empty-properties filter only to the declaration
  list.
- Test: `tests/render/test_native_paged.py::test_margin_box_without_declarations`
  (fixture relies on the rebuilt fork).

### H1 `[v]` "No network" is enforced on the primary run path  — **done (wrapper)**
- Area: `scripts/webprint6.sh`, CI
- Change: make `--unshare-net` mandatory for untrusted content (wrap the Docker
  exec in the bwrap sandbox or run the container with `--network=none`); stop
  setting `WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1` on the content path.
- Test: `tests/security/test_network_isolation.py` (assert subresource egress is
  blocked on the *documented* path; require exit code 0).

### H2 `[v]` Security/render/pdf test suites cannot run (Gtk 3.0 vs 4.0)
- Area: `tests/**`
- Change: `gi.require_version("Gtk","4.0")`; add a single runner; make
  assertions structural (assert render succeeded; inspect print output, not
  iframes); require return codes.
- Test: the suite itself (`scripts/webprint-test.sh`).

## P1 — high

### H3 `[v]` Overlay `{section}`/`{title}` tokens are dead
- Area: `pdf/overlay.py`
- Change: call `stamp.section_map` (not `outline.section_map`); narrow the
  `except`; set `title` before assignment.
- Test: `tests/pdf/test_overlay.py::test_section_and_title_tokens`.

### H4 `[v]` Overlay geometry snaps to the nearest named size
- Area: `pdf/overlay.py`
- Change: derive band width from the real content MediaBox (all pages, not just
  page 0) and render bands at exactly that size.
- Test: `tests/pdf/test_overlay.py::test_landscape_and_custom_geometry`.

### H5 `[v]` Bookmark/`{section}` mapping uses first text occurrence
- Area: `pdf/outline.py`
- Change: assign pages with a monotonic document-order cursor (a heading can
  only match at or after the previous heading's page).
- Test: `tests/pdf/test_outline.py::test_toc_does_not_steal_headings`.

### H6 Render timeout does not abort the load/print
- Area: `engine/webkit_engine.py`
- Change: on timeout call `stop_loading()`, cancel the `PrintOperation` and
  force-close the view; ensure no partial output is returned.
- Test: `tests/security/test_policy.py::test_timeout_aborts`.

### H7 `[v]` Margin-box cascade not resolved → overprint  — **done**
- Area: fork `page/PrintContext.cpp`, `WebPrintOperationGtk.cpp`
- Change: merge matched boxes by name (specificity/page-pseudo order) and paint
  once per box.
- Test: `tests/render/test_native_paged.py::test_first_page_override_single_box`.

### H8 Per-page full render-tree walk for `string-set`  — **done**
- Area: fork `page/PrintContext.cpp`
- Change: single bounded prepass producing per-page snapshots; early-out when
  the document has no `string-set`.
- Test: `tests/render/test_native_paged.py::test_large_doc_print_time` (loose bound).

## P2 — medium

- **M1** Named pages unimplemented (`PageRuleCollector::pageName`) — **resolved:
  dropped from docs** (feature deferred; named `@page` is skipped, not
  mis-applied).
- **M2 `[v]`** `parse_page_css` margin hijacked by nested margin at-rules —
  strip nested blocks before matching; test `test_page_sizes.py::test_margin_box_margin_ignored`.
- **M3 `[v]`** `parse_page_css` treats `@page name {}` as base — skip non-colon
  named heads; test `test_page_sizes.py::test_named_page_size_not_applied`.
- **M4** External/linked CSS `@page` ignored — **done** (linked local
  stylesheets parsed); `test_page_sizes.py::linked stylesheet`.
- **M5** Overlay bands overlap content when band mm > `@page` margin — **done**
  (emits a warning when the content margin is known); test `test_overlay.py::test_band_larger_than_margin`.
- **M6** Overlay `merge` drops content metadata/outline — copy them; test
  `test_overlay.py::test_merge_preserves_outline`.
- **M7** Ghostscript `-dNOSAFER` + `%` in `-sOutputFile` — drop NOSAFER, pass an
  fd/sanitize path; test `test_postprocess.py::test_output_path_with_percent`.
- **M8** Encrypted input aborts the whole batch — detect and fail per job; test
  `test_postprocess.py::test_encrypted_input_rejected`.
- **M9** `stamp.py` `str.format` raises on literal braces/unknown tokens — safe
  substitution; test `test_postprocess.py::test_stamp_literal_brace`.
- **CI** — `.github/workflows/ci.yml` + `scripts/ci-build-test.sh` (lint +
  WebKit-independent PDF tests on hosted runners; full build+suite on a
  self-hosted runner).
- **M10/M11** Paged fallback timer unreachable / leaked GLib source — **done**
  (fallback scheduled before the hard timeout; source removed in `finally`).
- **M14** Margin text via serialized-string substitution (quote stripping) —
  **done** (tokenizer); covered by `test_native_paged.py` text.
- **M15** Margin geometry wrong for scale≠1 — **scale fixed** (undo `m_scale`
  for fixed placement). Rotated (landscape) / N-up placement still uses
  portrait geometry — deferred (needs a rotated-coordinate model).

## P3 — low / hardening

- `WebPrintPagedMedia` runtime flag (plan claims one); WPT-style fixtures.
- Shared `content` parser now accepts `string()` for all elements — gate to
  page context.
- `cssLengthToPx` numeric-only / `inf` overflow; `cssColorValue` rgb-only.
- Vendored `paged.polyfill.js` pinned by sha256 and verified at load — **done**.
- `script-message-received` handshake: verify frame/origin before printing —
  deferred (GTK4 gives no reliable caller frame here).
- Output URI percent-encoded; overlay band scratch dirs removed — **done**.
- Per-job error isolation + machine-readable resume list in the worker — **done**.
- bwrap sandbox wrapper (`webprint6-sandbox.sh`) added — **done**; deeper
  hardening (`--unshare-user`, `--cap-drop ALL`, seccomp) still open.
- Global `WebContext.get_default()` scheme registration → single dispatcher
  routed to the active session — **done**.

## Native paged-media conformance (block 1)

Done (fork, both 2.52.6 and 2.54.1 lines, each with render tests):
- `string(name, first|start|last)` with `first` default, resolved from
  per-page assignment order; `counter(pages)` = document total.
- Margin-box `font-family`/`font-weight`; margin-box-only `@page` (C2);
  `:first`/`:left`/`:right` cascade (H7); literal-content-safe rendering (M14).

Not done — each is a separate, larger piece of work:
- **`position: running()` / `element()`** — **done on the 2.52.6 line**:
  `position: running(NAME)` is translated to `string-set: NAME content()` and
  `content: element(NAME)` resolves like `string(NAME)`. Approximation: the
  element is not removed from the normal flow (it also renders inline). The
  2.54.1 forward line does not yet have it.
- **Differential harness** — `tests/differential/` compares native vs the
  vendored Paged.js for margin boxes, counters, running strings and geometry.
  Paged.js does not move running elements to the margin, so that one is
  native-only.
- **Named pages** (`page: name`) — needs the `page` property resolved through
  fragmentation to a page index (PageRuleCollector::pageName).
- **`@page :blank` / `:nth(An+B)`** — **done** (parsed + matched; blankness
  computed once per print).
- **Footnotes (`float: footnote`) and `target-counter` cross-references** —
  layout-level features; not in upstream WebKit.
- **Full margin-box box model** — **done**: region-based thirds, `text-align`
  within a region, `vertical-align` within the band, and clipping. Sizing
  precedence (min/max width) remains.
- **`target-counter`** — **Phase 1 done** (id -> page map, tested);
  **Phase 2 done** (typed `TargetCounter` content item + parser + CSS/Style
  conversion; renders a placeholder). **Phase 3 blocked**: resolution needs a
  second layout pass with page-rect recomputation, which lives in the GTK
  print orchestration outside `WebPrintOperationGtk` (the content renderer is
  created during layout, before pagination). Sound fallback: an engine-level
  two-pass (render once with the id->page dump, inject the numbers, re-render).
  Blocked-by-architecture notes: it is element content
  (`a::after { content: target-counter(attr(href), page) }`) and page numbers
  are only known after layout/print; resolving it needs a post-layout
  cross-reference pass hooked into line layout. The native path only resolves
  `@page` margin content, so it cannot be done soundly here. Requires either a
  two-pass engine rewrite or real WebKit layout integration.
- **Landscape/N-up margin geometry** — **done for landscape** (engine orientation
  + 2.54.1 paint; validated vs Paged.js). N-up (multiple pages per sheet) still
  uses per-page geometry. with a landscape page
  setup the content renders landscape but margin boxes do not paint (the
  margin-block coordinate origin is off after `prepareContextToDraw`); needs a
  rotated-coordinate model. A speculative paper-dim swap did not fix it and was
  reverted. Engine orientation wiring also reverted (half-feature).
- **`WebPrintPagedMedia` runtime flag** and gating `string()` to page context —
  **done** (setting default on; `string()` only parses in Page/Margin rules).
- **Named pages** — **done**: `Style::PageName` computed type + `consumePageName`,
  per-page name mapping in `PrintContext`; `@page <name>` applies.

## Feature → test matrix

| feature | test |
|---|---|
| engine CLI render | `tests/render/test_paged_fallback.py`, `tests/render/test_page_sizes.py` |
| native margin boxes (parse→CSSOM→paint) | `tests/render/test_native_paged.py` |
| `string-set`/`string()` running content | `tests/render/test_native_paged.py` |
| arbitrary `@page` sizes | `tests/render/test_page_sizes.py` |
| security policy (JS/traversal/size/nav/timeout) | `tests/security/test_policy.py` |
| network isolation | `tests/security/test_network_isolation.py` |
| warm worker reuse/recycling | `tests/runtime/test_worker.py` |
| outline/bookmarks + metadata | `tests/pdf/test_outline.py`, `tests/pdf/test_postprocess.py` |
| PDF/A + veraPDF | `tests/pdf/test_postprocess.py` |
| styled overlay bands/tokens | `tests/pdf/test_overlay.py` |
