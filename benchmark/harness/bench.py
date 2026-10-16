#!/usr/bin/env python3
"""WebPrint engine benchmark orchestrator.

Compares existing HTML->PDF engines (headless Chrome/Skia, WeasyPrint,
wkhtmltopdf/QtWebKit) on the reference corpus, cold (process per document)
and warm (persistent worker / in-process), and writes results + a report.

Run:  python3 bench.py [--suites scale,short] [--engines a,b] [--quick]
"""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

CHROME = os.environ.get("CHROME", "google-chrome")
HERE = lib.HERE
ROOT = lib.ROOT
VENV = os.path.join(ROOT, ".venv", "bin")
WEASY = os.path.join(VENV, "weasyprint")
WEASY_PY = os.path.join(VENV, "python")
WK = os.path.join(ROOT, "engines", "wkhtmltox", "usr", "local", "bin", "wkhtmltopdf")


def chrome_cli(job):
    return [CHROME, "--headless=new", "--no-sandbox", "--disable-gpu",
            "--disable-dev-shm-usage", "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=30000", "--no-pdf-header-footer",
            f"--print-to-pdf={job['out']}", "file://" + job["path"]]


def weasy_cli(job):
    return [WEASY, job["path"], job["out"]]


def wk_cli(job):
    return [WK, "--quiet", "--enable-local-file-access", "--print-media-type",
            "--encoding", "utf-8", job["path"], job["out"]]


def warm_weasy(jobs):
    return [WEASY_PY, os.path.join(HERE, "weasy_warm.py")]


def warm_chrome(jobs):
    return ["node", os.path.join(HERE, "chrome_warm.mjs")]


SUITES = {
    "scale": ["b1_text_1", "b1_text_10", "b1_text_100", "b1_text_500",
              "b2_tables_40", "b3_mixed_20", "b6_paged_15"],
    "short": ["b4_invoice"] * 100,
    "complex": ["b7_report"] * 8,
    "brochure": ["b8_brochure"] * 8,
}


def text_len(path, npages=3):
    try:
        from pypdf import PdfReader
        r = PdfReader(path)
        return sum(len((p.extract_text() or "")) for p in r.pages[:npages])
    except Exception:  # noqa: BLE001
        return -1


def build_jobs(suite_ids, manifest, tag):
    docs = {d["id"]: d for d in manifest}
    jobs = []
    for i, did in enumerate(suite_ids):
        d = docs[did]
        jobs.append({"id": f"{did}#{i}" if suite_ids.count(did) > 1 else did,
                     "doc": did, "path": lib.doc_path(d),
                     "out": os.path.join(lib.OUT, f"{tag}_{did}_{i}.pdf")})
    return jobs


def run_cold(engine_fn, jobs, warmups=1):
    for j in jobs[:warmups]:
        subprocess.run(engine_fn(j), stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=900)
    rows = []
    t0 = time.perf_counter()
    for j in jobs:
        wall, rss, rc, tail = lib.run_timed(engine_fn(j))
        rows.append({"id": j["id"], "wall": wall, "rss_kb": rss, "rc": rc,
                     "out": j["out"], "tail": tail})
    return time.perf_counter() - t0, rows


def run_warm(script_cmd_prefix, jobs, warmups=1, timeout=1800):
    spec = os.path.join(lib.OUT, "jobs.json")
    with open(spec, "w") as f:
        json.dump(jobs, f)
    cmd = list(script_cmd_prefix([])) + [spec, str(warmups)]
    t0 = time.perf_counter()
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       timeout=timeout)
    overall = time.perf_counter() - t0
    rows = lib.read_json_lines(p.stdout.decode("utf-8", "replace"))
    err = p.stderr.decode("utf-8", "replace").strip().splitlines()[-3:]
    return overall, rows, err


def finalize(rows, jobs_by_id):
    total_pages = 0
    total_bytes = 0
    peak = 0
    for r in rows:
        out = r.get("out") or jobs_by_id[r["id"]]["out"]
        pages = lib.pdf_pages(out)
        r["pages"] = pages
        r["bytes"] = lib.pdf_bytes(out)
        r["text_len"] = text_len(out)
        total_pages += max(pages, 0)
        total_bytes += max(r["bytes"], 0)
        peak = max(peak, r.get("rss_kb") or 0)
    return total_pages, total_bytes, peak


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suites", default="scale,short")
    ap.add_argument("--engines", default="chrome_cli,chrome_warm")
    ap.add_argument("--quick", action="store_true",
                    help="drop the 500-page document from the scale suite")
    args = ap.parse_args()
    os.makedirs(lib.OUT, exist_ok=True)
    manifest = lib.load_manifest()
    want_engines = [e for e in args.engines.split(",") if e]
    want_suites = [s for s in args.suites.split(",") if s]

    engines = {
        "chrome_cli": ("cold", chrome_cli),
        "weasy_cli": ("cold", weasy_cli),
        "wkhtmltopdf": ("cold", wk_cli),
        "weasy_warm": ("warm", warm_weasy),
        "chrome_warm": ("warm", warm_chrome),
    }

    results = {"meta": {"host": os.uname().nodename, "nproc": os.cpu_count(),
                        "chrome": subprocess.run([CHROME, "--version"],
                        capture_output=True, text=True).stdout.strip()},
               "runs": []}

    for suite in want_suites:
        ids = list(SUITES[suite])
        if args.quick and "b1_text_500" in ids:
            ids.remove("b1_text_500")
        jobs = build_jobs(ids, manifest, suite)
        jobs_by_id = {j["id"]: j for j in jobs}
        for eng in want_engines:
            kind, fn = engines[eng]
            print(f"[{suite}] {eng} ({kind}) ...", flush=True)
            try:
                if kind == "cold":
                    overall, rows = run_cold(fn, jobs)
                else:
                    overall, rows, err = run_warm(fn, jobs)
                tp, tb, peak = finalize(rows, jobs_by_id)
                rec = {"suite": suite, "engine": eng, "kind": kind,
                       "overall_wall": round(overall, 3),
                       "total_pages": tp, "total_bytes": tb,
                       "pages_per_s": round(tp / overall, 2) if overall else None,
                       "peak_rss_mb": round(peak / 1024, 1),
                       "mean_doc_s": round(overall / max(len(jobs), 1), 4),
                       "rows": rows}
                results["runs"].append(rec)
                print(f"    pages/s={rec['pages_per_s']} "
                      f"pages={tp} wall={rec['overall_wall']}s "
                      f"peakRSS={rec['peak_rss_mb']}MB", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"    FAILED: {e}", flush=True)
                results["runs"].append({"suite": suite, "engine": eng,
                                        "kind": kind, "error": str(e)[:300]})

    with open(os.path.join(ROOT, "results", "benchmark.json"), "w") as f:
        json.dump(results, f, indent=2)
    print("wrote results/benchmark.json")


if __name__ == "__main__":
    main()
