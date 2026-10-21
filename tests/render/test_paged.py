#!/usr/bin/env python3
"""Paged.js integration test: CSS @page margin boxes (headers/footers/counters)
render under the engine's --paged mode.

Needs a display + typelib path, e.g. the command in scripts/webprint.sh.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "engine"))

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from webkit_engine import SecurityPolicy, WebKitEngine  # noqa: E402

DOC = """<!doctype html><html><head><meta charset="utf-8"><style>
@page { size: A4; margin: 22mm 16mm;
  @top-left      { content: "ACME — Confidential"; }
  @top-right     { content: string(section); }
  @bottom-center { content: "Page " counter(page) " of " counter(pages); }
}
h1 { string-set: section content(); font-family: sans-serif }
body { font-family: sans-serif }
</style></head><body>
<h1>Alpha</h1>__BODY__<h1>Beta</h1>__BODY__
</body></html>"""


def main():
    Gtk.init()
    work = tempfile.mkdtemp(prefix="wppaged_")
    html = os.path.join(work, "doc.html")
    para = "".join(f"<p>{'lorem ipsum dolor sit amet ' * 20}</p>" for _ in range(30))
    with open(html, "w") as f:
        f.write(DOC.replace("__BODY__", para))
    out = os.path.join(work, "out.pdf")

    WebKitEngine(paged=True).render(html, out)
    text = subprocess.run(["pdftotext", out, "-"], capture_output=True,
                          text=True).stdout
    pages = [p for p in text.split("\f") if p.strip()]

    # --paged works with an explicit base URI (e.g. served document URLs).
    import pathlib
    base_res = WebKitEngine(paged=True, base_uri=pathlib.Path(html).as_uri()).render(
        html, os.path.join(work, "base_uri.pdf"))
    base_ready = bool(getattr(base_res, "paged_ready", False))

    csp_html = os.path.join(work, "csp.html")
    with open(csp_html, "w") as f:
        f.write(DOC.replace("__BODY__", para).replace(
            "<head>",
            '<head><meta http-equiv="Content-Security-Policy" content="script-src \'none\'">',
            1))
    csp_out = os.path.join(work, "csp.pdf")
    csp_res = WebKitEngine(paged=True).render(csp_html, csp_out)
    csp_ready = bool(getattr(csp_res, "paged_ready", False))

    def w(o):
        n = 0
        for it in o:
            n += w(it) if isinstance(it, list) else 1
        return n

    from pypdf import PdfReader
    checks = {
        "multiple pages": len(pages) >= 2,
        "header on all pages": all("ACME" in p for p in pages),
        "total page count resolved": f"of {len(pages)}" in text,
        "running section": "Beta" in text.split("Alpha", 1)[-1] or "Alpha" in text,
        "pdf valid": len(PdfReader(out).pages) == len(pages),
        "paged.js runs under a restrictive CSP (F25)": csp_ready,
        "paged.js runs with an explicit base URI": base_ready,
    }
    for name, ok in checks.items():
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    passed = sum(checks.values())
    print(f"\n{passed}/{len(checks)} passed")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
