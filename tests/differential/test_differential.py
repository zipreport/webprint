#!/usr/bin/env python3
"""Differential tests: native paged media (the fork) vs the Paged.js polyfill.

Renders the same HTML through both engines and compares *feature signals*
(margin-box text per page, running-string transitions, counters, and rough
geometry) with tolerance. Paged.js is a polyfill, so page counts and exact
geometry differ from WebKit's layout; we compare signals that should agree.

This is the oracle for spec-shaped features that WebKit does not implement and
that no other available engine does either.
"""
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import Checker, gtk_init  # noqa: E402

LOREM = "lorem ipsum dolor sit amet " * 12


def _body(n):
    return "".join(f"<p>{LOREM}</p>" for _ in range(n))


def _write(work, name, html):
    path = os.path.join(work, name)
    with open(path, "w") as f:
        f.write(html)
    return path


def _signals(html_path, out_pdf, paged):
    from webkit_engine import WebKitEngine
    res = WebKitEngine(paged=paged, timeout=180).render(html_path, out_pdf)
    from pypdf import PdfReader
    n = len(PdfReader(out_pdf).pages)
    text = subprocess.run(["pdftotext", out_pdf, "-"], capture_output=True,
                          text=True, timeout=30).stdout
    pages = [re.sub(r"\s+", " ", p).strip() for p in text.split("\f")[:n]]
    return n, pages, text, res.paged_ready


def _header_names(pages, token):
    """Extract the `token <value>` header value per page (or None)."""
    out = []
    for p in pages:
        m = re.search(rf"{token}\s+(\S+)", p)
        out.append(m.group(1) if m else None)
    return out


def _run(work, checker, name, html, checks):
    hp = _write(work, name + ".html", html)
    nn, np_real, tn, _ = _signals(hp, os.path.join(work, name + "_n.pdf"), False)
    npg, ppages, tp, paged_ready = _signals(hp, os.path.join(work, name + "_p.pdf"), True)
    checker.check(f"{name}: Paged.js actually completed", paged_ready)
    checks(checker, name, nn, np_real, tn, npg, ppages, tp)
    return None


