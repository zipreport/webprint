#!/usr/bin/env python3
"""Outline destinations: bookmarks must point at the page of their heading.

`tests/pdf/test_outline.py` covers heading→page mapping; this module covers the
other half — the PDF writer. It needs no WebKit, so it runs in the lint job. The
regression it guards is silent: every bookmark could point at page 1 and the
suite would still see the right number of outline nodes.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "..", "pdf"))

from _common import Checker  # noqa: E402


def make_pdf(path, pages_text, size=(595.0, 842.0)):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(path, pagesize=size)
    for text in pages_text:
        c.setFont("Helvetica", 14)
        for i, line in enumerate(text.split("\n")):
            c.drawString(40, size[1] - 60 - i * 20, line)
        c.showPage()
    c.save()
    return path


def outline_pages(reader):
    """[(title, 0-based page index)] for a flat outline."""
    out = []

    def walk(items):
        for it in items:
            if isinstance(it, list):
                walk(it)
                continue
            try:
                out.append((it.title, reader.get_destination_page_number(it)))
            except Exception:  # noqa: BLE001 - a broken dest is a failure below
                out.append((getattr(it, "title", "?"), None))

    walk(reader.outline)
    return out


def main():
    sys.path.insert(0, os.path.join(HERE, "..", "..", "pdf"))
    import postprocess
    from pypdf import PdfReader

    c = Checker("outline_destinations")
    work = tempfile.mkdtemp(prefix="wp_outline_dest_")

    src = make_pdf(os.path.join(work, "src.pdf"),
                   ["Contents\nAlpha .... 2\nBeta .... 3",
                    "Alpha Section\nbody",
                    "Beta Subsection\nbody"])
    items = [{"level": 1, "title": "Alpha Section", "page": 2},
             {"level": 2, "title": "Beta Subsection", "page": 3}]
    out = os.path.join(work, "out.pdf")
    postprocess.apply_metadata(src, out, {"/Title": "T"}, outline_items=items)

    got = outline_pages(PdfReader(out))
    c.check("both headings are bookmarked", len(got) == 2, f"{got}")
    pages = dict(got)
    c.check("Alpha bookmark points at page 2 (index 1)",
            pages.get("Alpha Section") == 1, f"{pages}")
    c.check("Beta bookmark points at page 3 (index 2)",
            pages.get("Beta Subsection") == 2, f"{pages}")
    c.check("nesting follows heading levels",
            PdfReader(out).outline and isinstance(PdfReader(out).outline[1], list),
            "level-2 item is not a child of the level-1 item")

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
