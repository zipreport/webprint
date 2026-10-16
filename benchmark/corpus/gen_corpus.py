#!/usr/bin/env python3
"""Generate the WebPrint reference-document corpus (deterministic).

Produces self-contained HTML files (inline CSS, data-URI assets) plus a
manifest.json. Page counts are nominal; the real page count is measured from
each engine's output PDF by the harness.

Usage: python3 gen_corpus.py [outdir]
"""
import json
import os
import random
import struct
import sys
import zlib

FONT_STACK = '"Ubuntu", "DejaVu Sans", Arial, sans-serif'
SERIF_STACK = '"Ubuntu Mono", "DejaVu Serif", Georgia, serif'

BASE_CSS = """
@page { size: A4; margin: 18mm; }
* { box-sizing: border-box; }
body { font-family: %(font)s; font-size: 11pt; line-height: 1.4; color: #111; }
h1 { font-size: 20pt; margin: 0 0 .6em; }
h2 { font-size: 15pt; margin: 1.1em 0 .5em; border-bottom: 1px solid #bbb; }
h3 { font-size: 12.5pt; margin: 1em 0 .4em; }
p  { margin: 0 0 .55em; text-align: justify; }
small { color: #555; }
table { border-collapse: collapse; width: 100%%; }
th, td { border: 1px solid #999; padding: 3px 6px; font-size: 10pt; }
thead { display: table-header-group; }
tfoot { display: table-footer-group; }
tr { break-inside: avoid; }
""" % {"font": FONT_STACK}

WORDS = (
    "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi "
    "omicron pi rho sigma tau upsilon phi chi psi omega invoice report account "
    "balance statement payment customer transaction reference subtotal credit "
    "debit tax total quantity unit price discount period service quantity index "
    "the quick brown fox jumps over lazy dog document rendering engine server "
    "layout fragmentation pagination vector glyph subset embed throughput "
    "performance profile benchmark deterministic isolate resource budget"
).split()


def rng(seed):
    return random.Random(seed)


def sentence(r, nwords=None):
    n = nwords or r.randint(8, 22)
    ws = [r.choice(WORDS) for _ in range(n)]
    s = " ".join(ws)
    return s[0].upper() + s[1:] + "."


def paragraph(r, nsent=None):
    n = nsent or r.randint(3, 7)
    return " ".join(sentence(r) for _ in range(n))


def make_png(w, h, seed):
    """Minimal RGB PNG (gradient + noise) without external deps."""
    r = rng(seed)
    rows = bytearray()
    for y in range(h):
        rows.append(0)  # filter type 0
        for x in range(w):
            rows += bytes(((x * 255) // max(1, w - 1),
                           (y * 255) // max(1, h - 1),
                           r.randint(0, 255)))
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(rows), 6)
    return sig + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def png_data_uri(w, h, seed):
    import base64
    return "data:image/png;base64," + base64.b64encode(make_png(w, h, seed)).decode()


def write(path, html):
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)


# ---------------------------------------------------------------- B1 text
def gen_text(outdir, pages):
    r = rng(1000 + pages)
    parts = [f"<!doctype html><html><head><meta charset='utf-8'>",
             f"<title>B1 text {pages}p</title><style>{BASE_CSS}</style></head><body>",
             f"<h1>Text-heavy document ({pages} pages)</h1>"]
    # ~45 lines/page, ~ 90 chars/line at 11pt/1.4 A4 18mm
    body_target = pages * 4200
    produced = 0
    sec = 0
    while produced < body_target:
        sec += 1
        parts.append(f"<h2>Section {sec}</h2>")
        produced += 40
        for _ in range(r.randint(3, 6)):
            p = paragraph(r)
            produced += len(p)
            parts.append(f"<p>{p}</p>")
    parts.append("</body></html>")
    name = f"b1_text_{pages}.html"
    write(os.path.join(outdir, name), "\n".join(parts))
    return {"id": f"b1_text_{pages}", "class": "B1_text", "path": name,
            "nominal_pages": pages, "repeats": 1}


