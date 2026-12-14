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

DEFAULT_STAMP_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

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


def _copy_outline(writer, reader):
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


def apply_metadata(infile, outfile, meta, outline_items=None):
    reader = PdfReader(infile)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    existing = dict(reader.metadata or {})
    existing.update({k: v for k, v in (meta or {}).items() if v})
    if existing:
        writer.add_metadata(existing)
    if outline_items:
        _add_outline(writer, outline_items)
    else:
        _copy_outline(writer, reader)
    with open(outfile, "wb") as f:
        writer.write(f)


_XMP = """<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/">
   <pdfaid:part>{part}</pdfaid:part>
   <pdfaid:conformance>{conf}</pdfaid:conformance>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>"""


def _add_output_intent_and_xmp(src, dst, part):
    """Add a PDF/A OutputIntent (ICCBased sRGB) and pdfaid XMP to `src`.

    Done in Python rather than through Ghostscript's `PDFA_def.ps`, because gs
    only reads the ICC profile via the PostScript `file` operator, which some
    distro builds refuse even under `-dNOSAFER`/`--permit-file-read`.
    """
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import (ArrayObject, ByteStringObject, DecodedStreamObject,
                               DictionaryObject, NameObject, NumberObject,
                               TextStringObject)
    icc = open(ICC, "rb").read()

    reader = PdfReader(src)
    writer = PdfWriter()
    writer.append(reader)
    if reader.metadata:
        writer.add_metadata({k: v for k, v in reader.metadata.items() if v})
    # PDF/A 6.1.3: the trailer must carry a two-element file /ID.
    # pypdf <= 7.3 stored it in `_ID`; 7.4 renamed the state to
    # `_file_identifiers` and exposes the public generate_file_identifiers().
    if hasattr(writer, "generate_file_identifiers"):
        writer.generate_file_identifiers()
    else:
        file_id = ByteStringObject(os.urandom(16))
        writer._ID = ArrayObject([file_id, file_id])

    icc_stream = DecodedStreamObject()
    icc_stream.set_data(icc)
    icc_stream[NameObject("/N")] = NumberObject(3)
    icc_stream[NameObject("/Alternate")] = NameObject("/DeviceRGB")
    icc_ref = writer._add_object(icc_stream)

    intent = DictionaryObject()
    intent[NameObject("/Type")] = NameObject("/OutputIntent")
    intent[NameObject("/S")] = NameObject("/GTS_PDFA1")
    intent[NameObject("/OutputConditionIdentifier")] = TextStringObject("sRGB")
    intent[NameObject("/Info")] = TextStringObject("sRGB IEC61966-2.1")
    intent[NameObject("/DestOutputProfile")] = icc_ref
    intent_ref = writer._add_object(intent)

    xmp = DecodedStreamObject()
    xmp.set_data(_XMP.format(part=part, conf="B").encode("utf-8"))
    xmp[NameObject("/Type")] = NameObject("/Metadata")
    xmp[NameObject("/Subtype")] = NameObject("/XML")
    xmp_ref = writer._add_object(xmp)

    root = writer._root_object
    root[NameObject("/OutputIntents")] = ArrayObject([intent_ref])
    root[NameObject("/Metadata")] = xmp_ref

    with open(dst, "wb") as f:
        writer.write(f)


def to_pdfa(infile, outfile, part="2b"):
    """Convert to PDF/A: Ghostscript normalizes content (RGB, fonts), then the
    OutputIntent + pdfaid XMP are added in Python (see above). gs writes to a
    neutral temp path because it treats `%` in `-sOutputFile` as a page pattern.
    """
    level = {"2b": "2", "3b": "3"}.get(part, "2")
    fd, gsout = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)
    os.remove(gsout)
    try:
        subprocess.run(
            [GS, "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=pdfwrite",
             f"-dPDFA={level}", "-dPDFACompatibilityPolicy=1",
             "-sColorConversionStrategy=RGB", f"-sOutputFile={gsout}", infile],
            check=True, capture_output=True, timeout=300)
        _add_output_intent_and_xmp(gsout, outfile, level)
    finally:
        try:
            os.remove(gsout)
        except OSError:
            pass


def apply(infile, outfile, source_html=None, meta=None, outline_spec="auto", pdfa="none",
          header=None, footer=None, stamp_font=None, stamp_size=8,
          stamp_margin=15):
    meta = dict(meta or {})
    meta.setdefault("/Creator", "WebPrint")
    meta.setdefault("/Producer", "WebKitGTK + WebPrint")

    if PdfReader(infile).is_encrypted:
        raise ValueError(f"encrypted input PDF is not supported: {infile}")

    headings = None
    if source_html and (outline_spec == "auto" or header or footer):
        headings = build_outline_items(source_html, infile)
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
            import stamp as stamp_mod  # lazy: reportlab only when stamping
            nxt = tmpname()
            sec_src = headings if headings is not None else items
            npages = len(PdfReader(infile).pages)
            sections = stamp_mod.section_map(sec_src, npages) if sec_src else None
            stamp_mod.stamp_pdf(cur, nxt, header=header, footer=footer, sections=sections,
                                meta=meta, font_path=stamp_font or stamp_mod.DEFAULT_FONT,
                                size=stamp_size, margin_mm=stamp_margin)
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
    a.add_argument("--stamp-font", default=DEFAULT_STAMP_FONT)
    a.add_argument("--stamp-size", type=float, default=8)
    a.add_argument("--stamp-margin-mm", type=float, default=15)
    args = ap.parse_args(argv)

    def segments(side):
        left, center, right = getattr(args, f"{side}_left"), getattr(args, f"{side}_center"), getattr(args, f"{side}_right")
        side_val = getattr(args, side)
        if left is None and center is None and right is None:
            center = side_val
        elif center is None and side_val is not None:
            center = side_val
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
