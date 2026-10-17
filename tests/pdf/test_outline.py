#!/usr/bin/env python3
"""Outline page assignment: headings must map in document order, so a table of
contents (which repeats every heading) cannot steal the destinations."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pdf"))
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


def main():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    "..", "..", "pdf"))
    import outline as outline_mod
    c = Checker("outline")
    work = tempfile.mkdtemp(prefix="wp_outline_")

    # Page 1 is a TOC listing both headings; the bodies are on pages 2 and 3.
    pdf = make_pdf(os.path.join(work, "doc.pdf"), [
        "Contents\nAlpha Section .... 2\nBeta Subsection .... 3",
        "Alpha Section\nbody text",
        "Beta Subsection\nbody text",
    ])
    headings = [{"level": 1, "text": "Alpha Section"},
                {"level": 2, "text": "Beta Subsection"}]
    items = outline_mod.assign_pages(pdf, headings)
    pages = {it["title"]: it["page"] for it in items}
    c.check("TOC does not steal headings (H5)",
            pages.get("Alpha Section") == 2 and pages.get("Beta Subsection") == 3,
            f"mapped={pages}")

    # A heading whose text also appears earlier must advance monotonically.
    pdf2 = make_pdf(os.path.join(work, "dup.pdf"), [
        "Alpha Section\nintro",
        "more\nBeta Subsection",
    ])
    items2 = outline_mod.assign_pages(pdf2, [
        {"level": 1, "text": "Alpha Section"}, {"level": 2, "text": "Beta Subsection"}])
    c.check("monotonic even with repeats",
            items2[0]["page"] <= items2[1]["page"], f"{items2}")

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
