#!/usr/bin/env python3
"""Mutation runner: prove the suite would notice a real regression.

Each entry in ``mutations.json`` names a small, semantic edit to production
code and the test module that must fail because of it. The runner applies the
edit, runs the test, restores the file, and reports whether the mutation was
*caught* (test failed) or *survived* (test still passed, i.e. the suite does not
actually pin that behaviour).

Why this exists: the plans referenced mutation runs that were done by hand, so
nothing re-verified them after later refactors. This makes falsifiability a
repeatable command.

Usage::

    python3 tests/mutation/run_mutations.py                # all Python mutations
    python3 tests/mutation/run_mutations.py --list
    python3 tests/mutation/run_mutations.py --only outline-toc-cursor
    python3 tests/mutation/run_mutations.py --allow-survivors   # exploratory

Run it in the same environment as the suite (the render tests need the WebKit
runtime: use scripts/webprint-test.sh's env or the build container). C++
mutations need a rebuild and are described in ``cpp/README.md``; they are
listed but not executed here.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MANIFEST = os.path.join(HERE, "mutations.json")


def load_manifest():
    with open(MANIFEST, encoding="utf-8") as f:
        return json.load(f)["mutations"]


def run_test(path, python, timeout, extra_env=None):
    env = dict(os.environ)
    env.update(extra_env or {})
    proc = subprocess.run([python, path], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=timeout)
    return proc.returncode, proc.stdout + proc.stderr


def apply_mutation(entry):
    path = os.path.join(ROOT, entry["file"])
    with open(path, "r", encoding="utf-8") as f:
        original = f.read()
    found = original.count(entry["find"])
    if found != 1:
        raise SystemExit(
            f"mutation {entry['name']}: expected exactly one match for "
            f"'find' in {entry['file']}, found {found}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(original.replace(entry["find"], entry["replace"], 1))
    return path, original


def restore(path, original):
    with open(path, "w", encoding="utf-8") as f:
        f.write(original)
    with open(path, "r", encoding="utf-8") as f:
        if f.read() != original:
            raise SystemExit(f"failed to restore {path}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="run_mutations")
    ap.add_argument("--list", action="store_true", help="list mutations and exit")
    ap.add_argument("--only", default=None, help="run one mutation by name")
    ap.add_argument("--python", default=sys.executable, help="interpreter for tests")
    ap.add_argument("--timeout", type=int, default=900, help="per-test timeout (s)")
    ap.add_argument("--allow-survivors", action="store_true",
                    help="exit 0 even when a mutation is not caught")
    ap.add_argument("--skip-baseline", action="store_true",
                    help="do not first confirm the test passes unmutated")
    args = ap.parse_args(argv)

    entries = load_manifest()
    if args.only:
        entries = [e for e in entries if e["name"] == args.only]
        if not entries:
            sys.exit(f"no mutation named {args.only!r}")

    if args.list:
        for e in entries:
            flag = "cpp (manual)" if e.get("kind") == "cpp" else e["test"]
            print(f"{e['name']:38s} {e['file']:26s} {flag}")
            if e.get("note"):
                print(f"    {e['note']}")
        return 0

    results = []
    for e in entries:
        name = e["name"]
        if e.get("kind") == "cpp":
            print(f"MANUAL  {name}  (C++: see tests/mutation/cpp/README.md)")
            results.append((name, "manual"))
            continue

        print(f"\n=== {name} ===")
        print(f"    {e['file']}: {e['find'].strip()[:60]!r} -> {e['replace'].strip()[:60]!r}")
        test_path = os.path.join(ROOT, e["test"])

        if not args.skip_baseline:
            rc, out = run_test(test_path, args.python, args.timeout, e.get("env"))
            if rc != 0:
                print(f"    BASELINE FAIL: {e['test']} does not pass unmutated")
                print("\n".join(out.strip().splitlines()[-8:]))
                results.append((name, "baseline-fail"))
                continue

        path, original = apply_mutation(e)
        try:
            rc, out = run_test(test_path, args.python, args.timeout, e.get("env"))
        finally:
            restore(path, original)

        caught = rc != 0
        expected = e.get("expect", "caught")
        ok = (caught and expected == "caught") or (not caught and expected == "survives")
        if caught:
            print(f"    caught by {e['test']}")
        elif expected == "survives":
            print(f"    survived (known gap): {e.get('note', '')}")
        else:
            print(f"    SURVIVED: {e['test']} still passes")
            print("\n".join(out.strip().splitlines()[-6:]))
        results.append((name, "ok" if ok else "failed"))

    print("\n================ MUTATION SUMMARY ================")
    for name, status in results:
        print(f"{status.upper():14s} {name}")
    bad = [r for r in results if r[1] in ("failed", "baseline-fail")]
    if bad and not args.allow_survivors:
        print(f"\n{len(bad)} mutation(s) not caught: the tests do not pin that behaviour")
        return 1
    print(f"\n{len(results) - len(bad)}/{len(results)} mutations behaved as expected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
