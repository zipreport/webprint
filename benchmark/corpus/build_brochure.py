#!/usr/bin/env python3
"""Build a static, self-contained benchmark page from the zipreport
product_brochure example (examples/reports/product_brochure).

The upstream example is a Jinja template that (a) loads a client-side pagination library from a CDN and
(b) calls JS chart helpers via zipreport's `|png(...)` filter. For a
JS-free, offline, deterministic benchmark we render the template with Jinja,
replace the chart helpers with inline SVG, and inline the CSS.

Source: https://github.com/zipreport/zipreport/tree/master/examples/reports/product_brochure
"""
import os
import re
import sys

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zipreport_product_brochure")


def _bars(groups, series, W, H, colors, legend):
    pad, top = 34, 16
    plot_h = H - pad - top
    n = len(groups)
    gw = (W - 2 * pad) / n
    out = []
    sn = len(series)
    for gi, g in enumerate(groups):
        bw = gw * 0.8 / sn
        for si, (name, vals) in enumerate(series):
            v = vals[gi]
            h = plot_h * v / 100
            x = pad + gi * gw + gw * 0.1 + si * bw
            y = top + plot_h - h
            out.append(f"<rect x='{x:.1f}' y='{y:.1f}' width='{bw*0.85:.1f}' "
                       f"height='{h:.1f}' rx='2' fill='{colors[si]}'/>")
        out.append(f"<text x='{pad + gi*gw + gw*0.4:.1f}' y='{H-12}' font-size='11' "
                   f"text-anchor='middle' fill='#64748b'>{g}</text>")
    for si, (name, _) in enumerate(series):
        out.append(f"<rect x='{pad + si*90}' y='2' width='10' height='10' fill='{colors[si]}'/>"
                   f"<text x='{pad + si*90 + 14}' y='11' font-size='10' fill='#334155'>{name}</text>")
    return (f"<svg class='zchart' viewBox='0 0 {W} {H}' width='{W}' height='{H}' "
            f"xmlns='http://www.w3.org/2000/svg'>{''.join(out)}</svg>")


def filter_png(_value, data, cid, w="700", h="400"):
    W, H = int(float(w)), int(float(h))
    if cid == "comparison-chart":
        series = [("CloudFlow", data["cloudflow"], "#6366f1"),
                  ("Competitor A", data["competitor_a"], "#94a3b8"),
                  ("Competitor B", data["competitor_b"], "#cbd5e1")]
        colors = [c for _, _, c in series]
        return _bars(data["categories"], [(n, v) for n, v, _ in series], W, H, colors, True)
    metrics = data["metrics"]
    return _bars(metrics, [("Score", data["scores"])], W, H, ["#6366f1"], False)


def build(outdir):
    import jinja2
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(SRC))
    env.filters["png"] = filter_png
    html = env.get_template("index.html").render(**__import__("json").load(
        open(os.path.join(SRC, "data.json"))))
    css = open(os.path.join(SRC, "css", "style.css")).read()
    html = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.S)
    html = html.replace('<link rel="stylesheet" href="css/style.css">',
                        f"<style>\n{css}\n</style>")
    name = "b8_brochure.html"
    with open(os.path.join(outdir, name), "w", encoding="utf-8") as f:
        f.write(html)
    return {"id": "b8_brochure", "class": "B8_brochure", "path": name,
            "nominal_pages": 7, "repeats": 1,
            "source": "zipreport examples/reports/product_brochure"}


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    print(build(d))