# ---------------------------------------------------------------- B2 tables
def gen_tables(outdir, pages):
    r = rng(2000 + pages)
    rows_per_page = 26
    nrows = pages * rows_per_page
    head = ["#", "Date", "Description", "Qty", "Unit", "Debit", "Credit", "Balance"]
    parts = [f"<!doctype html><html><head><meta charset='utf-8'>",
             f"<title>B2 statement {pages}p</title><style>{BASE_CSS}",
             "thead th { background:#eee; } tbody tr:nth-child(even){background:#f7f7f7;}",
             "</style></head><body>",
             f"<h1>Account statement</h1>",
             f"<p><small>Account 00-{r.randint(10**7,10**8-1)} &middot; generated corpus B2</small></p>",
             "<table><thead><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr></thead><tbody>"]
    bal = 100000
    for i in range(1, nrows + 1):
        debit = round(r.uniform(1, 900), 2) if r.random() < 0.6 else 0.0
        credit = round(r.uniform(1, 900), 2) if r.random() < 0.4 else 0.0
        bal += credit - debit
        desc = " ".join(r.choice(WORDS) for _ in range(r.randint(3, 7)))
        parts.append(
            f"<tr><td>{i}</td><td>2026-0{r.randint(1,9)}-{r.randint(10,28)}</td>"
            f"<td>{desc}</td><td>{r.randint(1,99)}</td><td>{r.randint(1,500)}.00</td>"
            f"<td>{debit:.2f}</td><td>{credit:.2f}</td><td>{bal:.2f}</td></tr>")
    parts.append("</tbody></table></body></html>")
    name = f"b2_tables_{pages}.html"
    write(os.path.join(outdir, name), "\n".join(parts))
    return {"id": f"b2_tables_{pages}", "class": "B2_tables", "path": name,
            "nominal_pages": pages, "repeats": 1}


# ---------------------------------------------------------------- B3 mixed
def gen_mixed(outdir, pages, seed=3001):
    r = rng(seed)
    img = png_data_uri(240, 160, seed)
    cards = pages * 6
    css = BASE_CSS + """
.grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8mm; }
.card { border: 1px solid #ccc; border-radius: 6px; padding: 6px 8px; break-inside: avoid; }
.card h3 { margin-top: 0; }
.bar { height: 8px; background: linear-gradient(90deg,#2563eb,#93c5fd); border-radius: 4px; }
.row { display: flex; align-items: center; gap: 8px; }
.pill { background:#e0e7ff; color:#1e3a8a; border-radius: 999px; padding: 1px 8px; font-size: 9pt; }
.chart { width: 100%; height: 90px; }
img.photo { width: 100%; height: auto; border-radius: 6px; }
.cols { column-count: 2; column-gap: 8mm; }
"""
    parts = [f"<!doctype html><html><head><meta charset='utf-8'>",
             f"<title>B3 mixed</title><style>{css}</style></head><body>",
             "<h1>Mixed layout document</h1>",
             "<div class='cols'>"]
    for _ in range(6):
        parts.append(f"<p>{paragraph(r)}</p>")
    parts.append("</div><div class='grid'>")
    for i in range(cards):
        bars = "".join(
            f"<div class='bar' style='width:{r.randint(10,100)}%'></div>" for _ in range(3))
        svg = ("<svg class='chart' viewBox='0 0 200 90' preserveAspectRatio='none'>"
               + "".join(
                   f"<rect x='{j*10}' y='{90 - r.randint(5,80)}' width='8' height='{r.randint(5,80)}' fill='#3b82f6'/>"
                   for j in range(20))
               + "</svg>")
        parts.append(
            "<div class='card'>"
            f"<h3>{r.choice(WORDS).title()} {i+1}</h3>"
            f"<div class='row'>{svg}</div>"
            f"<p>{sentence(r)} <span class='pill'>{r.randint(1,999)}</span></p>"
            f"{bars}")
        if i % 9 == 8:
            parts.append(f"<img class='photo' src='{img}' alt='asset'>")
        parts.append("</div>")
    parts.append("</div></body></html>")
    name = f"b3_mixed_{pages}.html"
    write(os.path.join(outdir, name), "\n".join(parts))
    return {"id": f"b3_mixed_{pages}", "class": "B3_mixed", "path": name,
            "nominal_pages": pages, "repeats": 1}


