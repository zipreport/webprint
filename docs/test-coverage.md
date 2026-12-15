# Test coverage (Python layer)

Measured 2026-11-16 on the 68-patch engine (2.54.1 GTK4, dev container), across
all 24 test modules at the time (the Paged.js fallback and differential modules
were later removed; see the note below), with child-process tracing enabled.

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
| `engine/webkit_engine.py` | 723 | 77 | **89%** |
| `engine/target_counter.py` | 45 | 0 | **100%** |
| `pdf/outline.py` | 80 | 6 | 92% |
| `pdf/overlay.py` | 148 | 18 | 88% |
| `pdf/postprocess.py` | 192 | 21 | 89% |
| `pdf/stamp.py` | 70 | 1 | 99% |
| `pdf/validate.py` | 74 | 1 | **99%** |
| `api/webprint_render.py` | 53 | 1 | **98%** |
| `runtime/worker.py` | 186 | 32 | 83% |
| **Total** | 1571 | 157 | **90%** |

## History

| Round | Total | What changed |
|---|---|---|
| first | 64% | 10 modules, no child tracing |
| second | 87% | CLI tests + `COVERAGE_PROCESS_START` |
| third | **90%** | unit tests for `validate`, `target_counter`, engine helpers |

## What closed the last gaps

- **`pdf/validate.py` 58% → 99%** (`tests/pdf/test_validate.py`): a fake `java`
  exercises compliant/non-compliant parsing, a report with no
  `validationReport`, invalid output, a non-executable `java`, non-numeric rule
  counts, availability, and the CLI's three exit codes plus `--json`.
- **`engine/target_counter.py` 80% → 100%**
  (`tests/pdf/test_target_counter_unit.py`): detection (including the
  unsupported literal form), pseudo discovery, page-map parsing with malformed
  lines and a missing file, anchor dedupe, override building.
- **`engine/webkit_engine.py` 88% → 89%**
  (`tests/engine/test_engine_units.py`): `@page` discovery with linked/missing
  stylesheets, orientation, multicol normalisation (inline and stylesheet, with
  clipping preserved), policy/result accessors, CSS block helpers, the pinned
  a request arriving with no active session.

## What remains (all deliberate)

- **`engine/webkit_engine.py` 89% (77 statements)** — error and platform paths:
  load failures and timeouts in the asynchronous wait, dead-session recovery,
  GTK setting fallbacks (`AttributeError`/`TypeError`), and the final
  `return 2` guard in the CLI. These are covered behaviourally by
  `tests/security` and by fault injection only where it is safe.
- **`runtime/worker.py` 83% (32 statements)** — recycling/limit branches and
  the signal/exit paths; the behavioural checks in `tests/runtime/test_worker.py`
  drive the worker as a process.
- **`pdf/postprocess.py` 89%** — Ghostscript failure branches and CLI guards.
- **`__main__` guards** (`validate.py:107`, `webprint_render.py:86`,
  `stamp.py:68`) — unreachable when the modules are imported by the suite.

## Notes

- Coverage is not a gate: the suite is gated on behaviour, including a 15-entry
  mutation catalogue that proves the tests can fail.
- Re-run the command above after adding modules; the numbers move with the
  module list because `tests/run_all.py` discovers by glob. The bindings now
  live in the separate `pyzwebkitgtk` project; this measurement predates both
  that move and the Paged.js fallback removal (current suite: 22 modules).
