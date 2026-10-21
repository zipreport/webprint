#!/usr/bin/env python3
"""@page size handling: named and arbitrary sizes, and the CSS reader that
emulates them (which must ignore nested margin boxes and named pages)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import Checker, gtk_init, mediabox_mm, write  # noqa: E402


def _mm(v):
    return round(v, 1)


def main():
    from webkit_engine import parse_page_css
    work = tempfile.mkdtemp(prefix="wp_size_")
    c = Checker("page_sizes")

    # --- parse_page_css unit behaviour ---------------------------------
    base = write(os.path.join(work, "base.html"),
                 "<style>@page{size:A4;margin:12mm}</style>")
    size, margins = parse_page_css(base)
    c.check("reads base size/margin", size == "A4" and margins["top"] == 12.0,
            f"size={size} margins={margins}")

    # M3: a preceding named page must not be mistaken for the base rule.
    named = write(os.path.join(work, "named.html"),
                  "<style>@page report{size:A5}@page{size:A4;margin:10mm}</style>")
    size, _ = parse_page_css(named)
    c.check("named @page ignored (M3)", size == "A4", f"size={size}")

    # M2: a margin box's own `margin` must not become the page margin.
    nested = write(os.path.join(work, "nested.html"),
                   "<style>@page{size:A4;margin:10mm;"
                   "@top-center{margin:0}}</style>")
    _, margins = parse_page_css(nested)
    c.check("margin-box margin ignored (M2)",
            margins and margins["top"] == 10.0, f"margins={margins}")

    # M4: @page in a linked (local) stylesheet is honoured.
    write(os.path.join(work, "ext.css"), "@page{size:A5;margin:8mm}")
    linked = write(os.path.join(work, "linked.html"),
                   "<link rel='stylesheet' href='ext.css'><body>x</body>")
    size, margins = parse_page_css(linked)
    c.check("linked stylesheet @page honoured (M4)",
            size == "A5" and margins and margins["top"] == 8.0,
            f"size={size} margins={margins}")

    # F15/F16: malformed and unknown-ident sizes are not misparsed.
    for css, label in (("@page{size:.}", "malformed size"), ("@page{size:B5}", "unknown named size")):
        doc = write(os.path.join(work, f"bad{abs(hash(css))}.html"), f"<style>{css}</style>")
        size, _ = parse_page_css(doc)
        c.check(f"{label} ignored", size is None, f"size={size}")

    # F1: linked stylesheet path traversal is confined to the document dir.
    bundle = os.path.join(work, "bundle")
    os.makedirs(bundle, exist_ok=True)
    write(os.path.join(work, "secret.css"), "@page{size:LEGAL;margin:1mm}")
    trav = write(os.path.join(bundle, "trav.html"),
                 "<style>@page{size:A4;margin:10mm}</style>"
                 "<link rel='stylesheet' href='../secret.css'><body>x</body>")
    size, margins = parse_page_css(trav)
    c.check("linked stylesheet traversal ignored (F1)",
            size == "A4" and margins and margins["top"] == 10.0,
            f"size={size} margins={margins}")

    # --- rendered geometry ---------------------------------------------
    gtk_init()
    from webkit_engine import WebKitEngine

    a5 = write(os.path.join(work, "a5.html"),
               "<style>@page{size:A5;margin:10mm}body{font-family:sans-serif}</style>"
               "<body><p>hello</p></body>")
    out5 = os.path.join(work, "a5.pdf")
    try:
        WebKitEngine().render(a5, out5)
        w, h = mediabox_mm(out5)
        c.check("named A5 page size", abs(w - 148) < 3 and abs(h - 210) < 3,
                f"{_mm(w)}x{_mm(h)}mm")
    except Exception as e:  # noqa: BLE001
        c.check("named A5 page size", False, str(e))

    custom = write(os.path.join(work, "custom.html"),
                   "<style>@page{size:210mm 100mm;margin:5mm}"
                   "body{font-family:sans-serif}</style><body><p>band</p></body>")
    outc = os.path.join(work, "custom.pdf")
    try:
        WebKitEngine().render(custom, outc)
        w, h = mediabox_mm(outc)
        c.check("arbitrary @page size", abs(w - 210) < 3 and abs(h - 100) < 3,
                f"{_mm(w)}x{_mm(h)}mm")
    except Exception as e:  # noqa: BLE001
        c.check("arbitrary @page size", False, str(e))

    # Warm session reuse must re-apply arbitrary sizes and a band's own CSS size
    # (the worker renders header/footer bands in the same session).
    from webkit_engine import WebKitSession
    session = WebKitSession()
    try:
        for wmm, hmm in ((100, 150), (200, 300)):
            out = os.path.join(work, f"warm_{wmm}.pdf")
            session.render(a5, out, page_size=(wmm, hmm))
            w, h = mediabox_mm(out)
            c.check(f"warm session custom size {wmm}x{hmm}",
                    abs(w - wmm) < 3 and abs(h - hmm) < 3, f"{_mm(w)}x{_mm(h)}mm")
        band = write(os.path.join(work, "band.html"),
                     "<style>@page{size:210mm 18mm;margin:0}"
                     "body{font-family:sans-serif;margin:0}</style><body><p>band</p></body>")
        band_out = os.path.join(work, "band.pdf")
        session.render(band, band_out)
        w, h = mediabox_mm(band_out)
        c.check("warm session keeps a band's CSS size",
                abs(w - 210) < 3 and abs(h - 18) < 3, f"{_mm(w)}x{_mm(h)}mm")
    finally:
        session.close()

    # An output path containing spaces/("(") must be written correctly (the
    # output URI is percent-encoded).
    spaced = os.path.join(work, "my out (1).pdf")
    try:
        WebKitEngine().render(a5, spaced)
        c.check("output path with spaces/#-safe", os.path.exists(spaced))
    except Exception as e:  # noqa: BLE001
        c.check("output path with spaces/#-safe", False, str(e))

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
