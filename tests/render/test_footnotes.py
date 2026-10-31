#!/usr/bin/env python3
"""CSS GCPM footnotes: parsing, pseudo-elements, page-bottom layout and space
reservation (the note body is painted in a reserved band above the footer)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import Checker, gtk_init, pdf_text, write  # noqa: E402


def main():
    gtk_init()
    from webkit_engine import WebKitEngine

    work = tempfile.mkdtemp(prefix="wp_fn_")
    c = Checker("footnotes")

    fn = write(os.path.join(work, "fn.html"),
               '<style>body{font-family:sans-serif}</style>'
               '<body><p>Text<span style="float:footnote">FOOTNOTE</span> more</p></body>')
    out = os.path.join(work, "fn.pdf")
    try:
        WebKitEngine().render(fn, out)
        c.check("float: footnote parses and renders", "FOOTNOTE" in pdf_text(out))
    except Exception as e:  # noqa: BLE001
        c.check("float: footnote parses and renders", False, str(e))

    pe = write(os.path.join(work, "pe.html"),
               '<style>a::footnote-call{content:"*";}'
               'p::footnote-marker{content:"[FN]";}body{font-family:sans-serif}</style>'
               '<body><p>text <a href="#">ref</a></p></body>')
    out2 = os.path.join(work, "pe.pdf")
    try:
        WebKitEngine().render(pe, out2)
        c.check("footnote pseudo-elements parse", "text" in pdf_text(out2))
    except Exception as e:  # noqa: BLE001
        c.check("footnote pseudo-elements parse", False, str(e))

    # P21: ::footnote-call / ::footnote-marker content and style must apply.
    p21 = write(os.path.join(work, "p21.html"),
                '<style>@page{size:A4;margin:20mm}'
                '::footnote-call{content:"*";}'
                '::footnote-marker{content:"[" counter(footnote) "] ";font-weight:bold;}'
                'body{font-family:sans-serif}</style>'
                '<body><p>Bodyword<span style="float:footnote">Footnoteword</span>.</p></body>')
    out4 = os.path.join(work, "p21.pdf")
    try:
        WebKitEngine().render(p21, out4)
        t4 = pdf_text(out4)
        c.check("footnote pseudo content applies (P21)", "[1]" in t4 and "*" in t4,
                t4.replace("\n", " ")[:80])
    except Exception as e:  # noqa: BLE001
        c.check("footnote pseudo content applies (P21)", False, str(e))

    # Long footnotes wrap and grow upwards instead of being clipped/overlapping.
    long_words = " ".join(f"W{i}" for i in range(1, 61))
    longfn = write(os.path.join(work, "longfn.html"),
                   '<style>@page{size:A5;margin:15mm}body{font-family:sans-serif}</style>'
                   f'<body><p>Body<span style="float:footnote">FNSTART {long_words} FNLONGEND</span>.</p></body>')
    long_out = os.path.join(work, "longfn.pdf")
    try:
        WebKitEngine().render(longfn, long_out)
        lt = pdf_text(long_out)
        c.check("long footnote is not clipped",
                "FNSTART" in lt and "FNLONGEND" in lt, lt.replace("\n", " ")[:80])
    except Exception as e:  # noqa: BLE001
        c.check("long footnote is not clipped", False, str(e))

    # Phase B: the footnote is drawn at the bottom of the page, numbered, and
    # the inline copy is hidden.
    import re
    import subprocess
    from pypdf import PdfReader
    fb = write(os.path.join(work, "fb.html"),
               '<style>@page{size:A4;margin:20mm}body{font-family:sans-serif}</style>'
               '<body><p>Bodyword here<span style="float:footnote">Footnoteword text</span>.</p></body>')
    out3 = os.path.join(work, "fb.pdf")
    try:
        WebKitEngine(timeout=120).render(fb, out3)
        xml = subprocess.run(["pdftotext", "-bbox", out3, "-"], capture_output=True,
                             text=True, timeout=30).stdout.split("</page>", 1)[0]
        ys = {}
        for m in re.finditer(r'<word xMin="[\d.]+" yMin="([\d.]+)"[^>]*>(\w+)</word>', xml):
            ys.setdefault(m.group(2), float(m.group(1)))
        page_h = float(PdfReader(out3).pages[0].mediabox.height)
        c.check("footnote drawn near the page bottom",
                "Footnoteword" in ys and "Bodyword" in ys and ys["Footnoteword"] > page_h * 0.85,
                f"fn_y={ys.get('Footnoteword')} body_y={ys.get('Bodyword')} h={page_h:.0f}")
        c.check("inline footnote copy hidden",
                pdf_text(out3).count("Footnoteword") == 1,
                f"count={pdf_text(out3).count('Footnoteword')}")
        body_word_ys = [float(m.group(1)) for m in
                        re.finditer(r'<word xMin="[\d.]+" yMin="([\d.]+)"[^>]*>(Bodyword|here)</word>', xml)]
        c.check("footnote area does not overlap body content",
                "Footnoteword" in ys and body_word_ys
                and ys["Footnoteword"] > max(body_word_ys),
                f"fn_y={ys.get('Footnoteword')} body_max={max(body_word_ys) if body_word_ys else None}")
        call_ys = [float(m.group(1)) for m in
                   re.finditer(r'<word xMin="[\d.]+" yMin="([\d.]+)"[^>]*>1</word>', xml)]
        c.check("call marker drawn near the reference",
                any(y < page_h * 0.3 for y in call_ys), f"ys={call_ys}")
    except Exception as e:  # noqa: BLE001
        c.check("footnote drawn near the page bottom", False, str(e))

    # Footnotes reserve space in the page content box, so a document with
    # footnotes needs at least as many pages as the same document without them,
    # and repeated renders must paginate identically.
    from pypdf import PdfReader
    para = f"<p>{'lorem ipsum dolor sit amet ' * 30}</p>"
    no_fn = write(os.path.join(work, "nofn.html"),
                  '<style>@page{size:A5;margin:18mm}body{font-family:sans-serif}</style>'
                  '<body>' + para * 40 + '</body>')
    with_fn = write(os.path.join(work, "withfn.html"),
                    '<style>@page{size:A5;margin:18mm}body{font-family:sans-serif}</style>'
                    '<body>' + para * 40 + '</body>')
    with_fn = write(os.path.join(work, "withfn.html"),
                    '<style>@page{size:A5;margin:18mm;'
                    '@bottom-right{content:counter(pages)}}'
                    'body{font-family:sans-serif}</style>'
                    '<body>' + "".join(
                        f"<p>{'lorem ipsum dolor sit amet ' * 30}"
                        f"<span style='float:footnote'>note</span></p>" for _ in range(40))
                    + '</body>')
    try:
        WebKitEngine(timeout=180).render(no_fn, os.path.join(work, "nofn.pdf"))
        WebKitEngine(timeout=180).render(with_fn, os.path.join(work, "withfn.pdf"))
        pw = len(PdfReader(os.path.join(work, "nofn.pdf")).pages)
        pf = len(PdfReader(os.path.join(work, "withfn.pdf")).pages)
        WebKitEngine(timeout=180).render(with_fn, os.path.join(work, "withfn2.pdf"))
        pf2 = len(PdfReader(os.path.join(work, "withfn2.pdf")).pages)
        ft = pdf_text(os.path.join(work, "withfn.pdf"))
        c.check("footnotes reserve space and are stable",
                pf >= pw and pf == pf2 and "note" in ft and str(pf) in ft,
                f"with={pf}/{pf2} without={pw} counter(pages)={str(pf) in ft}")
    except Exception as e:  # noqa: BLE001
        c.check("footnotes do not affect pagination and are stable", False, str(e))

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
