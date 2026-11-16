# Test coverage (Python layer)

Measured 2026-11-16 on the 68-patch engine (2.54.1 GTK4, dev container).

## How to reproduce

The suite's `Checker` normally ends with `os._exit()` (GTK teardown crashes after
results are printed), which would discard coverage data. Set
`WEBPRINT_COVERAGE=1` to make it flush and save the collector first, and run each
module under its own `xvfb-run` (render modules need a display):

```sh
pip install coverage
for m in tests/pdf/test_overlay.py tests/render/test_footnotes.py ...; do
  xvfb-run -a python3 -m coverage run --append \
    --source=engine,pdf,api,runtime "$m"
done
python3 -m coverage report -m --include="engine/*,pdf/*,api/*,runtime/*"
```

## Result (10 modules: pdf, footnotes, target pages, page sizes, native paged, policy, worker)

| Module | Stmts | Miss | Cover |
|---|---|---|---|
| `engine/webkit_engine.py` | 723 | 154 | **79%** |
| `engine/target_counter.py` | 45 | 9 | 80% |
| `pdf/outline.py` | 80 | 6 | 92% |
| `pdf/stamp.py` | 70 | 4 | 94% |
| `pdf/overlay.py` | 148 | 49 | 67% |
| `pdf/postprocess.py` | 192 | 78 | 59% |
| `pdf/validate.py` | 74 | 31 | 58% |
| `api/webprint_render.py` | 53 | 53 | **0%** |
| `runtime/worker.py` | 186 | 186 | **0%** |
| **Total** | 1571 | 570 | **64%** |

The other nine modules (differential, Paged.js, vertical, perf, css/golden/
margin-box/gaps) were not included in this pass; they exercise the same engine
paths, so the true figure is somewhat higher.

## What the gaps mean

- **`api/webprint_render.py` 0%** — the CLI entry point is never exercised. Tests
  call `WebKitEngine`/`WebKitSession` directly, so flag parsing, `--json`, and
  the `--max-asset-mb` split added in this round are unverified end-to-end. A
  handful of `subprocess` CLI tests would cover it.
- **`runtime/worker.py` 0%** — the worker is spawned as a *process*, so the
  parent's collector cannot see it. Needs `COVERAGE_PROCESS_START` (or an
  in-process worker harness) to measure; the module is tested behaviourally by
  `tests/runtime/test_worker.py` (11 checks).
- **`pdf/postprocess.py` 59%** — the uncovered block is the PDF/A + Ghostscript
  pipeline and CLI paths (lines 234–289), not the metadata/outline logic.
- **`pdf/overlay.py` 67%** — band building and merge are covered; the uncovered
  tail is the `merge` CLI and option plumbing (184–220).
- **`pdf/validate.py` 58%** — veraPDF bootstrap/validation branches; the suite
  skips the veraPDF check when the tool is absent.
- **`engine/webkit_engine.py` 79%** — the largest absolute gap (154 statements).
  Most are error and edge branches (size limits, navigation, timeout, page-count
  failure) already covered behaviourally by `tests/security`, plus GTK/backend
  fallbacks that only fire on specific platforms.

## Suggested next

1. CLI tests for `api/webprint_render.py` (cheap, closes a 0% file).
2. `COVERAGE_PROCESS_START` wiring so `runtime/worker.py` is measurable.
3. Target the postprocess PDF/A block (234–289) with a fixture that forces the
   Ghostscript path.
4. Re-measure over all 19 modules and record the number here.
