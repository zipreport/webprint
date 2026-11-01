#!/usr/bin/env python3
"""Warm worker: correctness across jobs in different directories (the
bundle_root leak), recycling signals, and per-job error isolation.

Runs `runtime/worker.py` as a subprocess (as the supervisor would).
"""
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import Checker, pdf_text  # noqa: E402
from pypdf import PdfReader  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def _doc(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(f"<style>body{{font-family:sans-serif}}</style><body><h1>{text}</h1>"
                f"<p>{'lorem ipsum ' * 40}</p></body>")


def _run(jobs, *extra):
    work = os.path.dirname(jobs[0]["output"])
    jf = os.path.join(work, "jobs.json")
    with open(jf, "w") as f:
        json.dump(jobs, f)
    return subprocess.run([sys.executable, os.path.join(ROOT, "runtime", "worker.py"),
                           "--jobs", jf, *extra],
                          cwd=ROOT, capture_output=True, text=True, timeout=300)


def main():
    c = Checker("warm_worker")
    work = tempfile.mkdtemp(prefix="wp_worker_")

    # Two jobs whose HTML lives in different directories: the second must not be
    # resolved against the first job's bundle root (C1).
    a = os.path.join(work, "a", "doc.html")
    b = os.path.join(work, "b", "doc.html")
    _doc(a, "DOCA")
    _doc(b, "DOCB")
    oa, ob = os.path.join(work, "out_a.pdf"), os.path.join(work, "out_b.pdf")
    p = _run([{"input": a, "output": oa}, {"input": b, "output": ob}])
    txt_a = pdf_text(oa)
    txt_b = pdf_text(ob)
    c.check("worker exit 0", p.returncode == 0, p.stderr[-120:])
    c.check("job 1 renders its own document", "DOCA" in txt_a)
    c.check("job 2 renders its own document (C1)", "DOCB" in txt_b,
            "blank/other doc" if "DOCB" not in txt_b else "")

    # Recycling by document count returns exit code 3 and lists the remaining
    # jobs so a supervisor can resume deterministically.
    oc, od = os.path.join(work, "c.pdf"), os.path.join(work, "d.pdf")
    p = _run([{"input": a, "output": oc}, {"input": a, "output": od}], "--max-docs", "1")
    c.check("recycle on --max-docs returns 3", p.returncode == 3, f"rc={p.returncode}")
    c.check("recycle reports remaining jobs",
            '"remaining"' in p.stderr and od in p.stderr, p.stderr[-120:])

    # Per-job error isolation: a bad job must not lose the good ones.
    oe, og = os.path.join(work, "e.pdf"), os.path.join(work, "g.pdf")
    p = _run([{"input": a, "output": oe},
              {"input": os.path.join(work, "missing.html"), "output": og}])
    c.check("bad job reported", p.returncode == 1, f"rc={p.returncode}")
    c.check("good job still produced", os.path.exists(oe))

    # A warm session must re-apply page size/margins per job, not reuse the
    # first job's page setup.
    a5 = os.path.join(work, "a5.html")
    a4 = os.path.join(work, "a4.html")
    _doc(a5, "PAGEA5")
    _doc(a4, "PAGEA4")
    o5, o4 = os.path.join(work, "page_a5.pdf"), os.path.join(work, "page_a4.pdf")
    p = _run([{"input": a5, "output": o5, "page_size": "A5", "margin": 10},
              {"input": a4, "output": o4, "page_size": "A4", "margin": 25}])
    try:
        b5 = PdfReader(o5).pages[0].mediabox
        b4 = PdfReader(o4).pages[0].mediabox
        m5 = float(b5.width)
        m4 = float(b4.width)
        h5 = float(b5.height)
        h4 = float(b4.height)

        def first_word_y(pdf):
            xml = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True,
                                 text=True, timeout=30).stdout
            m = re.search(r'<word[^>]*yMin="([\d.]+)"', xml)
            return float(m.group(1)) if m else None

        y5 = first_word_y(o5)
        y4 = first_word_y(o4)
        c.check("warm worker re-applies per-job page size",
                p.returncode == 0 and abs(m5 - 419.5) < 2 and abs(h5 - 595.3) < 2
                and abs(m4 - 595.3) < 2 and abs(h4 - 841.9) < 2,
                f"rc={p.returncode} A5={m5:.1f}x{h5:.1f} A4={m4:.1f}x{h4:.1f}")
        c.check("warm worker re-applies per-job margins",
                y5 is not None and y4 is not None and y5 + 20.0 < y4,
                f"A5_y={y5} A4_y={y4}")
    except Exception as e:  # noqa: BLE001
        c.check("warm worker re-applies per-job page size", False, str(e))

    # Overlay bands render in the warm session (no dedicated process) and merge.
    hdr = os.path.join(work, "hdr.html")
    with open(hdr, "w") as f:
        f.write("<style>body{margin:0;font-family:sans-serif}</style><p>HDRBAND</p>")
    oh = os.path.join(work, "overlay.pdf")
    p = _run([{"input": a, "output": oh}], "--overlay-header", hdr)
    c.check("worker overlay band renders in-session",
            p.returncode == 0 and "HDRBAND" in pdf_text(oh), p.stderr[-120:])

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
