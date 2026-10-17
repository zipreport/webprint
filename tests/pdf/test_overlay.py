#!/usr/bin/env python3
"""Styled overlay: token substitution, band geometry from the real MediaBox,
and metadata/outline preservation through merge."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pdf"))
from _common import Checker  # noqa: E402

MM2PT = 72.0 / 25.4


def make_pdf(path, pages_text, size, meta=None, outline=None):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(path, pagesize=size)
    for text in pages_text:
        c.setFont("Helvetica", 14)
        for i, line in enumerate(text.split("\n")):
            c.drawString(40, size[1] - 60 - i * 20, line)
        c.showPage()
    c.save()
    if meta or outline is not None:
        from pypdf import PdfReader, PdfWriter
        r = PdfReader(path)
        w = PdfWriter()
        for p in r.pages:
            w.add_page(p)
        if meta:
            w.add_metadata(meta)
        for title, page in (outline or []):
            w.add_outline_item(title, page)
        with open(path, "wb") as f:
            w.write(f)
    return path


def main():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    "..", "..", "pdf"))
    import overlay
    c = Checker("overlay")
    work = tempfile.mkdtemp(prefix="wp_overlay_")

    # --- token substitution (single pass, literal braces, section/title) --
    data = {"page": "2", "pages": "3", "section": "Alpha", "title": "T", "date": "D"}
    c.check("tokens substituted",
            overlay._fill("p{page}/{pages} {section} {title}", data) == "p2/3 Alpha T")
    c.check("literal braces preserved",
            overlay._fill("keep {nope} braces", data) == "keep {nope} braces")

    # --- band geometry must follow the real MediaBox (H4) -----------------
    landscape = make_pdf(os.path.join(work, "ls.pdf"),
                         ["Alpha Section\nbody", "Beta Subsection\nbody"],
                         (297 * MM2PT, 210 * MM2PT))
    w_mm, h_mm, count = overlay._geometry(landscape)
    c.check("landscape width not snapped to A5 (H4)",
            abs(w_mm - 297) < 2 and count == 2, f"{w_mm:.0f}x{h_mm:.0f}mm")

    custom = make_pdf(os.path.join(work, "cu.pdf"), ["x"], (210 * MM2PT, 400 * MM2PT))
    w_mm2, _, _ = overlay._geometry(custom)
    c.check("custom width not snapped to Legal (H4)", abs(w_mm2 - 210) < 2,
            f"{w_mm2:.0f}mm")

    # --- section/title tokens resolved from the source HTML (H3) ----------
    src = os.path.join(work, "src.html")
    with open(src, "w") as f:
        f.write("<html><head><title>RT</title></head><body>"
                "<h1>Alpha Section</h1><p>x</p><h1>Beta Subsection</h1></body></html>")
    per_page = overlay._per_page_data(landscape, count, src, "")
    c.check("title token populated (H3)",
            per_page[0]["title"] == "RT", f"title={per_page[0]['title']!r}")
    c.check("section token populated (H3)",
            per_page[0]["section"] == "Alpha Section",
            f"section={per_page[0]['section']!r}")

    # --- M5: band taller than the content margin warns --------------------
    import contextlib
    import io
    hdr_frag = os.path.join(work, "hdr_frag.html")
    with open(hdr_frag, "w") as f:
        f.write("<div>HEADER {page}</div>")
    buf = io.StringIO()
    with contextlib.redirect_stderr(buf):
        overlay.build_bands(landscape, os.path.join(work, "bands"), header=hdr_frag,
                            header_mm=20.0, content_margin_mm=10.0)
    c.check("band larger than margin warns (M5)",
            "exceeds the page margin" in buf.getvalue(), buf.getvalue().strip()[:80])

    # --- merge preserves metadata + outline (M6) --------------------------
    content = make_pdf(os.path.join(work, "content.pdf"), ["Alpha\nbody"], (210 * MM2PT, 297 * MM2PT),
                       meta={"/Title": "DocTitle"}, outline=[("Alpha", 0)])
    band = make_pdf(os.path.join(work, "band.pdf"), ["HDR"], (210 * MM2PT, 14 * MM2PT))
    out = os.path.join(work, "merged.pdf")
    overlay.merge(content, out, header_pdf=band, header_mm=14.0)
    from pypdf import PdfReader
    r = PdfReader(out)
    title = (r.metadata.title if r.metadata else None)
    c.check("merge preserves metadata (M6)", title == "DocTitle", f"title={title!r}")
    c.check("merge preserves outline (M6)", len(r.outline) >= 1, f"outline={r.outline}")

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
