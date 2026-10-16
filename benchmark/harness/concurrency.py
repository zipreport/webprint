#!/usr/bin/env python3
"""Concurrency scaling sweep: aggregate pages/s vs worker count.

Cold engines parallelise as one process per document across N workers.
Warm engines run N persistent script workers, each owning a chunk.
"""
import concurrent.futures as cf
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402
import bench  # noqa: E402

BATCH_DOC = os.environ.get("BATCH_DOC", "b1_text_100")
BATCH_N = int(os.environ.get("BATCH_N", "32"))
COUNTS = [int(x) for x in os.environ.get("COUNTS", "1,2,4,8,16,28").split(",")]
ENGINES = os.environ.get("ENGINES", "chrome_cli,chrome_warm").split(",")


def build_batch():
    docs = {d["id"]: d for d in lib.load_manifest()}
    d = docs[BATCH_DOC]
    jobs = []
    for i in range(BATCH_N):
        jobs.append({"id": f"{BATCH_DOC}#{i}", "path": lib.doc_path(d),
                     "out": os.path.join(lib.OUT, f"conc_{BATCH_DOC}_{i}.pdf")})
    return jobs


def cold_worker(fn, job):
    lib.run_timed(fn(job), timeout=900)


def run_cold(fn, jobs, n):
    t0 = time.perf_counter()
    with cf.ThreadPoolExecutor(max_workers=n) as ex:
        list(ex.map(lambda j: cold_worker(fn, j), jobs))
    return time.perf_counter() - t0


def run_warm(prefix, jobs, n):
    chunks = [[] for _ in range(n)]
    for i, j in enumerate(jobs):
        chunks[i % n].append(j)
    specs = []
    for k, ch in enumerate(chunks):
        p = os.path.join(lib.OUT, f"jobs_n{n}_{k}.json")
        with open(p, "w") as f:
            json.dump(ch, f)
        specs.append(p)
    cmds = [list(prefix([])) + [p, "1"] for p in specs]
    t0 = time.perf_counter()
    with cf.ThreadPoolExecutor(max_workers=n) as ex:
        list(ex.map(lambda c: subprocess.run(c, stdout=subprocess.DEVNULL,
             stderr=subprocess.DEVNULL, timeout=3600), cmds))
    return time.perf_counter() - t0


def main():
    os.makedirs(lib.OUT, exist_ok=True)
    jobs = build_batch()
    out = {"batch_doc": BATCH_DOC, "batch_jobs": BATCH_N,
           "nproc": os.cpu_count(), "runs": []}
    print(f"batch: {BATCH_N} x {BATCH_DOC}")
    for eng in ENGINES:
        if eng in ("chrome_cli", "weasy_cli", "wkhtmltopdf"):
            fn = {"chrome_cli": bench.chrome_cli, "weasy_cli": bench.weasy_cli,
                  "wkhtmltopdf": bench.wk_cli}[eng]
            kind = "cold"
        else:
            prefix = {"chrome_warm": bench.warm_chrome,
                      "weasy_warm": bench.warm_weasy}[eng]
            kind = "warm"
        for n in COUNTS:
            if kind == "cold":
                wall = run_cold(fn, jobs, n)
            else:
                wall = run_warm(prefix, jobs, n)
            pages = sum(max(lib.pdf_pages(j["out"]), 0) for j in jobs)
            pps = pages / wall if wall else 0
            out["runs"].append({"engine": eng, "kind": kind, "workers": n,
                                "wall": round(wall, 3), "pages": pages,
                                "pages_per_s": round(pps, 1)})
            print(f"  {eng:<12} n={n:<3} wall={wall:6.2f}s pages/s={pps:7.1f}")
    fn = os.path.join(lib.ROOT, "results", f"concurrency_{BATCH_DOC}.json")
    with open(fn, "w") as f:
        json.dump(out, f, indent=2)
    print(f"wrote {fn}")


if __name__ == "__main__":
    main()
