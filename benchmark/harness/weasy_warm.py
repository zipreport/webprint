#!/usr/bin/env python3
"""Warm in-process WeasyPrint benchmark.

Reads jobs JSON (list of {id, path, out}) from argv[1], does one uncounted
warmup, then renders each job and prints one JSON line per job.
"""
import json
import os
import resource
import sys
import time


def peak_rss_kb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def main():
    jobs = json.load(open(sys.argv[1]))
    warmups = int(sys.argv[2]) if len(sys.argv) > 2 else 1

    from weasyprint import HTML  # import after RSS baseline

    if jobs and warmups:
        tmp = jobs[0]["out"] + ".warmup.pdf"
        HTML(filename=jobs[0]["path"]).write_pdf(tmp)
        if os.path.exists(tmp):
            os.remove(tmp)

    from pypdf import PdfReader
    for j in jobs:
        t0 = time.perf_counter()
        try:
            HTML(filename=j["path"]).write_pdf(j["out"])
            rc = 0
        except Exception as e:  # noqa: BLE001
            rc = 1
            print(json.dumps({"id": j["id"], "error": str(e)[:200]}, ensure_ascii=False))
        wall = time.perf_counter() - t0
        try:
            pages = len(PdfReader(j["out"]).pages)
        except Exception:  # noqa: BLE001
            pages = -1
        size = os.path.getsize(j["out"]) if os.path.exists(j["out"]) else -1
        print(json.dumps({"id": j["id"], "wall": round(wall, 4),
                          "rss_kb": peak_rss_kb(), "pages": pages,
                          "bytes": size, "rc": rc}))
        sys.stdout.flush()


if __name__ == "__main__":
    main()
