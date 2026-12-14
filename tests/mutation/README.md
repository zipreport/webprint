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

### C++ mutations (`--with-cpp`)

These apply a patch to the fork source, rebuild, run the test, revert the patch,
verify the tree is restored, and rebuild the clean tree. Two environment
variables are required because only the operator knows the build:

```sh
# run inside the build container so the test sees the built engine.
# The source tree follows the pinned WebKitGTK version in engine/webkit.lock.
docker exec -w /work \
  -e WEBPRINT_FORK_SRC=/build/webkitgtk-$(sed -n 's/^WEBKIT_VERSION=//p' engine/webkit.lock) \
  -e WEBPRINT_BUILD_CMD='ninja -C /build/build254 -j3' \
  <runtime env...> webkit-dev xvfb-run -a \
  python3 tests/mutation/run_mutations.py --with-cpp --only cpp-running-element-reflow
```

The two rebuilds are the cost: each mutation recompiles the touched translation
unit and relinks `libwebkitgtk`. Run them when the build container is warm, not
on every commit.

Exit codes: 0 when every mutation behaved as declared, 1 when one survived or a
baseline run failed.

`--check-patches` verifies that every C++ mutation patch still applies, without
rebuilding (only `WEBPRINT_FORK_SRC` is needed). Run it after touching the patched
code: a stale patch shows up as `STALE`, which the full run otherwise reports as
a failed mutation an hour later. This is how the 0064–0068 refactors were caught
invalidating four entries.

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
