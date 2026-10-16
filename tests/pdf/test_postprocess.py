#!/usr/bin/env python3
"""Post-processing integration test: render with the engine, then add metadata,
an outline and PDF/A, and verify the result.

Needs gi (system python) and pypdf: run with the venv's site-packages on
PYTHONPATH, e.g.

  PYTHONPATH=$PWD/.venv/lib/python3.14/site-packages \
  GI_TYPELIB_PATH=third_party/webkit-gi/usr/lib/x86_64-linux-gnu/girepository-1.0 \
  xvfb-run -a python3 tests/pdf/test_postprocess.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "engine"))
sys.path.insert(0, os.path.join(ROOT, "pdf"))

import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

import outline as outline_mod  # noqa: E402
import postprocess  # noqa: E402
import validate as validate_mod  # noqa: E402
from webkit_engine import WebKitEngine  # noqa: E402

HTML = """<!doctype html><html><head><meta charset="utf-8">
<title>Post Proc Test</title><meta name="author" content="WebPrint QA">
<style>body{font-family:sans-serif}@page{size:A4;margin:18mm}</style></head>
<body><h1>Alpha Section</h1>__BODY__<h2>Beta Subsection</h2>__BODY2__</body></html>"""


def main():
    Gtk.init([])
    work = tempfile.mkdtemp(prefix="wppost_")
    para = "".join(f"<p>{'lorem ipsum dolor sit amet ' * 12}</p>" for _ in range(30))
    html = os.path.join(work, "doc.html")
    with open(html, "w") as f:
        f.write(HTML.replace("__BODY__", para).replace("__BODY2__", para[:len(para) // 2]))

    base = os.path.join(work, "base.pdf")
    final = os.path.join(work, "final.pdf")
    WebKitEngine().render(html, base)

    heads, hmeta = outline_mod.extract(html)
    meta = {"/Title": hmeta["title"], "/Author": hmeta["author"]}
    info = postprocess.apply(base, final, source_html=html, meta=meta,
                             outline_spec="auto", pdfa="2b")

    from pypdf import PdfReader
    r = PdfReader(final)
    raw = open(final, "rb").read()
    text = subprocess.run(["pdftotext", final, "-"], capture_output=True,
                          text=True).stdout

    def walk(o):
        n = 0
        for it in o:
            n += walk(it) if isinstance(it, list) else 1
        return n

    checks = {
        "pages preserved": abs(len(r.pages) - len(PdfReader(base).pages)) == 0,
        "title from html": (r.metadata.title if r.metadata else None) == "Post Proc Test",
        "author from html": (r.metadata.author if r.metadata else None) == "WebPrint QA",
        "outline has headings": walk(r.outline) >= 2,
        "pdfaid XMP": b"pdfaid" in raw and b"pdfaid:part" in raw,
        "output intent": b"/OutputIntent" in raw,
        "pdf header": raw.startswith(b"%PDF-"),
        "text preserved": "Alpha Section" in text and "Beta Subsection" in text,
    }
    if validate_mod.available():
        v = validate_mod.validate(final, "2b")
        checks["veraPDF compliant"] = bool(v["compliant"])
        checks["veraPDF no failed rules"] = v["failed_rules"] == 0
    else:
        print("SKIP  veraPDF (run scripts/bootstrap-verapdf.sh)")
    for name, ok in checks.items():
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    passed = sum(checks.values())
    print(f"\n{passed}/{len(checks)} passed")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
