#!/usr/bin/env python3
"""Generate small fixtures, one per product requirement, for the feature matrix.

Each fixture is self-contained HTML. Detectors (see run_matrix.py) read the
rendered PDF to decide whether an engine supports the requirement.
"""
import os
import random
import sys

FONT = '"Ubuntu", "DejaVu Sans", Arial, sans-serif'


def rng(seed):
    return random.Random(seed)


WORDS = ("alpha beta gamma delta epsilon zeta invoice account balance payment "
         "customer transaction reference subtotal credit debit tax total").split()


def filler(paras=3, seed=0):
    r = rng(seed)
    out = []
    for _ in range(paras):
        n = r.randint(30, 60)
        s = " ".join(r.choice(WORDS) for _ in range(n))
        out.append(f"<p>{s}.</p>")
    return "".join(out)


def page(title, inner, css=""):
    return (f"<!doctype html><html><head><meta charset='utf-8'><title>{title}</title>"
            f"<style>body{{font-family:{FONT};font-size:11pt;line-height:1.4}}"
            f"p{{text-align:justify}} {css}</style></head><body>{inner}</body></html>")


def write(outdir, name, html):
    with open(os.path.join(outdir, name), "w", encoding="utf-8") as f:
        f.write(html)


def main():
    outdir = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    os.makedirs(outdir, exist_ok=True)

    # 1. CSS @page size + margins
    write(outdir, "size.html", page("size", filler(2, 1),
          "@page{size:A5;margin:10mm}"))

    # 2. top margin box (running static header)
    write(outdir, "margin_top.html", page("margin_top", filler(60, 2),
          f'@page{{size:A4;margin:22mm;@top-center{{content:"RUNHEAD"}}}}'))

    # 3. bottom margin box with counter(page)
    write(outdir, "page_counter.html", page("page_counter", filler(60, 3),
          '@page{size:A4;margin:22mm;@bottom-center{content:"PAGE " counter(page)}}'))

    # 4. counter(pages)
    write(outdir, "page_total.html", page("page_total", filler(60, 4),
          '@page{size:A4;margin:22mm;@bottom-right{content:"TOTAL " counter(pages)}}'))

    # 5. string-set running header
    inner = "".join(f"<h1>Section {i}</h1>{filler(6, 5+i)}" for i in range(1, 4))
    write(outdir, "string_set.html", page("string_set", inner,
          '@page{size:A4;margin:22mm;@top-center{content:"H:" string(s)}}'
          'h1{string-set:s content()}'))

    # 6. repeating thead
    rows = "".join(f"<tr><td>{i}</td><td>row {i} data</td><td>{i*7}.00</td></tr>"
                   for i in range(1, 121))
    write(outdir, "thead_repeat.html", page("thead_repeat",
          f"<table><thead><tr><th>HEADCELL</th><th>Desc</th><th>Amt</th></tr></thead>"
          f"<tbody>{rows}</tbody></table>", "table{border-collapse:collapse}td,th{border:1px solid #999;padding:2px 6px}"))

    # 7. repeating tfoot
    write(outdir, "tfoot_repeat.html", page("tfoot_repeat",
          f"<table><thead><tr><th>#</th><th>Desc</th></tr></thead>"
          f"<tbody>{rows}</tbody>"
          f"<tfoot><tr><td>FOOTCELL</td><td>totals</td></tr></tfoot></table>",
          "table{border-collapse:collapse}td,th{border:1px solid #999;padding:2px 6px}"))

    # 8. break-before: page
    inner = "".join(f"<div style='break-before:page'><h2>MARK{i}</h2>{filler(4, 10+i)}</div>"
                    for i in range(1, 4))
    write(outdir, "break_before.html", page("break_before", inner))

    # 9. named pages (mixed sizes)
    write(outdir, "named_pages.html", page("named_pages",
          f"<section class='wide'><h2>WIDE</h2>{filler(4, 20)}</section>"
          f"<section class='narrow'><h2>NARROW</h2>{filler(4, 21)}</section>",
          "@page{size:A4}@page narrow{size:A5}.narrow{page:narrow}"))

    # 10. hyperlinks
    write(outdir, "links.html", page("links",
          '<p>Visit <a href="https://example.com/ex">LINKTEXT</a> now.</p>' + filler(2, 30)))

    # 11. PDF bookmarks / outline
    inner = "".join(f"<h1>BMHead{i}</h1><h2>BMSub{i}</h2>{filler(5, 40+i)}" for i in range(1, 4))
    write(outdir, "bookmarks.html", page("bookmarks", inner))

    # 12. embedded fonts
    write(outdir, "fonts.html", page("fonts",
          '<p style="font-family:serif">Serif text EMBFONT</p>'
          '<p style="font-family:\'Ubuntu Mono\',monospace">Mono EMBFONT</p>' + filler(2, 50)))

    # 13. SVG text (vector vs raster)
    write(outdir, "svg_text.html", page("svg_text",
          "<svg width='300' height='60' xmlns='http://www.w3.org/2000/svg'>"
          "<text x='10' y='40' font-size='28'>SVGTEXT</text>"
          "<rect x='10' y='45' width='200' height='6' fill='#2563eb'/></svg>"))

    # 14. CSS grid (4 columns of items)
    items = "".join(f"<div class='c'>ITEM{i:02d}</div>" for i in range(1, 41))
    write(outdir, "grid.html", page("grid", f"<div class='g'>{items}</div>",
          ".g{display:grid;grid-template-columns:repeat(4,1fr);gap:4mm}"
          ".c{border:1px solid #999;padding:6px}"))

    # 15. determinism sample (mixed)
    write(outdir, "determinism.html", page("determinism",
          "<h1>Det</h1>" + filler(8, 60) +
          "<svg width='120' height='40'><rect width='120' height='40' fill='#eee'/></svg>"))

    print(f"wrote fixtures to {outdir}")


if __name__ == "__main__":
    main()
