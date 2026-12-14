#!/usr/bin/env python3
"""Post-processing: metadata/outline/PDF-A integration plus the hardening
units (percent in output path, encrypted input, literal braces in stamps)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pdf"))
from _common import Checker, gtk_init, pdf_text, write  # noqa: E402

HTML = """<!doctype html><html><head><meta charset="utf-8">
<title>Post Proc Test</title><meta name="author" content="WebPrint QA">
<style>body{font-family:sans-serif}@page{size:A4;margin:18mm}</style></head>
<body><h1>Alpha Section</h1>__BODY__<h2>Beta Subsection</h2>__BODY2__</body></html>"""


def _simple_pdf(path, text="Alpha\nbody"):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(path, pagesize=(595, 842))
    c.drawString(40, 800, text)
    c.showPage()
    c.save()
    return path


def main():
    gtk_init()
    import outline as outline_mod
    import postprocess
    import stamp as stamp_mod
    import validate as validate_mod
    from webkit_engine import WebKitEngine

    work = tempfile.mkdtemp(prefix="wp_post_")
    c = Checker("postprocess")

    # --- M9: literal braces / unknown tokens must not raise ---------------
    src = _simple_pdf(os.path.join(work, "s.pdf"), "Alpha\nbody")
    try:
        stamp_mod.stamp_pdf(src, os.path.join(work, "stamped.pdf"),
                            header=("{page} of {pages} — {confidential}", None, None))
        c.check("stamp tolerates literal/unknown tokens (M9)", True)
    except Exception as e:  # noqa: BLE001
        c.check("stamp tolerates literal/unknown tokens (M9)", False, str(e))

    # --- M8: encrypted input is rejected cleanly --------------------------
    from pypdf import PdfReader, PdfWriter
    enc = os.path.join(work, "enc.pdf")
    w = PdfWriter()
    w.add_blank_page(width=200, height=200)
    w.encrypt("secret")
    with open(enc, "wb") as f:
        w.write(f)
    try:
        postprocess.apply(enc, os.path.join(work, "enc_out.pdf"))
        c.check("encrypted input rejected (M8)", False, "no error")
    except ValueError as e:
        c.check("encrypted input rejected (M8)", "encrypted" in str(e).lower(), str(e)[:50])
    except Exception as e:  # noqa: BLE001
        c.check("encrypted input rejected (M8)", False, f"{type(e).__name__}: {e}")

    # --- M7: output path containing '%' is written verbatim ---------------
    if postprocess.shutil.which(postprocess.GS):
        weird = os.path.join(work, "out%02d.pdf")
        try:
            postprocess.to_pdfa(src, weird, "2b")
            c.check("gs output path with '%' honored (M7)", os.path.exists(weird),
                    weird)
        except Exception as e:  # noqa: BLE001
            c.check("gs output path with '%' honored (M7)", False, str(e)[:80])
    else:
        c.skip("gs output path with '%' honored (M7)", "ghostscript missing")

    # --- integration: render + metadata + outline + PDF/A -----------------
    para = "".join(f"<p>{'lorem ipsum dolor sit amet ' * 12}</p>" for _ in range(30))
    html = write(os.path.join(work, "doc.html"),
                 HTML.replace("__BODY__", para).replace("__BODY2__", para[:len(para) // 2]))
    base = os.path.join(work, "base.pdf")
    final = os.path.join(work, "final.pdf")
    try:
        WebKitEngine().render(html, base)
    except Exception as e:  # noqa: BLE001
        c.check("engine render for postprocess", False, str(e))
        return c.done()

    _, hmeta = outline_mod.extract(html)
    meta = {"/Title": hmeta["title"], "/Author": hmeta["author"]}
    postprocess.apply(base, final, source_html=html, meta=meta, outline_spec="auto", pdfa="2b")

    r = PdfReader(final)
    raw = open(final, "rb").read()
    text = pdf_text(final)

    def walk(o):
        n = 0
        for it in o:
            n += walk(it) if isinstance(it, list) else 1
        return n

    c.check("pages preserved", len(r.pages) == len(PdfReader(base).pages))
    c.check("title from html", (r.metadata.title if r.metadata else None) == "Post Proc Test")
    c.check("author from html", (r.metadata.author if r.metadata else None) == "WebPrint QA")
    c.check("outline has headings", walk(r.outline) >= 2)
    c.check("pdfaid XMP", b"pdfaid" in raw and b"pdfaid:part" in raw)
    c.check("output intent", b"/OutputIntent" in raw)
    # PDF/A 6.1.3: the trailer must carry a two-element file /ID. Pinned here
    # directly so a pypdf rename (7.3 `_ID` -> 7.4 `_file_identifiers`) cannot
    # silently drop it when veraPDF is unavailable.
    ids = r.trailer.get("/ID")
    c.check("trailer file identifier",
            ids is not None and isinstance(ids, list) and len(ids) == 2,
            str(ids))
    c.check("text preserved", "Alpha Section" in text and "Beta Subsection" in text)

    if validate_mod.available():
        v = validate_mod.validate(final, "2b")
        c.check("veraPDF compliant", bool(v["compliant"]), f"failed={v['failed_rules']}")
    else:
        c.skip("veraPDF compliant", "run scripts/bootstrap-verapdf.sh")

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
