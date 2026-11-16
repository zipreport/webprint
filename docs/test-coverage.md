# Test coverage (Python layer)

Measured 2026-11-16 on the 68-patch engine (2.54.1 GTK4, dev container), across
**all 21 test modules**, with child-process tracing enabled.

## How to reproduce

The harness ends with `os._exit()` (GTK teardown crashes after results are
printed), which would discard coverage data — `WEBPRINT_COVERAGE=1` makes it flush
and save first. Several paths (the CLI, the worker) run as **child processes**, so
`COVERAGE_PROCESS_START` is required or those files read 0%:

```sh
cat > .coveragerc <<'EOF'
[run]
parallel = True
source = engine,pdf,api,runtime
EOF

export COVERAGE_PROCESS_START=$PWD/.coveragerc WEBPRINT_COVERAGE=1
for m in tests/*/test_*.py; do
  xvfb-run -a python3 -m coverage run --parallel-mode \
    --source=engine,pdf,api,runtime "$m"
done
python3 -m coverage combine
python3 -m coverage report -m --include="engine/*,pdf/*,api/*,runtime/*"
```

## Result

| Module | Stmts | Miss | Cover |
|---|---|---|---|
| `engine/webkit_engine.py` | 723 | 87 | **88%** |
| `engine/target_counter.py` | 45 | 9 | 80% |
| `pdf/outline.py` | 80 | 6 | 92% |
| `pdf/overlay.py` | 148 | 18 | 88% |
| `pdf/postprocess.py` | 192 | 21 | 89% |
| `pdf/stamp.py` | 70 | 1 | 99% |
| `pdf/validate.py` | 74 | 31 | 58% |
| `api/webprint_render.py` | 53 | 1 | **98%** |
| `runtime/worker.py` | 186 | 32 | **83%** |
| **Total** | 1571 | 206 | **87%** |

## What closed the earlier 64%

- **CLI tests** (`tests/cli/test_render_cli.py`, `test_pdf_cli.py`): the render and
  PDF command surfaces were at 0%. They now cover flags, `--json`, `--repeat`,
  `--page-size`, the `--max-doc-mb` / `--max-asset-mb` split, the segment builder,
  PDF/A selection, stamp options, and both error exits. `api/webprint_render.py`
  0% → **98%**, `pdf/postprocess.py` 59% → **89%**.
- **Child-process tracing** (`COVERAGE_PROCESS_START` + parallel mode): the worker
  runs as a subprocess, so the parent collector could not see it.
  `runtime/worker.py` 0% → **83%**.

## Remaining gaps (all deliberate)

- **`pdf/validate.py` 58%** — the veraPDF bootstrap/validation branches. The suite
  skips the validation check when the tool is absent; `scripts/bootstrap-verapdf.sh`
  installs it in CI, so this is an environment gap, not missing tests.
- **`engine/target_counter.py` 80%** — 9 statements in counter-mode fallbacks.
- **`engine/webkit_engine.py` 88%** — 87 statements, mostly error/edge branches
  (size limits, navigation, timeout, page-count failure) that `tests/security`
  covers behaviourally, plus platform-specific GTK fallbacks.

## Notes

- Coverage is not a gate: the suite is gated on behaviour (including a 15-entry
  mutation catalogue that proves the tests can fail).
- Re-run the command above after adding modules; the numbers move with the
  module list because `tests/run_all.py` discovers by glob.