def main():
    gtk_init()
    work = tempfile.mkdtemp(prefix="wp_diff_")
    c = Checker("differential")

    # 1. margin boxes + counters: header/footer text on every page, counter
    #    equals each engine's own page count.
    def margin_boxes(c, name, nn, npages, tn, npg, ppages, tp):
        c.check(f"{name}: header on every page (native)",
                npages and all("HDRTOKEN" in p for p in npages))
        c.check(f"{name}: header on every page (paged)",
                ppages and all("HDRTOKEN" in p for p in ppages))
        c.check(f"{name}: counter(pages) matches page count (native)",
                f"of {nn}" in tn, f"of {nn}")
        c.check(f"{name}: counter(pages) matches page count (paged)",
                f"of {npg}" in tp, f"of {npg}")

    margin_html = (
        '<style>@page{size:A5;margin:18mm;'
        '@top-left{content:"HDRTOKEN";}'
        '@bottom-center{content:"Page " counter(page) " of " counter(pages);}}'
        'body{font-family:sans-serif}</style><body>' + _body(60) + '</body>')
    _run(work, c, "margin_boxes", margin_html, margin_boxes)

    # 2. string-set running content: the section transitions Alpha -> Beta in the
    #    running header on both engines (order, not exact page).
    def running(c, name, nn, npages, tn, npg, ppages, tp):
        def transition(pages):
            vals = _header_names(pages, "HDRSEC")
            seen = [v for v in vals if v]
            first_alpha = next((i for i, v in enumerate(seen) if v == "Alpha"), -1)
            first_beta = next((i for i, v in enumerate(seen) if v == "Beta"), -1)
            return first_alpha, first_beta
        na, nb = transition(npages)
        pa, pb = transition(ppages)
        c.check(f"{name}: native running Alpha then Beta", 0 <= na < nb, f"{na},{nb}")
        c.check(f"{name}: paged running Alpha then Beta", 0 <= pa < pb, f"{pa},{pb}")

    running_html = (
        '<style>@page{size:A5;margin:18mm;'
        '@top-right{content:"HDRSEC " string(sec);}}'
        'h1{string-set:sec content();}body{font-family:sans-serif}</style>'
        '<body><h1>Alpha</h1>' + _body(40) + '<h1>Beta</h1>' + _body(40) + '</body>')
    _run(work, c, "running", running_html, running)

    # 3. geometry: a top-center box is horizontally centred in both engines.
    def geometry(c, name, nn, npages, tn, npg, ppages, tp):
        def center_x(pdf, word):
            xml = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True,
                                 text=True, timeout=30).stdout.split("</page>", 1)[0]
            m = re.search(rf'<word xMin="([\d.]+)" yMin="[\d.]+" xMax="([\d.]+)"[^>]*>{word}</word>', xml)
            return (float(m.group(1)) + float(m.group(2))) / 2 if m else None
        from pypdf import PdfReader

        def page_center(pdf):
            return float(PdfReader(pdf).pages[0].mediabox.width) / 2
        for label, suffix in (("native", "_n.pdf"), ("paged", "_p.pdf")):
            path = os.path.join(work, name + suffix)
            cx = center_x(path, "CTRTOKEN")
            pc = page_center(path)
            c.check(f"{name}: top-center centred ({label})",
                    cx is not None and abs(cx - pc) < 30, f"cx={cx} center={pc}")

    geo_html = (
        '<style>@page{size:A5;margin:18mm;'
        '@top-center{content:"CTRTOKEN";}}body{font-family:sans-serif}</style>'
        '<body>' + _body(2) + '</body>')
    _run(work, c, "geometry", geo_html, geometry)

    # 4. running elements: position: running(hdr) + content: element(hdr) puts
    #    the element content in the top margin on both engines.
    def running_element(c, name, nn, npages, tn, npg, ppages, tp):
        def in_top_margin(pdf, word):
            xml = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True,
                                 text=True, timeout=30).stdout.split("</page>", 1)[0]
            for m in re.finditer(rf'<word xMin="[\d.]+" yMin="([\d.]+)"[^>]*>{word}</word>', xml):
                if float(m.group(1)) < 45:   # A5, 20mm top margin
                    return True
            return False
        c.check(f"{name}: running element in top margin (native)",
                in_top_margin(os.path.join(work, name + "_n.pdf"), "RUNHDR"))
        if in_top_margin(os.path.join(work, name + "_p.pdf"), "RUNHDR"):
            c.check(f"{name}: running element in top margin (paged)", True)
        else:
            # The vendored Paged.js leaves `position: running()` elements inline
            # rather than moving them to the margin box, so it is not an oracle
            # for this feature in this build.
            c.skip(f"{name}: running element in top margin (paged)",
                   "known limitation: vendored Paged.js does not move running elements")

    running_el_html = (
        '<style>@page{size:A5;margin:20mm;'
        '@top-left{content:element(hdr);}}'
        '.hdr{position:running(hdr);}body{font-family:sans-serif}</style>'
        '<body><div class="hdr">RUNHDR</div>' + _body(20) + '</body>')
    _run(work, c, "running_element", running_el_html, running_element)

    # 5. landscape: both engines produce a landscape page with the top-center
    #    box near the top edge and horizontally centred.
    def landscape(c, name, nn, npages, tn, npg, ppages, tp):
        from pypdf import PdfReader

        def probe(pdf):
            p = PdfReader(pdf).pages[0]
            w, h = float(p.mediabox.width), float(p.mediabox.height)
            xml = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True,
                                 text=True, timeout=30).stdout.split("</page>", 1)[0]
            m = re.search(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)"[^>]*>TOPC</word>', xml)
            if not m:
                return w, h, None, None
            return w, h, (float(m.group(1)) + float(m.group(3))) / 2, float(m.group(2))
        for label, suffix in (("native", "_n.pdf"), ("paged", "_p.pdf")):
            w, h, cx, cy = probe(os.path.join(work, name + suffix))
            c.check(f"{name}: landscape page ({label})", w > h, f"{w:.0f}x{h:.0f}")
            c.check(f"{name}: top-center near top and centred ({label})",
                    cx is not None and abs(cx - w / 2) < 40 and cy < 120,
                    f"cx={cx} cy={cy} center={w/2:.0f}")

    landscape_html = (
        '<style>@page{size:A4 landscape;margin:20mm;'
        '@top-center{content:"TOPC";}}body{font-family:sans-serif}</style>'
        '<body>' + _body(4) + '</body>')
    _run(work, c, "landscape", landscape_html, landscape)

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
