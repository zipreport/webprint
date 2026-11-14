#!/usr/bin/env python3
"""Plan 013 P0: fixtures that reproduce the documented footnote limitations.

Each case renders a document that exercises one limitation listed in
`webprint_status.md` §5 and records what actually happens: whether the note used
the reservation path, fell back to the bottom margin, lost words, or was scaled.
Every case is a SKIP with a `known limitation:` reason so strict mode stays
green, and the reason carries the measurement — the acceptance target for
phases P1–P5.

A case that stops reproducing its limitation (no fallback, no missing words)
should be converted into a real check in `test_footnotes.py`; that flips the
P0 gate.

Set WEBPRINT_FOOTNOTE_GAPS_JSON=<path> to dump the observations as JSON.
"""
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from _common import Checker, gtk_init, pdf_text, write  # noqa: E402

BODY = "".join(
    "<p>Body paragraph %d with enough text to move the page along and give the "
    "note a call position near the bottom of a page.</p>" % i
    for i in range(24))

PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
@page { size: A5; margin: %(margin)s }
body { font-family: sans-serif; font-size: 10pt; %(body_extra)s }
p { margin: 0 0 6pt }
.fn { float: footnote; font-size: 8pt }
%(css)s
</style></head><body>%(body)s</body></html>"""


def page(body, css="", margin="18mm 15mm", body_extra=""):
    return PAGE % {"body": body, "css": css, "margin": margin, "body_extra": body_extra}


# (label, limitation, html factory, expected note words to look for)
CASES = []


def case(label, limitation, html, words):
    CASES.append((label, limitation, html, words))


case("multi-column body",
     "multi-column footnote support",
     page('<div style="column-count:2;column-gap:8mm">' + BODY +
          '<p>Column call<span class="fn">MultiColumn note FIRSTWORD filler '
          'filler filler filler LASTWORD</span>.</p></div>'),
     ["MultiColumn", "FIRSTWORD", "LASTWORD"])

case("tiled wide content",
     "tiled page footnote support",
     page('<p>Wide<sup>1</sup><span class="fn">TileNote FIRSTWORD wide oversize '
          'content handling LASTWORD</span>.</p>'
          '<div style="width:900px;height:40px;background:#ccc">WIDEBLOCK</div>' + BODY),
     ["TileNote", "FIRSTWORD", "LASTWORD"])

case("block-level note body",
     "block-level notes",
     page(BODY + '<p>Call<span class="fn"><p>BlockNote FIRSTWORD</p>'
          '<ul><li>bullet</li></ul><p>LASTWORD</p></span>.</p>'),
     ["BlockNote", "FIRSTWORD", "LASTWORD"])

case("author insets on the note",
     "author left/right insets",
     page(BODY + '<p>Call<span class="fn" style="margin-left:20mm;margin-right:20mm">'
          'InsetNote FIRSTWORD inset handling LASTWORD</span>.</p>'),
     ["InsetNote", "FIRSTWORD", "LASTWORD"])

case("rich inline note content",
     "rich note content (inline runs)",
     page(BODY + '<p>Call<span class="fn"><b>BoldStart</b> middle '
          '<i>ItalicRun</i> <span style="color:#c00">RedRun</span> LASTWORD</span>.</p>'),
     ["BoldStart", "ItalicRun", "RedRun", "LASTWORD"])

case("image inside the note",
     "rich note content (images)",
     page(BODY + '<p>Call<span class="fn">ImgNote FIRSTWORD '
          '<img src="data:image/svg+xml;utf8,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 '
          'width=%2720%27 height=%2710%27%3E%3Crect width=%2720%27 height=%2710%27 '
          'fill=%27%23c00%27/%3E%3C/svg%3E" width="20" height="10"> LASTWORD</span>.</p>'),
     ["ImgNote", "FIRSTWORD", "LASTWORD"])

case("note longer than four continuation parts",
     "continuation beyond the four-part cap",
     page('<p>Call<span class="fn">ContNote ' + " ".join(
         "word%d" % i for i in range(300)) + ' SENTINELEND</span>.</p>' + BODY),
     ["ContNote", "SENTINELEND"])

case("sub-8.5mm bottom margin",
     "clip-window line cut under a small margin",
     page(BODY + '<p>Call<span class="fn">ClipNote ' + " ".join(
         "word%d" % i for i in range(120)) + ' SENTINELEND</span>.</p>',
          margin="15mm 15mm 5mm 15mm"),
     ["ClipNote", "SENTINELEND"])

case("RTL call anchoring",
     "RTL call anchoring",
     page(BODY + '<p dir="rtl" style="direction:rtl">نص عربي<span class="fn">'
          'RtlNote FIRSTWORD anchor LASTWORD</span>.</p>'),
     ["RtlNote", "FIRSTWORD", "LASTWORD"])

case("footnote-policy: line",
     "footnote-policy: line|block",
     page(BODY + '<p>Tail line before the call '
          '<span class="fn" style="footnote-policy:line">PolicyNote FIRSTWORD '
          'line policy LASTWORD</span>.</p>'),
     ["PolicyNote", "FIRSTWORD", "LASTWORD"])

case("numbering reset",
     "counter-reset: footnote and marker styling",
     page('<p>First call<span class="fn">FirstNote FIRSTWORD alpha LASTWORD</span>.</p>'
          '<div style="counter-reset:footnote">'
          '<p>Second call<span class="fn">SecondNote FIRSTWORD beta LASTWORD</span>.</p>'
          '</div>' + BODY),
     ["FirstNote", "SecondNote", "LASTWORD"])


def norm_words(text):
    return set(re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}", text))


def bottom_band_colour(pdf):
    """Count strongly red pixels in the bottom quarter of page 1."""
    from _golden import rasterize
    width, height, pixels = rasterize(pdf, 1, 72)
    red = 0
    for y in range(height * 3 // 4, height):
        base = y * width
        for x in range(width):
            i = (base + x) * 3
            if pixels[i] > 180 and pixels[i + 1] < 100 and pixels[i + 2] < 100:
                red += 1
    return red


def read_dump(path):
    records, meta = [], {}
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.startswith("meta "):
                    parts = line.split()
                    if len(parts) >= 3:
                        meta[parts[1]] = parts[2]
                    continue
                parts = line.rstrip("\n").split(" ", 4)
                if len(parts) >= 5:
                    records.append({"page": int(parts[0]),
                                    "reserved": float(parts[1]),
                                    "lines": int(parts[3])})
    except OSError:
        pass
    return records, meta


def main():
    gtk_init()
    from webkit_engine import RenderError, WebKitEngine

    work = tempfile.mkdtemp(prefix="wp_fn_gaps_")
    dump = os.path.join(work, "dump.txt")
    os.environ["WEBPRINT_FOOTNOTE_DUMP"] = dump
    c = Checker("footnote_gaps")
    engine = WebKitEngine(timeout=120)
    observed = []

    for i, (label, limitation, html, words) in enumerate(CASES):
        src = write(os.path.join(work, "gap%d.html" % i), html)
        out = os.path.join(work, "gap%d.pdf" % i)
        if os.path.exists(dump):
            os.remove(dump)
        try:
            engine.render(src, out)
            text = pdf_text(out)
            records, meta = read_dump(dump)
        except RenderError as e:
            observed.append({"case": label, "limitation": limitation,
                             "error": str(e)})
            c.check(f"{label}: renders", False, str(e)[:80])
            continue
        c.check(f"{label}: renders", bool(text.strip()),
                f"{len(text)} bytes of text")

        missing = sorted(w for w in words if w not in norm_words(text))
        reserved = sum(r["reserved"] for r in records)
        # Reserved space with at least one page record = reservation path;
        # a note visible in the PDF with no reservation = bottom-margin fallback.
        path = "reservation" if reserved > 0 else "bottom-margin fallback"
        if meta.get("nonconverged") == "1":
            path += ", solver non-convergent"
        red = bottom_band_colour(out) if label in (
            "rich inline note content", "image inside the note") else None
        note = {
            "case": label,
            "limitation": limitation,
            "path": path,
            "reserved_pt": round(reserved, 2),
            "note_pages": len(records),
            "missing_words": missing,
            "words_checked": words,
            "red_pixels_in_note_band": red,
        }
        observed.append(note)
        c.skip(f"{label}: {limitation}",
               "known limitation: path=%s reserved=%.1fpt pages=%d missing=%s%s"
               % (path, reserved, len(records), missing or "none",
                  "" if red is None else " red_px=%d" % red))

    if os.environ.get("WEBPRINT_FOOTNOTE_GAPS_JSON"):
        with open(os.environ["WEBPRINT_FOOTNOTE_GAPS_JSON"], "w",
                  encoding="utf-8") as f:
            json.dump(observed, f, indent=2)

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
