#!/usr/bin/env python3
"""Native CSS Paged Media (the WebKit fork): @page margin boxes and
string-set/string() running content, rendered without Paged.js.

Exercises the fork's parse -> CSSOM -> paint path. Requires the from-source
WebKitGTK 6.0 build that carries the fork patches (scripts/webprint6.sh sets the
env; scripts/webprint-test.sh runs this in the container).
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import Checker, gtk_init, mediabox_mm, pdf_page_texts, write  # noqa: E402

DOC = """<!doctype html><html><head><meta charset="utf-8"><style>
@page { size: A5; margin: 18mm 15mm;
  @top-left     { content: "HDRL"; }
  @top-right    { content: string(section); }
  @bottom-center{ content: "Page " counter(page) " of " counter(pages); }
  @bottom-right { content: "FOOTR"; }
}
h1 { string-set: section content(); }
body { font-family: sans-serif }
</style></head><body>
<h1>Alpha Section</h1>__A__
<h1>Beta Section</h1>__B__
</body></html>"""

# A @page rule with *no* page declarations, only a margin box. Upstream WebKit
# drops it (PageRuleCollector filters empty properties); the fork must not.
MARGIN_ONLY = """<!doctype html><html><head><meta charset="utf-8"><style>
@page { @top-center { content: "ONLYBOX"; } }
body { font-family: sans-serif }
</style></head><body><p>body</p></body></html>"""


def _para(n):
    return "".join(f"<p>{'lorem ipsum dolor sit amet ' * 18}</p>" for _ in range(n))


def main():
    gtk_init()
    from webkit_engine import WebKitEngine, RenderError

    work = tempfile.mkdtemp(prefix="wp_native_")
    c = Checker("native_paged")

    html = write(os.path.join(work, "doc.html"),
                 DOC.replace("__A__", _para(40)).replace("__B__", _para(40)))
    out = os.path.join(work, "doc.pdf")
    try:
        res = WebKitEngine().render(html, out)
    except RenderError as e:
        c.check("native render succeeds", False, str(e))
        return c.done()

    import re
    pages = pdf_page_texts(out)
    norm = re.sub(r"\s+", " ", "\n".join(pages))
    c.check("multiple pages", len(pages) >= 3, f"{len(pages)} pages")
    c.check("top-left header on every page",
            pages and all("HDRL" in p for p in pages))
    c.check("bottom-right footer on every page",
            pages and all("FOOTR" in p for p in pages))
    c.check("page counter",
            "Page 1 of " in norm and f"of {len(pages)}" in norm,
            f"expected 'Page 1 of {len(pages)}'")
    # Running string: the first section repeats, then switches to the second.
    first_page_has_alpha = "Alpha Section" in pages[0]
    late_has_beta = any("Beta Section" in p for p in pages[1:])
    c.check("string() running content switches section",
            first_page_has_alpha and late_has_beta,
            f"first=Alpha:{first_page_has_alpha} later=Beta:{late_has_beta}")

    h2 = write(os.path.join(work, "marginsonly.html"), MARGIN_ONLY)
    o2 = os.path.join(work, "marginsonly.pdf")
    try:
        WebKitEngine().render(h2, o2)
        c.check("margin-box-only @page paints (C2)",
                "ONLYBOX" in "\n".join(pdf_page_texts(o2)))
    except RenderError as e:
        c.check("margin-box-only @page paints (C2)", False, str(e))

    # H7: with base + :first margin boxes the cascade must resolve to a single
    # box per name (:first wins on page 1), not paint both on top of each other.
    h3 = write(os.path.join(work, "first.html"),
               '<!doctype html><html><head><style>'
               '@page{size:A4;margin:20mm;@top-center{content:"BASE"}}'
               '@page :first{@top-center{content:"FIRST"}}</style></head>'
               '<body>' + _para(10) + '</body></html>')
    o3 = os.path.join(work, "first.pdf")
    WebKitEngine().render(h3, o3)
    page1 = pdf_page_texts(o3)[0]
    later = pdf_page_texts(o3)[1:]
    c.check(":first overrides base margin box (H7)",
            "FIRST" in page1 and "BASE" not in page1,
            f"page1 has FIRST={'FIRST' in page1} BASE={'BASE' in page1}")
    c.check("base margin box on later pages (H7)",
            later and all("BASE" in p for p in later))

    # M14: content that literally contains `counter(page)` must not be resolved.
    h4 = write(os.path.join(work, "literal.html"),
               '<style>@page{size:A4;margin:20mm;'
               '@top-left{content:"counter(page) literal"}}</style>'
               '<body>' + _para(2) + '</body>')
    o4 = os.path.join(work, "literal.pdf")
    WebKitEngine().render(h4, o4)
    lit = "\n".join(pdf_page_texts(o4))
    c.check("literal counter() text preserved (M14)",
            "counter(page) literal" in lit, "resolved/replaced" if "1 literal" in lit else "")

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
