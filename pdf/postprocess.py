#!/usr/bin/env python3
"""WebPrint PDF post-processing: metadata, outline, PDF/A.

The engine emits plain (vector, tagged-less) PDF. This stage adds what the
render path does not provide:
  * document Info metadata (from the HTML or CLI), written with pypdf;
  * a bookmark outline derived from the HTML heading structure (pypdf);
  * optional PDF/A-2b/3b via Ghostscript + PDFA_def.ps, which is the only
    reliable way to get a conformant RGB OutputIntent (verified with veraPDF).

Pipeline for PDF/A: pypdf adds Info + outline, then Ghostscript is the final
step and preserves both while adding the OutputIntent and pdfaid XMP.

Usage:
  postprocess.py apply in.pdf -o out.pdf [--source-html FILE] [--outline auto|FILE.json|none]
      [--title T] [--author A] [--subject S] [--keywords K]
      [--pdfa 2b|3b|none] [--creator C] [--producer P]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

from pypdf import PdfReader, PdfWriter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import outline as outline_mod  # noqa: E402
import stamp as stamp_mod  # noqa: E402

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
GS = os.environ.get("WEBPRINT_GS", "gs")
ICC = os.environ.get("WEBPRINT_ICC", os.path.join(ASSETS, "srgb.icc"))


def build_outline_items(source_html, pdf_path):
    heads, _ = outline_mod.extract(source_html)
    return outline_mod.assign_pages(pdf_path, heads)


def _add_outline(writer, items):
    stack = []
    for it in items:
        while stack and stack[-1][0] >= it["level"]:
            stack.pop()
        parent = stack[-1][1] if stack else None
        node = writer.add_outline_item(it["title"], max(it["page"] - 1, 0), parent=parent)
        stack.append((it["level"], node))


def apply_metadata(infile, outfile, meta, outline_items=None):
    reader = PdfReader(infile)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.add_metadata({k: v for k, v in meta.items() if v})
    if outline_items:
        _add_outline(writer, outline_items)
    with open(outfile, "wb") as f:
        writer.write(f)


def to_pdfa(infile, outfile, part="2b"):
    """Ghostscript PDF/A pass using PDFA_def.ps (adds OutputIntent + pdfaid XMP)."""
    level = {"2b": "2", "3b": "3"}.get(part, "2")
    ps = open(os.path.join(ASSETS, "PDFA_def.ps")).read().replace(
        "__ICC__", os.path.abspath(ICC))
    fd, psfile = tempfile.mkstemp(suffix=".ps")
    os.write(fd, ps.encode("latin-1"))
    os.close(fd)
    try:
        subprocess.run(
            [GS, "-q", "-dNOPAUSE", "-dBATCH", "-dNOSAFER", "-sDEVICE=pdfwrite",
             f"-dPDFA={level}", "-dPDFACompatibilityPolicy=1",
             "-sColorConversionStrategy=RGB", f"-sOutputFile={outfile}",
             psfile, infile], check=True, capture_output=True, timeout=300)
    finally:
        os.remove(psfile)


def apply(infile, outfile, source_html=None, meta=None, outline_spec="auto", pdfa="none",
          header=None, footer=None, stamp_font=stamp_mod.DEFAULT_FONT, stamp_size=8,
          stamp_margin=15):
    meta = dict(meta or {})
    meta.setdefault("/Creator", "WebPrint")
    meta.setdefault("/Producer", "WebKitGTK + WebPrint")

    headings = build_outline_items(source_html, infile) if source_html else None
    items = None
    if outline_spec == "auto":
        items = headings
    elif outline_spec not in ("auto", "none", None):
        items = json.load(open(outline_spec))

    tmps = []

    def tmpname():
        fd, p = tempfile.mkstemp(suffix=".pdf")
        os.close(fd)
        tmps.append(p)
        return p

    try:
        cur = infile
        if header or footer:
            nxt = tmpname()
            sec_src = headings if headings is not None else items
            npages = len(PdfReader(infile).pages)
            sections = stamp_mod.section_map(sec_src, npages) if sec_src else None
            stamp_mod.stamp_pdf(cur, nxt, header=header, footer=footer, sections=sections,
                                meta=meta, font_path=stamp_font, size=stamp_size,
                                margin_mm=stamp_margin)
            cur = nxt
        nxt = tmpname()
        apply_metadata(cur, nxt, meta, items)              # Info + outline (after stamp)
        cur = nxt
        if pdfa and pdfa != "none":
            to_pdfa(cur, outfile, pdfa)                    # gs adds OI + pdfaid XMP
        else:
            shutil.copyfile(cur, outfile)
    finally:
        for p in tmps:
            try:
                os.remove(p)
            except OSError:
                pass
    return {"outline_items": len(items or []), "pdfa": pdfa,
            "header": bool(header), "footer": bool(footer)}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="webprint-pdf")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("apply")
    a.add_argument("input")
    a.add_argument("-o", "--output", required=True)
    a.add_argument("--source-html", default=None)
    a.add_argument("--outline", default="auto", help="auto|none|FILE.json")
    a.add_argument("--title", default=None)
    a.add_argument("--author", default=None)
    a.add_argument("--subject", default=None)
    a.add_argument("--keywords", default=None)
    a.add_argument("--creator", default=None)
    a.add_argument("--producer", default=None)
    a.add_argument("--pdfa", default="none", choices=["none", "2b", "3b"])
    for side in ("header", "footer"):
        a.add_argument(f"--{side}", default=None, help=f"{side} center text (tokens: {{page}} {{pages}} {{section}} {{title}} {{date}})")
        a.add_argument(f"--{side}-left", default=None)
        a.add_argument(f"--{side}-center", default=None)
        a.add_argument(f"--{side}-right", default=None)
    a.add_argument("--stamp-font", default=stamp_mod.DEFAULT_FONT)
    a.add_argument("--stamp-size", type=float, default=8)
    a.add_argument("--stamp-margin-mm", type=float, default=15)
    args = ap.parse_args(argv)

    def segments(side):
        left, center, right = getattr(args, f"{side}_left"), getattr(args, f"{side}_center"), getattr(args, f"{side}_right")
        if left is None and center is None and right is None:
            center = getattr(args, side)
        if left is None and center is None and right is None:
            return None
        return (left, center, right)

    meta = {}
    if args.source_html:
        _, hmeta = outline_mod.extract(args.source_html)
        for key, tag in (("title", "/Title"), ("author", "/Author"),
                         ("description", "/Subject"), ("keywords", "/Keywords")):
            if hmeta.get(key):
                meta[tag] = hmeta[key]
    for flag, tag in ((args.title, "/Title"), (args.author, "/Author"),
                      (args.subject, "/Subject"), (args.keywords, "/Keywords"),
                      (args.creator, "/Creator"), (args.producer, "/Producer")):
        if flag:
            meta[tag] = flag

    info = apply(args.input, args.output, source_html=args.source_html, meta=meta,
                 outline_spec=args.outline, pdfa=args.pdfa,
                 header=segments("header"), footer=segments("footer"),
                 stamp_font=args.stamp_font, stamp_size=args.stamp_size,
                 stamp_margin=args.stamp_margin_mm)
    print(f"wrote {args.output}  outline_items={info['outline_items']} pdfa={info['pdfa']} "
          f"header={info['header']} footer={info['footer']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
