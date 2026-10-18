#!/usr/bin/env python3
"""Phase 1 of target-counter: the element id -> page map computed by
PrintContext after pagination (dumped for inspection when
WEBPRINT_TARGET_PAGES_FILE is set)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import Checker, gtk_init, write  # noqa: E402


def main():
    gtk_init()
    from webkit_engine import WebKitEngine

    work = tempfile.mkdtemp(prefix="wp_targetpages_")
    c = Checker("target_pages")
    body = ('<h1 id="ch1">One</h1>'
            + "".join(f"<p>{'lorem ipsum dolor sit amet ' * 30}</p>" for _ in range(60))
            + '<h1 id="ch2">Two</h1>')
    html = write(os.path.join(work, "doc.html"),
                 '<style>@page{size:A5;margin:18mm}body{font-family:sans-serif}</style>'
                 '<body>' + body + '</body>')
    dump = os.path.join(work, "pages.txt")
    os.environ["WEBPRINT_TARGET_PAGES_FILE"] = dump
    try:
        WebKitEngine(timeout=120).render(html, os.path.join(work, "out.pdf"))
    finally:
        os.environ.pop("WEBPRINT_TARGET_PAGES_FILE", None)

    pages = {}
    if os.path.exists(dump):
        with open(dump) as f:
            for line in f:
                parts = line.split()
                if len(parts) == 2:
                    pages[parts[0]] = int(parts[1])

    c.check("id -> page map produced", bool(pages), f"{pages}")
    c.check("ch1 maps to page 1", pages.get("ch1") == 1, f"ch1={pages.get('ch1')}")
    c.check("ch2 maps to a later page", pages.get("ch2", 0) >= 2, f"ch2={pages.get('ch2')}")

    # Phase 2: target-counter(attr(href), page) parses into the typed content
    # model and renders a placeholder (empty) without breaking the document.
    body2 = ('<p>See <a href="#ch2">chapter</a>.</p>'
             + "".join(f"<p>{'lorem ipsum dolor sit amet ' * 30}</p>" for _ in range(20))
             + '<h1 id="ch2">Two</h1>')
    html2 = write(os.path.join(work, "tc.html"),
                  '<style>a::after{content:target-counter(attr(href), page);}'
                  'body{font-family:sans-serif}</style><body>' + body2 + '</body>')
    from _common import pdf_text
    out2 = os.path.join(work, "tc.pdf")
    try:
        WebKitEngine(timeout=120).render(html2, out2)
        text2 = pdf_text(out2)
        c.check("target-counter parses without breaking layout",
                "See" in text2 and "chapter" in text2)
        c.check("target-counter not rendered as literal text",
                "target-counter(" not in text2)
    except Exception as e:  # noqa: BLE001
        c.check("target-counter parses without breaking layout", False, str(e))

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
