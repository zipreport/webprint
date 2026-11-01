#!/usr/bin/env python3
"""CSS GCPM footnotes: parsing, pseudo-elements, page-bottom layout and space
reservation (the note body is painted in a reserved band above the footer)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import Checker, gtk_init, pdf_text, write  # noqa: E402
from pypdf import PdfReader  # noqa: E402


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

    # The solver must stop at the real content bottom: a single page with one
    # footnote stays one page (previously emitted an empty second page).
    onepage = write(os.path.join(work, "onepage.html"),
                    '<style>@page{size:A4;margin:20mm}</style>'
                    '<body><p>Text<span style="float:footnote">FOOTNOTE</span> more</p></body>')
    onepage_out = os.path.join(work, "onepage.pdf")
    try:
        WebKitEngine().render(onepage, onepage_out)
        reader = PdfReader(onepage_out)
        first_text = reader.pages[0].extract_text() or ""
        c.check("single-page footnote document stays one page",
                len(reader.pages) == 1 and "FOOTNOTE" in first_text,
                f"pages={len(reader.pages)}")
    except Exception as e:  # noqa: BLE001
        c.check("single-page footnote document stays one page", False, str(e))

    # A page-height wrapper (html, body and the content div all height:100%)
    # must not add a blank trailing page: the solver bounds by ink, not by
    # block-box bottoms.
    wrapper = write(os.path.join(work, "wrapper.html"),
                    '<style>@page{size:A4;margin:20mm}'
                    'html,body{height:100%;margin:0}'
                    '.wrap{height:100%}body{font-family:sans-serif}</style>'
                    '<body><div class="wrap">Text<span style="float:footnote">WRAPNOTE</span> more</div></body>')
    wrapper_out = os.path.join(work, "wrapper.pdf")
    try:
        WebKitEngine().render(wrapper, wrapper_out)
        reader = PdfReader(wrapper_out)
        wrapper_text = pdf_text(wrapper_out)
        c.check("page-height wrapper stays one page",
                len(reader.pages) == 1 and "WRAPNOTE" in wrapper_text,
                f"pages={len(reader.pages)} note={'WRAPNOTE' in wrapper_text}")
    except Exception as e:  # noqa: BLE001
        c.check("page-height wrapper stays one page", False, str(e))

    # A full page of text plus a footnote must keep its last word and must not
    # gain a blank trailing page.
    full_para = "<p>fullpage body text words fill the content box</p>"
    fullpage = write(os.path.join(work, "fullpage.html"),
                     '<style>@page{size:A4;margin:20mm}'
                     'html,body{height:100%;margin:0}'
                     'body{font-family:sans-serif}</style>'
                     '<body><div style="height:100%">' + full_para * 26
                     + '<p>LASTWORDFULLPAGE<span style="float:footnote">FULLPAGENOTE</span></p>'
                     + '</div></body>')
    fullpage_out = os.path.join(work, "fullpage.pdf")
    try:
        WebKitEngine(timeout=120).render(fullpage, fullpage_out)
        reader = PdfReader(fullpage_out)
        pages = [p for p in pdf_text(fullpage_out).split("\f") if p.strip()]
        c.check("full-page document with footnote keeps last word and no blank page",
                len(reader.pages) == len(pages) and pages
                and "LASTWORDFULLPAGE" in pages[-1] and "FULLPAGENOTE" in pages[-1],
                f"pages={len(reader.pages)} nonempty={len(pages)} "
                f"last_word={pages[-1].find('LASTWORDFULLPAGE') if pages else None}")
    except Exception as e:  # noqa: BLE001
        c.check("full-page document with footnote keeps last word and no blank page", False, str(e))

    # A background-only page-height wrapper is not ink. The footnote call text
    # keeps the solver running; the document stays one page.
    bgwrap = write(os.path.join(work, "bgwrap.html"),
                   '<style>@page{size:A4;margin:20mm}'
                   'html,body{height:100%;margin:0}'
                   '.wrap{height:100%;background:#dddddd}'
                   'body{font-family:sans-serif}</style>'
                   '<body><div class="wrap">Body call'
                   '<span style="float:footnote">BGWRAPNOTE</span></div></body>')
    bgwrap_out = os.path.join(work, "bgwrap.pdf")
    try:
        WebKitEngine().render(bgwrap, bgwrap_out)
        reader = PdfReader(bgwrap_out)
        bg_text = pdf_text(bgwrap_out)
        c.check("background-only page-height wrapper stays one page",
                len(reader.pages) == 1 and "BGWRAPNOTE" in bg_text,
                f"pages={len(reader.pages)} note={'BGWRAPNOTE' in bg_text}")
    except Exception as e:  # noqa: BLE001
        c.check("background-only page-height wrapper stays one page", False, str(e))

    # A footnote call sitting just inside the initial page boundary oscillates
    # between reserved and unreserved slices (the solver cannot converge). The
    # bounded full-height slices must keep both pages non-empty, and the painter
    # must use the bottom-margin fallback (its text starts at contentBottom, not
    # inside a shortened band).
    ncpage = write(os.path.join(work, "nonconverge.html"),
                   '<style>@page{size:A4;margin:20mm}body{font-family:sans-serif}</style>'
                   '<body><p>FIRSTPAGE</p>'
                   '<div style="position:absolute;top:900px">BOUNDARYCALL'
                   '<span style="float:footnote">BOUNDARYNOTE</span></div></body>')
    ncpage_out = os.path.join(work, "nonconverge.pdf")
    try:
        WebKitEngine(timeout=120).render(ncpage, ncpage_out)
        reader = PdfReader(ncpage_out)
        pages = [p for p in pdf_text(ncpage_out).split("\f") if p.strip()]
        page_h = float(reader.pages[0].mediabox.height)
        content_bottom = page_h - 20.0 * 72.0 / 25.4
        footer_top = page_h - 20.0 * 72.0 / 25.4 * 0.5 - 2.0 * 72.0 / 96.0
        note_words = [w for w in first_page_words(ncpage_out) if w["text"] == "BOUNDARYNOTE"]
        c.check("non-convergence keeps bounded slices and fallback painting",
                len(reader.pages) == 2 and len(pages) == 2
                and "FIRSTPAGE" in pages[0]
                and pdf_text(ncpage_out).count("BOUNDARYNOTE") == 1
                and note_words
                and min(w["y0"] for w in note_words) >= content_bottom - 0.5
                and max(w["y1"] for w in note_words) <= footer_top + 1.0,
                f"pages={len(reader.pages)} nonempty={len(pages)} "
                f"note_y0={min((w['y0'] for w in note_words), default=None)} "
                f"content_bottom={content_bottom:.1f} "
                f"note_y1={max((w['y1'] for w in note_words), default=None)} footer_top={footer_top:.1f}")
    except Exception as e:  # noqa: BLE001
        c.check("non-convergence keeps bounded slices and fallback painting", False, str(e))

    # Replaced content is ink: an image-only page plus a footnote call must keep
    # the image (and its page count) rather than treating the page as empty.
    img_png = ("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhK"
               "mMIQAAAABJRU5ErkJggg==")
    imgdoc = write(os.path.join(work, "image.html"),
                   '<style>@page{size:A4;margin:20mm}body{margin:0;font-family:sans-serif}</style>'
                   f'<body><img src="data:image/png;base64,{img_png}" '
                   'style="width:400px;height:400px">'
                   '<p>Image call<span style="float:footnote">IMAGENOTE</span></p></body>')
    img_out = os.path.join(work, "image.pdf")
    try:
        WebKitEngine().render(imgdoc, img_out)
        reader = PdfReader(img_out)
        with open(img_out, "rb") as f:
            has_image = b"/Image" in f.read()
        c.check("image-only page preserves the image and page count",
                len(reader.pages) == 1 and has_image and "IMAGENOTE" in pdf_text(img_out),
                f"pages={len(reader.pages)} image={has_image} "
                f"note={'IMAGENOTE' in pdf_text(img_out)}")
    except Exception as e:  # noqa: BLE001
        c.check("image-only page preserves the image and page count", False, str(e))

    # A positioned box after the first page is content too. Bounding the solver
    # to normal flow would drop it, so the footnote call makes the solver run
    # and both pages must survive.
    later = write(os.path.join(work, "later.html"),
                  '<style>@page{size:A4;margin:20mm}</style>'
                  '<body><p>PAGEONEBODY</p>'
                  '<div style="position:absolute;top:1200px">PAGETWOFLOAT</div>'
                  '<p>Note call<span style="float:footnote">LATERNOTE</span></p></body>')
    later_out = os.path.join(work, "later.pdf")
    try:
        WebKitEngine(timeout=120).render(later, later_out)
        page_texts = [p for p in pdf_text(later_out).split("\f") if p.strip()]
        c.check("positioned content on a later page survives",
                len(page_texts) == 2 and "PAGETWOFLOAT" in page_texts[1],
                f"pages={len(page_texts)} page2={page_texts[1][:60] if len(page_texts) > 1 else ''}")
    except Exception as e:  # noqa: BLE001
        c.check("positioned content on a later page survives", False, str(e))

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
        page_h = float(PdfReader(long_out).pages[0].mediabox.height)
        note_words = [w for w in first_page_words(long_out) if w["y0"] > page_h * 0.5]
        ys = sorted(w["y0"] for w in note_words)
        line_tops = []
        previous = None
        for y in ys:
            if previous is None or y - previous > 2.0:
                line_tops.append(y)
            previous = y
        painted_lines = len(line_tops)
        pitches = [b - a for a, b in zip(line_tops, line_tops[1:]) if b - a > 1.0]
        painted_pitch = sorted(pitches)[len(pitches) // 2] if pitches else 0.0
        records = read_dump()
        rec = records[0] if records else None
        expected_pitch = rec["line_spacing"] * 72.0 / 96.0 if rec else 0.0
        dump_words = set(re.findall(r"[A-Za-z0-9]+", rec["text"])) if rec else set()
        painted_words = set(re.findall(r"[A-Za-z0-9]+", " ".join(w["text"] for w in note_words)))
        c.check("measured lines match painted lines",
                rec is not None and rec["lines"] == painted_lines and dump_words
                and dump_words <= painted_words
                and abs(painted_pitch - expected_pitch) <= 1.5
                and rec["lines"] * rec["line_spacing"] <= rec["reserved"] + 0.5,
                f"dump={rec} painted={painted_lines} pitch={painted_pitch:.2f} "
                f"expected_pitch={expected_pitch:.2f} missing_words={sorted(dump_words - painted_words)[:5]}")
    except Exception as e:  # noqa: BLE001
        c.check("measured lines match painted lines", False, str(e))

    # Phase B: the footnote is drawn at the bottom of the page, numbered, and
    # the inline copy is hidden. The body fills most of the page so its last
    # line sits near the note area; a top-of-page body would pass overlap
    # checks regardless.
    fb_para = "<p>Bodyword here filler line of text</p>"
    fb = write(os.path.join(work, "fb.html"),
               '<style>@page{size:A4;margin:20mm}body{font-family:sans-serif}</style>'
               '<body>' + fb_para * 23
               + '<p>Bodyword here<span style="float:footnote">Footnoteword text</span>.</p></body>')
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
        body_words = [w for w in first_page_words(out3) if w["text"] in ("Bodyword", "here")]
        note_words = [w for w in first_page_words(out3) if w["text"].startswith("Footnoteword")]
        note_top = min((w["y0"] for w in note_words), default=None)
        body_bottom = max((w["y1"] for w in body_words), default=None)
        c.check("footnote area does not overlap body content",
                note_top is not None and body_bottom is not None
                and note_top > body_bottom,
                f"note_y0={note_top} body_max_y1={body_bottom}")
        call_ys = [float(m.group(1)) for m in
                   re.finditer(r'<word xMin="[\d.]+" yMin="([\d.]+)"[^>]*>1</word>', xml)]
        c.check("call marker drawn near the reference",
                bool(call_ys) and body_bottom is not None and note_top is not None
                and any(y < note_top and abs(y - body_bottom) < 30.0 for y in call_ys),
                f"ys={call_ys} body_bottom={body_bottom} note_top={note_top}")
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

    # A note truncated to zero lines is dropped entirely: it must vanish from
    # both the note area and the call site. The first note consumes the whole
    # reserved band, leaving no line for the second one.
    drop = write(os.path.join(work, "drop.html"),
                 '<style>@page{size:A5;margin:15mm}body{font-family:sans-serif}'
                 '#drop::footnote-call{content:"DROPCALL"}'
                 '#drop::footnote-marker{content:"DROP "}</style>'
                 '<body><p>DROPBODY'
                 f'<span style="float:footnote">DROPNOTE1 {many} DROPTAIL1</span>'
                 '<span id="drop" style="float:footnote">SECONDDROP</span>'
                 '.</p></body>')
    drop_out = os.path.join(work, "drop.pdf")
    try:
        WebKitEngine(timeout=180).render(drop, drop_out)
        dtext = pdf_text(drop_out)
        records = read_dump()
        dump_text = " ".join(r["text"] for r in records)
        c.check("zero-line note has no call marker",
                "DROPNOTE1" in dump_text and "SECONDDROP" not in dump_text
                and "DROPCALL" not in dtext,
                f"first_note={'DROPNOTE1' in dump_text} second_note={'SECONDDROP' in dump_text} "
                f"call={'DROPCALL' in dtext} text={dtext.replace(chr(10), ' ')[:100]}")
    except Exception as e:  # noqa: BLE001
        c.check("zero-line note has no call marker", False, str(e))

    # Fallback painter (a block-level note cannot use the solver): the note must
    # shrink into the bottom margin instead of painting at full size. A note
    # whose full height is 1x-2x the margin band must scale, not clip.
    fall_words = " ".join(f"FALL{i}w" for i in range(1, 4))
    fallback = write(os.path.join(work, "fallback.html"),
                     '<style>@page{size:A5;margin:15mm}body{font-family:sans-serif}</style>'
                     f'<body><p>Body</p><div style="float:footnote">FALLBACKSTART {fall_words} FALLBACKEND</div></body>')
    fallback_out = os.path.join(work, "fallback.pdf")
    try:
        WebKitEngine(timeout=180).render(fallback, fallback_out)
        records = read_dump()
        rec = records[0] if records else None
        page_h = float(PdfReader(fallback_out).pages[0].mediabox.height)
        footer_top = page_h - 15.0 * 72.0 / 25.4 * 0.5 - 2.0 * 72.0 / 96.0
        note_words = [w for w in first_page_words(fallback_out) if w["text"].startswith("FALL")]
        line_tops = sorted({round(w["y0"], 1) for w in note_words})
        pitches = [b - a for a, b in zip(line_tops, line_tops[1:]) if b - a > 1.0]
        painted_pitch = min(pitches) if pitches else 0.0
        unshrunk_pitch = rec["line_spacing"] * 72.0 / 96.0 if rec else 0.0
        note_heights = sorted(w["y1"] - w["y0"] for w in note_words)
        note_word_height = note_heights[len(note_heights) // 2] if note_heights else 0.0
        body_words = [w for w in first_page_words(fallback_out) if w["text"] == "Body"]
        body_heights = sorted(w["y1"] - w["y0"] for w in body_words)
        unshrunk_word_height = body_heights[len(body_heights) // 2] if body_heights else 0.0
        c.check("fallback long note shrinks inside the margin",
                rec is not None and rec["lines"] >= 2 and note_words
                and max(w["y1"] for w in note_words) <= footer_top + 1.0
                and 0.0 < painted_pitch < unshrunk_pitch - 0.5
                and unshrunk_word_height > 0.0
                and note_word_height < unshrunk_word_height - 0.2,
                f"lines={rec['lines'] if rec else None} max_y="
                f"{max((w['y1'] for w in note_words), default=None):.1f} "
                f"footer_top={footer_top:.1f} pitch={painted_pitch:.1f} unshrunk={unshrunk_pitch:.1f} "
                f"word_h={note_word_height:.2f} unshrunk_h={unshrunk_word_height:.2f}")
    except Exception as e:  # noqa: BLE001
        c.check("fallback long note shrinks inside the margin", False, str(e))

    # A fallback note more than twice the margin band must shrink to fit; the
    # old 0.5 scale floor painted the tail below the media box.
    fall2_words = " ".join(f"FALL2{i}ww" for i in range(1, 31))
    fallback2 = write(os.path.join(work, "fallback2.html"),
                      '<style>@page{size:A5;margin:15mm}body{font-family:sans-serif}</style>'
                      f'<body><p>Body</p><div style="float:footnote">FALLBACK2START {fall2_words} FALLBACK2END</div></body>')
    fallback2_out = os.path.join(work, "fallback2.pdf")
    try:
        WebKitEngine(timeout=180).render(fallback2, fallback2_out)
        records = read_dump()
        rec = records[0] if records else None
        page_h = float(PdfReader(fallback2_out).pages[0].mediabox.height)
        footer_top = page_h - 15.0 * 72.0 / 25.4 * 0.5 - 2.0 * 72.0 / 96.0
        note_words = [w for w in first_page_words(fallback2_out)
                      if w["text"].startswith("FALL")]
        note_text = pdf_text(fallback2_out)
        line_tops = sorted({round(w["y0"], 1) for w in note_words})
        pitches = [b - a for a, b in zip(line_tops, line_tops[1:]) if b - a > 1.0]
        painted_pitch = min(pitches) if pitches else 0.0
        unshrunk_pitch = rec["line_spacing"] * 72.0 / 96.0 if rec else 0.0
        c.check("fallback >2x note stays on paper",
                rec is not None and 4 <= rec["lines"] <= 12
                and "FALLBACK2START" in note_text and "FALLBACK2END" in note_text
                and note_words and max(w["y1"] for w in note_words) <= footer_top + 1.0
                and 0.0 < painted_pitch < unshrunk_pitch - 0.5,
                f"lines={rec['lines'] if rec else None} max_y="
                f"{max((w['y1'] for w in note_words), default=None):.1f} "
                f"footer_top={footer_top:.1f} pitch={painted_pitch:.1f} unshrunk={unshrunk_pitch:.1f} "
                f"tail={'FALLBACK2END' in note_text}")
    except Exception as e:  # noqa: BLE001
        c.check("fallback >2x note stays on paper", False, str(e))

    # Two notes share the page's remaining band cumulatively: the first note
    # fits (about a third of the band), the second gets at least one line and
    # its tail is dropped.
    first_note = " ".join(f"FIRST{i}w" for i in range(1, 16))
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
        rec = records[0] if records else None
        text = " ".join(r["text"] for r in records)
        word_boxes = first_page_words(two_out)
        first_boxes = [w for w in word_boxes if w["text"].startswith("FIRST")]
        second_boxes = [w for w in word_boxes if w["text"].startswith("SECOND")]
        first_h = (max(w["y1"] for w in first_boxes) - min(w["y0"] for w in first_boxes)) if first_boxes else 0.0
        second_h = (max(w["y1"] for w in second_boxes) - min(w["y0"] for w in second_boxes)) if second_boxes else 0.0
        # The dump's reserved band is layout px; convert to the PDF's points.
        reserved_pt = rec["reserved"] * 72.0 / 96.0 if rec else 0.0
        second_retained = len([t for t in text.split() if t.startswith("SECOND")])
        c.check("two notes share the reserved band cumulatively",
                "FIRSTNOTE" in text and "FIRSTTAIL" in text
                and "SECONDNOTE" in text and "SECONDTAIL" not in text
                and first_boxes and second_boxes
                and second_retained <= 140
                and first_h + second_h <= reserved_pt + 25.0,
                f"first_tail={'FIRSTTAIL' in text} second_start={'SECONDNOTE' in text} "
                f"second_tail={'SECONDTAIL' in text} lines={[r['lines'] for r in records]} "
                f"second_retained={second_retained} "
                f"first_h={first_h:.1f} second_h={second_h:.1f} reserved_pt={reserved_pt:.1f}")
    except Exception as e:  # noqa: BLE001
        c.check("two notes share the reserved band cumulatively", False, str(e))

    # Footnotes reserve space in the page content box, so a document with
    # footnotes needs at least as many pages as the same document without them,
    # and repeated renders must paginate identically.
    para = f"<p>{'lorem ipsum dolor sit amet ' * 30}</p>"
    no_fn = write(os.path.join(work, "nofn.html"),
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
                pf > pw and pf == pf2 and "note" in ft,
                f"with={pf}/{pf2} without={pw}")
        WebKitEngine(timeout=180).render(counter_doc, os.path.join(work, "counter.pdf"))
        cp = len(PdfReader(os.path.join(work, "counter.pdf")).pages)
        counter_words = [w["text"] for w in first_page_words(os.path.join(work, "counter.pdf"))]
        c.check("counter(pages) matches the page count",
                str(cp) in counter_words, f"pages={cp} words={counter_words[-5:]}")
        with_pages = [p for p in ft.split("\f") if p.strip()]
        with_last_words = with_pages[-1].split() if with_pages else []
        c.check("counter(pages) matches page count on a footnote document",
                bool(with_last_words) and str(pf) in with_last_words,
                f"pages={pf} last_words={with_last_words[-5:]}")
    except Exception as e:  # noqa: BLE001
        c.check("footnotes do not affect pagination and are stable", False, str(e))

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
