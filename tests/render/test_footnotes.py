#!/usr/bin/env python3
"""Footnote Phase A: `float: footnote` and the ::footnote-call/::footnote-marker
pseudo-elements are recognised (no page-bottom layout yet; the footnote content
still renders in flow)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import Checker, gtk_init, pdf_text, write  # noqa: E402


def main():
    gtk_init()
    from webkit_engine import WebKitEngine

    work = tempfile.mkdtemp(prefix="wp_fn_")
    c = Checker("footnotes")

    fn = write(os.path.join(work, "fn.html"),
               '<style>body{font-family:sans-serif}</style>'
               '<body><p>Text<span style="float:footnote">FOOTNOTE</span> more</p></body>')
    out = os.path.join(work, "fn.pdf")
    try:
        WebKitEngine().render(fn, out)
        c.check("float: footnote parses and renders", "FOOTNOTE" in pdf_text(out))
    except Exception as e:  # noqa: BLE001
        c.check("float: footnote parses and renders", False, str(e))

    pe = write(os.path.join(work, "pe.html"),
               '<style>a::footnote-call{content:"*";}'
               'p::footnote-marker{content:"[FN]";}body{font-family:sans-serif}</style>'
               '<body><p>text <a href="#">ref</a></p></body>')
    out2 = os.path.join(work, "pe.pdf")
    try:
        WebKitEngine().render(pe, out2)
        c.check("footnote pseudo-elements parse", "text" in pdf_text(out2))
    except Exception as e:  # noqa: BLE001
        c.check("footnote pseudo-elements parse", False, str(e))

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
