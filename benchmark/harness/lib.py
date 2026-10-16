"""Shared helpers for the WebPrint engine benchmark harness."""
import json
import os
import subprocess
import sys
import time

TIME_BIN = "/usr/bin/time"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CORPUS = os.path.join(ROOT, "corpus")
OUT = os.path.join(ROOT, "results", "_out")


def pdf_pages(path):
    try:
        from pypdf import PdfReader
        return len(PdfReader(path).pages)
    except Exception as e:  # noqa: BLE001
        return -1


def pdf_bytes(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return -1


def run_timed(cmd, timeout=1200, cwd=None, env=None):
    """Run cmd under /usr/bin/time -v; return wall, peak RSS (KiB), rc, tail."""
    full = [TIME_BIN, "-v", "--"] + cmd
    t0 = time.perf_counter()
    try:
        p = subprocess.run(full, cwd=cwd, env=env, timeout=timeout,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        err = p.stderr.decode("utf-8", "replace")
        rc = p.returncode
    except subprocess.TimeoutExpired:
        return None, None, -9, "timeout"
    wall = time.perf_counter() - t0
    rss = None
    for line in err.splitlines():
        if "Maximum resident set size" in line:
            try:
                rss = int(line.split(":")[-1].strip())
            except ValueError:
                pass
    return wall, rss, rc, err.strip().splitlines()[-1:] or [""]


def load_manifest():
    with open(os.path.join(CORPUS, "manifest.json")) as f:
        return json.load(f)["documents"]


def doc_path(doc):
    return os.path.join(CORPUS, doc["path"])


def jprint(obj):
    print(json.dumps(obj))
    sys.stdout.flush()


def read_json_lines(text):
    return [json.loads(l) for l in text.splitlines() if l.strip().startswith("{")]
