#!/usr/bin/env python3
"""Styled HTML header/footer via band overlays.

Native `@page` margin boxes render limited (text) content. For fully styled
header/footer *blocks* (logos, gradients, borders, columns) we render the
header and footer as their own small (band) documents — arbitrary HTML/CSS —
with the same engine, one band page per content page, then merge each band into
the corresponding margin. Bands cover only the margins, so content is preserved.

Subcommands:
  build-bands --content-pdf C [--header H] [--footer F] [--source-html S]
              [--header-mm N] [--footer-mm N] --out-dir DIR
  merge --content-pdf C [--header-pdf HP] [--footer-pdf FP]
        [--header-mm N] [--footer-mm N] --out final.pdf

Tokens in header/footer HTML: {page} {pages} {section} {title} {date}
"""
import argparse
import datetime
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MM2PT = 72.0 / 25.4
_TOKEN = re.compile(r"\{(page|pages|section|title|date)\}")


def _read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _write_text(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _geometry(content_pdf):
    """Exact band geometry from the content MediaBox (max over pages).

    Using the nearest *named* size would, e.g., map A4 landscape (297x210) to
    A5 and render a half-width band. The band must match the content width.
    """
    from pypdf import PdfReader
    reader = PdfReader(content_pdf)
    w_pt = h_pt = 0.0
    for page in reader.pages:
        w_pt = max(w_pt, float(page.mediabox.width))
        h_pt = max(h_pt, float(page.mediabox.height))
    return w_pt / MM2PT, h_pt / MM2PT, len(reader.pages)


def _per_page_data(content_pdf, count, source_html, title):
    sections = [""] * count
    title = title or ""
    if source_html:
        import outline as outline_mod
        import stamp as stamp_mod
        try:
            heads, meta = outline_mod.extract(source_html)
            title = title or meta.get("title") or ""
            items = outline_mod.assign_pages(content_pdf, heads)
            sections = stamp_mod.section_map(items, count)
        except Exception as e:  # noqa: BLE001
            print(f"overlay: section/title resolution failed: {e}", file=sys.stderr)
    today = datetime.date.today().isoformat()
    return [{"page": str(i + 1), "pages": str(count), "section": sections[i],
             "title": title, "date": today} for i in range(count)]


def _fill(text, data):
    # Token values can come from untrusted HTML (<title>, headings): escape them.
    return _TOKEN.sub(lambda m: html.escape(str(data.get(m.group(1), "")), quote=False), text)


def _band_html(fragment, w_mm, band_mm, data_list, first_fragment=None):
    pages = []
    for i, data in enumerate(data_list):
        frag = first_fragment if (i == 0 and first_fragment is not None) else fragment
        pages.append(f"<section class='wp-band'>{_fill(frag, data)}</section>")
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@page {{ size: {w_mm}mm {band_mm}mm; margin: 0; }}
html, body {{ margin: 0; padding: 0; }}
.wp-band {{ position: relative; width: {w_mm}mm; height: {band_mm - 0.4:.1f}mm;
           overflow: hidden; box-sizing: border-box; break-after: page; }}
.wp-band:last-child {{ break-after: auto; }}
</style></head><body>{''.join(pages)}</body></html>"""


def _check_band_fits(label, band_mm, content_margin_mm):
    if content_margin_mm is not None and band_mm > content_margin_mm + 0.1:
        print(f"warning: {label} band {band_mm:.1f}mm exceeds the page margin "
              f"{content_margin_mm:.1f}mm; it will overlap content",
              file=sys.stderr)


def build_bands(content_pdf, out_dir, header=None, footer=None, source_html=None,
                title="", header_mm=14.0, footer_mm=10.0,
                first_header=None, first_footer=None, content_margin_mm=None):
    os.makedirs(out_dir, exist_ok=True)
    w_mm, h_mm, count = _geometry(content_pdf)
    data = _per_page_data(content_pdf, count, source_html, title)
    if header:
        _check_band_fits("header", header_mm, content_margin_mm)
    if footer:
        _check_band_fits("footer", footer_mm, content_margin_mm)
    made = {}
    if header:
        first = _read_text(first_header) if first_header else None
        path = os.path.join(out_dir, "header.html")
        _write_text(path, _band_html(_read_text(header), w_mm, header_mm, data, first))
        made["header"] = path
    if footer:
        first = _read_text(first_footer) if first_footer else None
        path = os.path.join(out_dir, "footer.html")
        _write_text(path, _band_html(_read_text(footer), w_mm, footer_mm, data, first))
        made["footer"] = path
    return made


def _copy_outline(writer, reader):
    """Best-effort clone of the content PDF's bookmark tree onto the writer."""
    try:
        outline = reader.outline
    except Exception:  # noqa: BLE001
        return

    def clone(items, parent):
        last = None
        for it in items:
            if isinstance(it, list):
                clone(it, last)
                continue
            try:
                page = reader.get_destination_page_number(it)
            except Exception:  # noqa: BLE001
                continue
            last = writer.add_outline_item(it.title, page, parent=parent)

    clone(outline, None)


def merge(content_pdf, out_pdf, header_pdf=None, footer_pdf=None,
          header_mm=14.0, footer_mm=10.0):
    from pypdf import PdfReader, PdfWriter, Transformation
    content = PdfReader(content_pdf)
    header = PdfReader(header_pdf) if header_pdf else None
    footer = PdfReader(footer_pdf) if footer_pdf else None
    writer = PdfWriter()
    for i, page in enumerate(content.pages):
        page_w = float(page.mediabox.width)
        page_h = float(page.mediabox.height)
        # Attach the page to the writer before merging: pypdf >= 7 refuses
        # merge_transformed_page() on pages that do not belong to a writer.
        writer.add_page(page)
        target = writer.pages[-1]
        if header and i < len(header.pages):
            band = header.pages[i]
            band_w = float(band.mediabox.width) or page_w
            ty = page_h - header_mm * MM2PT
            target.merge_transformed_page(
                band, Transformation().scale(page_w / band_w, 1).translate(0, ty))
        if footer and i < len(footer.pages):
            band = footer.pages[i]
            band_w = float(band.mediabox.width) or page_w
            target.merge_transformed_page(
                band, Transformation().scale(page_w / band_w, 1).translate(0, 0))
    # A fresh writer drops the content document's metadata/outline; carry them.
    try:
        if content.metadata:
            writer.add_metadata({k: v for k, v in content.metadata.items() if v})
    except Exception:  # noqa: BLE001
        pass
    _copy_outline(writer, content)
    with open(out_pdf, "wb") as f:
        writer.write(f)
    return len(content.pages)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="webprint-overlay")
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build-bands")
    b.add_argument("--content-pdf", required=True)
    b.add_argument("--header", default=None)
    b.add_argument("--footer", default=None)
    b.add_argument("--first-header", default=None)
    b.add_argument("--first-footer", default=None)
    b.add_argument("--source-html", default=None)
    b.add_argument("--title", default="")
    b.add_argument("--header-mm", type=float, default=14.0)
    b.add_argument("--footer-mm", type=float, default=10.0)
    b.add_argument("--content-margin-mm", type=float, default=None,
                   help="page margin, to warn when a band would overlap content")
    b.add_argument("--out-dir", required=True)

    m = sub.add_parser("merge")
    m.add_argument("--content-pdf", required=True)
    m.add_argument("--header-pdf", default=None)
    m.add_argument("--footer-pdf", default=None)
    m.add_argument("--header-mm", type=float, default=14.0)
    m.add_argument("--footer-mm", type=float, default=10.0)
    m.add_argument("--out", required=True)

    args = ap.parse_args(argv)
    if args.cmd == "build-bands":
        os.makedirs(args.out_dir, exist_ok=True)
        made = build_bands(args.content_pdf, args.out_dir, args.header, args.footer,
                           args.source_html, args.title, args.header_mm, args.footer_mm,
                           args.first_header, args.first_footer, args.content_margin_mm)
        print(" ".join(f"{k}={v}" for k, v in made.items()) or "no bands")
    elif args.cmd == "merge":
        n = merge(args.content_pdf, args.out, args.header_pdf, args.footer_pdf,
                  args.header_mm, args.footer_mm)
        print(f"wrote {args.out} ({n} pages)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