# ---------------------------------------------------------------- B4 short
def gen_short(outdir):
    r = rng(4004)
    css = BASE_CSS + """
.inv-head { display:flex; justify-content: space-between; align-items: baseline; }
.tot { text-align: right; font-weight: bold; margin-top: 4mm; }
"""
    rows = "".join(
        f"<tr><td>{i}</td><td>{' '.join(r.choice(WORDS) for _ in range(r.randint(2,5)))}</td>"
        f"<td>{r.randint(1,9)}</td><td>{r.randint(10,400)}.00</td><td>{r.randint(10,3600)}.00</td></tr>"
        for i in range(1, 11))
    total = sum(r.randint(10, 3600) for _ in range(10))
    body = (
        "<div class='inv-head'><h1>Invoice</h1>"
        f"<span>#{r.randint(10**5,10**6-1)} &middot; 2026-09-14</span></div>"
        "<p><strong>Bill to:</strong> Example Customer Ltd, "
        f"{r.randint(1,300)} Sample Street, Testville</p>"
        "<table><thead><tr><th>#</th><th>Item</th><th>Qty</th><th>Unit</th><th>Amount</th></tr></thead>"
        f"<tbody>{rows}</tbody></table>"
        f"<p class='tot'>Total: {total}.00 EUR</p>"
        "<p><small>Terms: net 30. Thank you for your business.</small></p>")
    html = (f"<!doctype html><html><head><meta charset='utf-8'><title>B4 short</title>"
            f"<style>{css}</style></head><body>{body}</body></html>")
    name = "b4_invoice.html"
    write(os.path.join(outdir, name), html)
    return {"id": "b4_invoice", "class": "B4_short", "path": name,
            "nominal_pages": 1, "repeats": 1}


# ---------------------------------------------------------------- B6 paged media
def gen_paged(outdir, pages):
    r = rng(6006)
    css = BASE_CSS + """
@page {
  size: A4; margin: 24mm 18mm;
  @top-center { content: string(doctitle); font-size: 9pt; color:#666; }
  @bottom-right { content: "Page " counter(page) " of " counter(pages); font-size: 9pt; color:#666; }
  @bottom-left { content: string(section); font-size: 9pt; color:#999; }
}
h1 { string-set: doctitle content(); }
h2 { string-set: section content(); }
"""
    parts = [f"<!doctype html><html><head><meta charset='utf-8'>",
             f"<title>B6 paged media</title><style>{css}</style></head><body>",
             "<h1>Paged-media feature document</h1>"]
    target = pages * 4200
    produced = 0
    sec = 0
    while produced < target:
        sec += 1
        parts.append(f"<h2>Chapter {sec}</h2>")
        produced += 40
        for _ in range(r.randint(4, 7)):
            p = paragraph(r)
            produced += len(p)
            parts.append(f"<p>{p}</p>")
    parts.append("</body></html>")
    name = f"b6_paged_{pages}.html"
    write(os.path.join(outdir, name), "\n".join(parts))
    return {"id": f"b6_paged_{pages}", "class": "B6_pagedmedia", "path": name,
            "nominal_pages": pages, "repeats": 1}


def main():
    outdir = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    os.makedirs(outdir, exist_ok=True)
    manifest = []
    for n in (1, 10, 100, 500):
        manifest.append(gen_text(outdir, n))
    manifest.append(gen_tables(outdir, 40))
    manifest.append(gen_mixed(outdir, 20))
    manifest.append(gen_short(outdir))
    manifest.append(gen_paged(outdir, 15))
    for mod in ("gen_report", "build_brochure"):
        try:
            m = __import__(mod)
            manifest.append(m.build(outdir))
        except Exception as e:  # noqa: BLE001
            print(f"warning: {mod} fixture skipped: {e}")
    mp = os.path.join(outdir, "manifest.json")
    with open(mp, "w") as f:
        json.dump({"version": 1, "documents": manifest}, f, indent=2)
    print(f"wrote {len(manifest)} documents to {outdir}")
    for m in manifest:
        print(" ", m["id"], m["path"])


if __name__ == "__main__":
    main()
