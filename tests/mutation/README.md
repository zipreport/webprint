# Mutation (falsifiability) checks

Two things live here:

- `run_mutations.py` + `mutations.json` — automatic, Python-layer mutations.
- `cpp/README.md` — the fork-delta mutations that need a WebKit rebuild.

## Run

```sh
# inside the runtime environment (same as tests/run_all.py; e.g. webkit-dev container)
python3 tests/mutation/run_mutations.py --list
python3 tests/mutation/run_mutations.py
```

Each entry names a file, a `find`/`replace` pair that must match exactly once,
and the test that must fail. The runner restores the file in a `finally` block
and re-reads it to confirm the restore, so an interrupted run cannot leave a
mutation behind.

Exit codes: 0 when every mutation behaved as declared, 1 when one survived or a
baseline run failed.

`--allow-survivors` is for exploration: it reports survivors without failing,
which is how the two gaps in this catalogue were found (a survivor means the
suite does not actually pin that behaviour).

## Layout

```
mutations.json        automatic mutations (kind defaults to python)
run_mutations.py      applies/runs/restores, reports caught vs survived
cpp/README.md         manual C++ mutations (rebuild required)
```

## Adding an entry

1. Pick a behaviour a test claims to protect.
2. Make the smallest edit that changes it (`find` must be unique).
3. Run `--only <name>`; the test must fail.
4. If it passes, either the test is too weak (fix the test) or the catalogue
   entry is documenting a real gap (`"expect": "survives"` + a note).
5. For C++-side behaviour, add a section to `cpp/README.md` instead.
