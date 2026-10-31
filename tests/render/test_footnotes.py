#!/usr/bin/env python3
"""CSS GCPM footnotes: parsing, pseudo-elements, page-bottom layout and space
reservation (the note body is painted in a reserved band above the footer)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import Checker, gtk_init, pdf_text, write  # noqa: E402


def main():
    import re
    import subprocess

    gtk_init()
    from webkit_engine import WebKitEngine

    work = tempfile.mkdtemp(prefix="wp_fn_")
    dump_path = os.path.join(work, "footnote-dump.txt")
    # The WebProcess reads this at spawn time; set it before the first render.
    os.environ["WEBPRINT_FOOTNOTE_DUMP"] = dump_path
    c = Checker("footnotes")

    def read_dump():
        records = []
        try:
            with open(dump_path, encoding="utf-8", errors="replace") as f:
                for line in f:
                    parts = line.rstrip("\n").split(" ", 4)
                    if len(parts) < 5:
                        continue
                    records.append({"page": int(parts[0]), "reserved": float(parts[1]),
                                    "line_spacing": float(parts[2]), "lines": int(parts[3]),
                                    "text": parts[4]})
        except OSError:
            pass
        return records

    def first_page_words(pdf):
        xml = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True,
                             text=True, timeout=30).stdout.split("</page>", 1)[0]
        words = []
        for m in re.finditer(
                r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)"[^>]*>([^<]+)</word>',
                xml):
            words.append({"x0": float(m.group(1)), "y0": float(m.group(2)),
                          "x1": float(m.group(3)), "y1": float(m.group(4)),
                          "text": m.group(5)})
        return words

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

    # The call marker must sit at the inline reference point, after the
    # preceding text, not at the content-box left edge.
    call = write(os.path.join(work, "call.html"),
                 '<style>@page{size:A4;margin:20mm}'
                 '::footnote-call{content:"CALLMARK"}'
                 '::footnote-marker{content:"NOTEMARK "}'
                 'body{font-family:sans-serif}</style>'
                 '<body><p>CALLHERE<span style="float:footnote">NOTE</span> tail</p></body>')
    call_out = os.path.join(work, "call.pdf")
    try:
        WebKitEngine().render(call, call_out)
        xml = subprocess.run(["pdftotext", "-bbox", call_out, "-"], capture_output=True,
                             text=True, timeout=30).stdout.split("</page>", 1)[0]
        boxes = {}
        for m in re.finditer(r'<word xMin="([\d.]+)" yMin="[\d.]+" xMax="([\d.]+)"[^>]*>([^<]+)</word>',
                             xml):
            boxes[m.group(3)] = (float(m.group(1)), float(m.group(2)))
        ref = boxes.get("CALLHERE")
        mark = boxes.get("CALLMARK")
        c.check("call marker x matches CALLMARK",
                ref is not None and mark is not None and abs(mark[0] - ref[1]) <= 3.0,
                f"ref={ref} mark={mark}")
    except Exception as e:  # noqa: BLE001
        c.check("call marker x matches CALLMARK", False, str(e))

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

    # The measured line model and the painter must agree: the dump's line count
    # equals the number of painted baselines for the note, and its text is the
    # same text the painter drew.
    try:
        from pypdf import PdfReader
        page_h = float(PdfReader(long_out).pages[0].mediabox.height)
        note_words = [w for w in first_page_words(long_out) if w["y0"] > page_h * 0.5]
        ys = sorted(w["y0"] for w in note_words)
        painted_lines = 0
        previous = None
        for y in ys:
            if previous is None or y - previous > 2.0:
                painted_lines += 1
            previous = y
        records = read_dump()
        rec = records[0] if records else None
        dump_words = set(re.findall(r"[A-Za-z0-9]+", rec["text"])) if rec else set()
        painted_words = set(re.findall(r"[A-Za-z0-9]+", " ".join(w["text"] for w in note_words)))
        c.check("measured lines match painted lines",
                rec is not None and rec["lines"] == painted_lines and dump_words
                and dump_words <= painted_words
                and rec["lines"] * rec["line_spacing"] <= rec["reserved"] + 0.5,
                f"dump={rec} painted={painted_lines} missing_words={sorted(dump_words - painted_words)[:5]}")
    except Exception as e:  # noqa: BLE001
        c.check("measured lines match painted lines", False, str(e))

    # Phase B: the footnote is drawn at the bottom of the page, numbered, and
    # the inline copy is hidden.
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

    # A note taller than the solver's 75% cap must be truncated to the
    # reserved band; the dropped tail must not appear in the dump or on paper,
    # and no note glyph may cross the content bottom.
    many = " ".join(f"LONGWORD{i}xx" for i in range(1, 301))
    contain = write(os.path.join(work, "contain.html"),
                    '<style>@page{size:A5;margin:15mm}body{font-family:sans-serif}</style>'
                    f'<body><p>Body<span style="float:footnote">CONTAINSTART {many} CONTAINTAIL</span>.</p></body>')
    contain_out = os.path.join(work, "contain.pdf")
    try:
        WebKitEngine(timeout=180).render(contain, contain_out)
        records = read_dump()
        rec = records[0] if records else None
        page_h = float(PdfReader(contain_out).pages[0].mediabox.height)
        content_bottom = page_h - 15.0 * 72.0 / 25.4
        note_words = [w for w in first_page_words(contain_out)
                      if w["text"].startswith(("LONGWORD", "CONTAIN"))]
        text = pdf_text(contain_out)
        c.check("note stays inside content box",
                rec is not None and "CONTAINSTART" in text and "CONTAINTAIL" not in text
                and rec["lines"] * rec["line_spacing"] <= rec["reserved"] + 0.5
                and note_words and max(w["y1"] for w in note_words) <= content_bottom + 1.0,
                f"dump={rec} max_y={max((w['y1'] for w in note_words), default=None):.1f} bottom={content_bottom:.1f} tail={'CONTAINTAIL' in text}")
    except Exception as e:  # noqa: BLE001
        c.check("note stays inside content box", False, str(e))

    # Two notes share the page's remaining band cumulatively: the first note
    # fits, the second one's tail is dropped.
    first_note = " ".join(f"FIRST{i}w" for i in range(1, 151))
    second_note = " ".join(f"SECOND{i}w" for i in range(1, 151))
    two = write(os.path.join(work, "twonote.html"),
                '<style>@page{size:A5;margin:15mm}body{font-family:sans-serif}</style>'
                '<body><p>Body'
                f'<span style="float:footnote">FIRSTNOTE {first_note} FIRSTTAIL</span>'
                f'<span style="float:footnote">SECONDNOTE {second_note} SECONDTAIL</span>'
                '.</p></body>')
    two_out = os.path.join(work, "twonote.pdf")
    try:
        WebKitEngine(timeout=180).render(two, two_out)
        records = read_dump()
        text = " ".join(r["text"] for r in records)
        c.check("two notes share the reserved band cumulatively",
                "FIRSTNOTE" in text and "FIRSTTAIL" in text and "SECONDTAIL" not in text,
                f"first_tail={'FIRSTTAIL' in text} second_tail={'SECONDTAIL' in text} lines={[r['lines'] for r in records]}")
    except Exception as e:  # noqa: BLE001
        c.check("two notes share the reserved band cumulatively", False, str(e))

    # A reused (warm) PrintContext must reset the fallback flag between
    # documents: a vertical document falls back, the next horizontal one must
    # still use the reserved band.
    from webkit_engine import WebKitSession
    warm_v = write(os.path.join(work, "warmv.html"),
                   '<style>@page{size:A5;margin:15mm}'
                   'body{writing-mode:vertical-rl;font-family:sans-serif}</style>'
                   '<body><p>Body<span style="float:footnote">WARMVNOTE</span></p></body>')
    warm_h = write(os.path.join(work, "warmh.html"),
                   '<style>@page{size:A5;margin:15mm}body{font-family:sans-serif}</style>'
                   '<body><p>Body<span style="float:footnote">WARMHNOTE</span>.</p></body>')
    warm_h_out = os.path.join(work, "warmh.pdf")
    session = WebKitSession()
    try:
        session.render(warm_v, os.path.join(work, "warmv.pdf"))
        session.render(warm_h, warm_h_out)
        records = read_dump()
        rec = records[0] if records else None
        page_h = float(PdfReader(warm_h_out).pages[0].mediabox.height)
        content_bottom = page_h - 15.0 * 72.0 / 25.4
        note_words = [w for w in first_page_words(warm_h_out) if w["text"].startswith("WARMH")]
        c.check("fallback flag resets between renders",
                rec is not None and rec["reserved"] > 0 and rec["lines"] > 0
                and note_words and max(w["y1"] for w in note_words) <= content_bottom + 1.0,
                f"dump={rec} max_y={max((w['y1'] for w in note_words), default=None)} bottom={content_bottom:.1f}")
    finally:
        session.close()

    # Footnotes reserve space in the page content box, so a document with
    # footnotes needs at least as many pages as the same document without them,
    # and repeated renders must paginate identically.
    from pypdf import PdfReader
    para = f"<p>{'lorem ipsum dolor sit amet ' * 30}</p>"
    no_fn = write(os.path.join(work, "nofn.html"),
                  '<style>@page{size:A5;margin:18mm}body{font-family:sans-serif}</style>'
                  '<body>' + para * 40 + '</body>')
    with_fn = write(os.path.join(work, "withfn.html"),
                    '<style>@page{size:A5;margin:18mm}'
                    'body{font-family:sans-serif}</style>'
                    '<body>' + "".join(
                        f"<p>{'lorem ipsum dolor sit amet ' * 30}"
                        f"<span style='float:footnote'>note</span></p>" for _ in range(40))
                    + '</body>')
    counter_doc = write(os.path.join(work, "counter.html"),
                        '<style>@page{size:A5;margin:18mm;'
                        '@bottom-right{content:counter(pages)}}'
                        'body{font-family:sans-serif}</style>'
                        '<body>' + para * 40 + '</body>')
    try:
        WebKitEngine(timeout=180).render(no_fn, os.path.join(work, "nofn.pdf"))
        WebKitEngine(timeout=180).render(with_fn, os.path.join(work, "withfn.pdf"))
        pw = len(PdfReader(os.path.join(work, "nofn.pdf")).pages)
        pf = len(PdfReader(os.path.join(work, "withfn.pdf")).pages)
        WebKitEngine(timeout=180).render(with_fn, os.path.join(work, "withfn2.pdf"))
        pf2 = len(PdfReader(os.path.join(work, "withfn2.pdf")).pages)
        ft = pdf_text(os.path.join(work, "withfn.pdf"))
        c.check("footnotes reserve space and are stable",
                pf >= pw and pf == pf2 and "note" in ft,
                f"with={pf}/{pf2} without={pw}")
        WebKitEngine(timeout=180).render(counter_doc, os.path.join(work, "counter.pdf"))
        cp = len(PdfReader(os.path.join(work, "counter.pdf")).pages)
        counter_words = [w["text"] for w in first_page_words(os.path.join(work, "counter.pdf"))]
        c.check("counter(pages) matches the page count",
                str(cp) in counter_words, f"pages={cp} words={counter_words[-5:]}")
    except Exception as e:  # noqa: BLE001
        c.check("footnotes do not affect pagination and are stable", False, str(e))

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
