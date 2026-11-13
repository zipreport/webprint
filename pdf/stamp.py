"""Stamp headers/footers/page numbers onto a PDF (WebKitGTK has no CSS margin
boxes, so this is how WebPrint adds them).

An overlay is drawn per page with reportlab (embedded TTF, so PDF/A stays
valid) and merged with pypdf. Supported tokens in any segment:
    {page} {pages} {section} {title} {date}
`{section}` uses a per-page section map derived from the document headings.
"""
import datetime
import hashlib
import io
import re

from pypdf import PdfReader, PdfWriter
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

DEFAULT_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
MM = 72.0 / 25.4
_TOKEN = re.compile(r"\{(page|pages|section|title|date)\}")


def _fill(text, vars_):
    """Substitute known tokens only; leave literal braces untouched.

    `str.format` would raise (aborting the whole batch) on any literal `{` or
    unknown token in operator-supplied header/footer text.
    """
    return _TOKEN.sub(lambda m: str(vars_.get(m.group(1), "")), text)


def _font(name_hint, path):
    name = f"stampfont-{hashlib.sha1(path.encode()).hexdigest()[:10]}"
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name, path))
    return name


def _draw_row(c, segments, y, page_w, margin_pt, color, size, font):
    c.setFillColorRGB(*color)
    c.setFont(font, size)
    left, center, right = segments
    if left:
        c.drawString(margin_pt, y, left)
    if center:
        c.drawCentredString(page_w / 2.0, y, center)
    if right:
        c.drawRightString(page_w - margin_pt, y, right)


def stamp_pdf(infile, outfile, header=None, footer=None, sections=None, meta=None,
              font_path=DEFAULT_FONT, size=8, color=(0.4, 0.4, 0.4), margin_mm=15):
    """header/footer: (left, center, right) tuples of token strings (or None)."""
    reader = PdfReader(infile)
    writer = PdfWriter()
    fname = _font("stamp", font_path)
    today = datetime.date.today().isoformat()
    n = len(reader.pages)

    for i, page in enumerate(reader.pages, start=1):
        w = float(page.mediabox.width)
        h = float(page.mediabox.height)
        vars_ = {"page": str(i), "pages": str(n), "title": (meta or {}).get("/Title", ""),
                 "date": today, "section": ""}
        if sections and i - 1 < len(sections):
            vars_["section"] = sections[i - 1]

        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=(w, h))
        # Keep the footer baseline on-page even for very small margins.
        margin_pt = max(margin_mm * MM, 2.0 * size * 0.35 + 1.0)
        top_y = h - margin_pt / 2.0 - size * 0.35
        bot_y = margin_pt / 2.0 - size * 0.35
        if header:
            _draw_row(c, [_fill(s, vars_) if s else s for s in header],
                      top_y, w, margin_pt, color, size, fname)
        if footer:
            _draw_row(c, [_fill(s, vars_) if s else s for s in footer],
                      bot_y, w, margin_pt, color, size, fname)
        c.showPage()
        c.save()
        buf.seek(0)
        overlay = PdfReader(buf).pages[0]
        # Attach before merging: pypdf >= 7 refuses merge_page() on detached pages.
        writer.add_page(page)
        writer.pages[-1].merge_page(overlay)

    writer.add_metadata({k: v for k, v in (meta or {}).items() if v})
    with open(outfile, "wb") as f:
        writer.write(f)


def section_map(items, npages):
    """Map 1-based page -> running section title (last heading at or before it)."""
    out = [""] * npages
    cur = ""
    items = sorted(items, key=lambda it: it["page"])
    j = 0
    for p in range(1, npages + 1):
        while j < len(items) and items[j]["page"] <= p:
            cur = items[j]["title"]
            j += 1
        out[p - 1] = cur
    return out
