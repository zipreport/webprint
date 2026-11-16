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


def cpp_config():
    """(source root, build command) for C++ mutations, from the environment."""
    src = os.environ.get("WEBPRINT_FORK_SRC", "")
    build = os.environ.get("WEBPRINT_BUILD_CMD", "")
    missing = [n for n, v in (("WEBPRINT_FORK_SRC", src),
                              ("WEBPRINT_BUILD_CMD", build)) if not v]
    if missing:
        sys.exit("--with-cpp needs " + " and ".join(missing) +
                 " (e.g. WEBPRINT_FORK_SRC=engine/webkit-fork/build/webkitgtk-2.54.1 "
                 "WEBPRINT_BUILD_CMD='docker exec -w /build/build254 webkit-dev ninja -j3')")
    if not os.path.isdir(src):
        sys.exit(f"WEBPRINT_FORK_SRC is not a directory: {src}")
    return src, build


def run_build(cmd, timeout):
    proc = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                          timeout=timeout)
    if proc.returncode != 0:
        tail = "\n".join((proc.stdout + proc.stderr).strip().splitlines()[-12:])
        raise SystemExit(f"build failed (rc={proc.returncode}):\n{tail}")


def apply_cpp_patch(src, patch_path, reverse=False, dry_run=False):
    cmd = ["patch", "-p1", "--no-backup-if-mismatch", "-i", patch_path]
    if reverse:
        cmd.append("-R")
    if dry_run:
        cmd.append("--dry-run")
    return subprocess.run(cmd, cwd=src, capture_output=True, text=True)


def run_cpp_mutation(entry, args):
    src, build = cpp_config()
    patch_path = os.path.join(HERE, entry["patch"])
    if not os.path.exists(patch_path):
        print(f"    missing patch {patch_path}")
        return "failed"
    dry = apply_cpp_patch(src, patch_path, dry_run=True)
    if dry.returncode != 0:
        print(f"    patch does not apply cleanly: {dry.stdout.strip()[:160]}")
        return "failed"

    apply_cpp_patch(src, patch_path)
    try:
        print("    rebuilding with the mutation ...")
        run_build(build, args.build_timeout)
        rc, out = run_test(os.path.join(ROOT, entry["test"]), args.python,
                           args.timeout, entry.get("env"))
    finally:
        revert = apply_cpp_patch(src, patch_path, reverse=True)
        if revert.returncode != 0:
            raise SystemExit(f"failed to revert {patch_path}: {revert.stdout}")
        check = apply_cpp_patch(src, patch_path, dry_run=True)
        if check.returncode != 0:
            raise SystemExit(f"source tree not restored after {entry['name']}")
        print("    rebuilding clean tree ...")
        run_build(build, args.build_timeout)

    caught = rc != 0
    if caught:
        print(f"    caught by {entry['test']}")
        return "ok"
    print(f"    SURVIVED: {entry['test']} still passes")
    print("\n".join(out.strip().splitlines()[-6:]))
    return "failed"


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
    ap.add_argument("--with-cpp", action="store_true",
                    help="also run the fork-delta mutations (applies a patch, "
                         "rebuilds, tests, reverts, rebuilds; needs "
                         "WEBPRINT_FORK_SRC and WEBPRINT_BUILD_CMD)")
    ap.add_argument("--build-timeout", type=int, default=7200,
                    help="per-rebuild timeout for --with-cpp (s)")
    ap.add_argument("--check-patches", action="store_true",
                    help="only verify that every C++ mutation patch still applies "
                         "(cheap; catches stale patches without a rebuild)")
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

    if args.check_patches:
        # Only the source tree is needed to test that patches still apply.
        src = os.environ.get("WEBPRINT_FORK_SRC", "")
        if not src or not os.path.isdir(src):
            sys.exit("--check-patches needs WEBPRINT_FORK_SRC (a source tree)")
        stale = []
        for e in entries:
            if e.get("kind") != "cpp":
                continue
            patch_path = os.path.join(HERE, e["patch"])
            result = apply_cpp_patch(src, patch_path, dry_run=True)
            status = "applies" if result.returncode == 0 else "STALE"
            print(f"{status:8s} {e['name']}")
            if result.returncode != 0:
                stale.append(e["name"])
        if stale:
            print(f"\n{len(stale)} stale patch(es): regenerate them against the current tree")
            return 1
        print("\nall C++ mutation patches apply")
        return 0

    results = []
    for e in entries:
        name = e["name"]
        if e.get("kind") == "cpp":
            if not args.with_cpp:
                print(f"MANUAL  {name}  (C++: --with-cpp, see tests/mutation/cpp/README.md)")
                results.append((name, "manual"))
                continue
            print(f"\n=== {name} (cpp, rebuild) ===")
            print(f"    {e['file']}: {e.get('note', '')}")
            results.append((name, run_cpp_mutation(e, args)))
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
