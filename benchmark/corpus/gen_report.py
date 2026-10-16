#!/usr/bin/env python3
"""Generate B7: a realistic, CSS-heavy multipage business report.

Self-contained (inline CSS, inline SVG charts, data-URI assets), deterministic.
Exercises: CSS custom properties, grid, flex, gradients, box-shadow,
border-radius, pseudo-elements, multi-column, repeating table headers, zebra
rows, tabular numerals, running @page margin boxes with counters, break rules,
and inline SVG charts.
"""
import math
import os
import random

FONT = '"Ubuntu", "DejaVu Sans", Arial, sans-serif'
MONO = '"Ubuntu Mono", "DejaVu Sans Mono", monospace'

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
KINDS = ["Electricity supply", "Electricity standing charge", "Gas supply",
         "Gas standing charge", "Capacity charge", "Distribution use of system",
         "Transmission use of system", "Meter reading", "Feed-in tariff credit",
         "Climate change levy", "VAT at 20%", "Late payment interest",
         "Direct debit", "Bank transfer", "Account credit", "Adjustment"]
CREW = ["Site A - Main plant", "Site B - Warehouse", "Site C - Office",
        "Meter MPAN 180001 2200 8842", "Meter MPRN 7483 2210 556"]


def money(v):
    return f"{v:,.2f}"


def sentence(r):
    subs = ["Consumption", "The account", "Billing", "Meter data", "Charges",
            "This period", "The balance", "Estimated usage", "The statement"]
    vrbs = ["reflects", "includes", "shows", "covers", "records", "captures",
            "summarises", "breaks down"]
    objs = ["the reconciled half-hourly data for all metered sites.",
            "all standing and capacity charges for the billing period.",
            "any credits applied since the previous statement was issued.",
            "estimated readings pending the next physical meter visit.",
            "the pass-through of regulated network and policy costs.",
            "adjustments carried forward from the prior reconciliation."]
    return f"{r.choice(subs)} {r.choice(vrbs)} {r.choice(objs)}"


def paragraph(r, n=4):
    return " ".join(sentence(r) for _ in range(n))


def bar_chart(r):
    vals = [r.randint(120, 460) for _ in range(12)]
    mx = max(vals)
    W, H, pad = 560, 180, 14
    bw = (W - 2 * pad) / len(vals)
    bars = []
    for i, v in enumerate(vals):
        h = (H - 2 * pad) * v / mx
        x = pad + i * bw + bw * 0.15
        y = H - pad - h
        bars.append(f"<rect x='{x:.1f}' y='{y:.1f}' width='{bw*0.7:.1f}' height='{h:.1f}' "
                    f"rx='2' fill='url(#gb)'/>")
        bars.append(f"<text x='{x+bw*0.35:.1f}' y='{H-pad+11}' font-size='7' "
                    f"text-anchor='middle' fill='#6b7280'>{MONTHS[i]}</text>")
    return (f"<svg viewBox='0 0 {W} {H}' class='chart' xmlns='http://www.w3.org/2000/svg'>"
            f"<defs><linearGradient id='gb' x1='0' y1='0' x2='0' y2='1'>"
            f"<stop offset='0' stop-color='#3b82f6'/><stop offset='1' stop-color='#93c5fd'/>"
            f"</linearGradient></defs>{''.join(bars)}</svg>")


def donut(r):
    parts = [("Electricity", r.randint(40, 60), "#2563eb"),
             ("Gas", r.randint(15, 30), "#f59e0b"),
             ("Network", r.randint(10, 20), "#10b981"),
             ("Policy", r.randint(5, 12), "#ef4444")]
    total = sum(p[1] for p in parts)
    R, C = 54, 70
    circ = 2 * math.pi * R
    off = 0.0
    segs = []
    legend = []
    for name, val, col in parts:
        frac = val / total
        segs.append(f"<circle cx='{C}' cy='{C}' r='{R}' fill='none' stroke='{col}' "
                    f"stroke-width='22' stroke-dasharray='{circ*frac:.2f} {circ:.2f}' "
                    f"stroke-dashoffset='{-off:.2f}' transform='rotate(-90 {C} {C})'/>")
        legend.append(f"<div class='lg'><span class='dot' style='background:{col}'></span>"
                      f"{name} <b>{frac*100:.0f}%</b></div>")
        off += circ * frac
    svg = (f"<svg viewBox='0 0 140 140' class='donut' xmlns='http://www.w3.org/2000/svg'>"
           f"{''.join(segs)}<text x='{C}' y='{C+4}' text-anchor='middle' "
           f"font-size='16' font-weight='bold' fill='#111'>{total}%</text></svg>")
    return f"<div class='donutwrap'>{svg}<div class='legend'>{''.join(legend)}</div></div>"


def build(outdir):
    r = random.Random(7007)
    account = f"NW-{r.randint(10**6,10**7-1)}"
    nrows = 132
    rows = []
    bal = 12480.55
    for i in range(1, nrows + 1):
        kind = r.choice(KINDS)
        is_credit = kind in ("Feed-in tariff credit", "Direct debit",
                             "Bank transfer", "Account credit")
        amt = round(r.uniform(3, 980), 2)
        debit = 0.0 if is_credit else amt
        credit = amt if is_credit else 0.0
        bal += debit - credit
        rows.append(
            f"<tr><td>{2026}-{r.randint(1,9):02d}-{r.randint(10,28):02d}</td>"
            f"<td class='ref'>{r.choice(CREW)}</td><td>{kind}</td>"
            f"<td class='num'>{money(debit) if debit else '&mdash;'}</td>"
            f"<td class='num cr'>{money(credit) if credit else '&mdash;'}</td>"
            f"<td class='num'>{money(bal)}</td></tr>")

    kpis = [("Total charges", money(r.uniform(18000, 26000)), "+4.2% vs Q2", "up"),
            ("Payments received", money(r.uniform(15000, 20000)), "on schedule", "ok"),
            ("Balance due", money(r.uniform(1200, 4200)), "due 2026-10-30", "warn"),
            ("Carbon intensity", f"{r.randint(120,220)} gCO2/kWh", "-8.1% vs Q2", "down")]

    logo = ("<svg viewBox='0 0 46 46' class='logo' xmlns='http://www.w3.org/2000/svg'>"
            "<rect width='46' height='46' rx='10' fill='#1e3a8a'/>"
            "<path d='M12 32 L23 12 L34 32 Z' fill='#60a5fa'/>"
            "<circle cx='23' cy='27' r='4' fill='#fff'/></svg>")

    kpi_html = "".join(
        f"<div class='kpi'><div class='kpititle'>{t}</div><div class='kpival'>{v}</div>"
        f"<div class='kpidelta {k}'>{d}</div></div>" for t, v, d, k in kpis)

    table = ("<table class='tx'><thead><tr>"
             "<th>Date</th><th>Site / Meter</th><th>Description</th>"
             "<th class='num'>Charges</th><th class='num'>Credits</th>"
             "<th class='num'>Balance</th></tr></thead><tbody>"
             + "".join(rows) + "</tbody></table>")

    notes = "".join(f"<li>{paragraph(r, 2)}</li>" for _ in range(4))

    css = """
:root{--ink:#111827;--muted:#6b7280;--brand:#1e3a8a;--accent:#2563eb;
      --ok:#059669;--warn:#b45309;--line:#e5e7eb}
@page{size:A4;margin:20mm 16mm;
  @top-left{content:"Northwind Utilities";font-size:8pt;color:var(--muted)}
  @top-right{content:"Account __ACCOUNT__";font-size:8pt;color:var(--muted)}
  @bottom-center{content:"Page " counter(page) " of " counter(pages);
                 font-size:8pt;color:var(--muted)}}
@page:first{margin-top:12mm}
*{box-sizing:border-box}
body{font-family:""" + FONT + """;color:var(--ink);font-size:10.5pt;line-height:1.45;margin:0}
h1{font-size:22pt;margin:0 0 .1em}
h2{font-size:14pt;margin:1.4em 0 .5em;padding-bottom:.2em;border-bottom:2px solid var(--line)}
h3{font-size:11pt;margin:1em 0 .3em;color:var(--brand)}
p{margin:0 0 .6em;text-align:justify}
.hero{background:linear-gradient(115deg,var(--brand),var(--accent));color:#fff;
      border-radius:12px;padding:16px 20px;box-shadow:0 8px 20px rgba(30,58,138,.25)}
.hero .sub{opacity:.85;font-size:10pt}
.brandline{display:flex;align-items:center;gap:10px;margin-bottom:8px}
.logo{width:34px;height:34px}
.meta{display:flex;gap:24px;margin-top:10px;font-size:9pt;opacity:.9}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:14px 0}
.kpi{border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:#fff;
     box-shadow:0 1px 3px rgba(0,0,0,.06)}
.kpititle{font-size:8pt;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}
.kpival{font-size:15pt;font-weight:700;margin:2px 0;font-variant-numeric:tabular-nums}
.kpidelta{font-size:8pt}
.kpidelta.up{color:var(--accent)}.kpidelta.down,.kpidelta.ok{color:var(--ok)}
.kpidelta.warn{color:var(--warn)}
.cols{columns:2;column-gap:14px}
.panels{display:grid;grid-template-columns:1.6fr 1fr;gap:14px;align-items:start}
.panel{border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:#fff}
.chart{width:100%;height:auto}
.donutwrap{display:flex;align-items:center;gap:10px}
.donut{width:120px;height:120px}
.legend{font-size:8.5pt}
.lg{display:flex;align-items:center;gap:6px;margin:3px 0;color:var(--muted)}
.lg b{color:var(--ink);margin-left:auto}
.dot{width:9px;height:9px;border-radius:50%;display:inline-block}
table.tx{width:100%;border-collapse:collapse;font-size:8.6pt;margin-top:6px}
table.tx thead{display:table-header-group}
table.tx th{background:#f3f4f6;text-align:left;padding:4px 6px;border-bottom:2px solid var(--line);
            position:sticky;top:0;font-size:8pt;text-transform:uppercase;letter-spacing:.03em;color:var(--muted)}
table.tx td{padding:3px 6px;border-bottom:1px solid var(--line)}
table.tx tbody tr:nth-child(even){background:#fafafa}
table.tx tr{break-inside:avoid}
.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.cr{color:var(--ok)}
.ref{color:var(--muted);font-size:8pt}
.badge{display:inline-block;border-radius:999px;padding:1px 8px;font-size:8pt;
       background:#eef2ff;color:var(--brand)}
ul.notes{font-size:8.6pt;color:#374151;padding-left:16px}
ul.notes li{margin-bottom:5px;break-inside:avoid}
.footer-note{border-top:1px solid var(--line);margin-top:14px;padding-top:8px;color:var(--muted);font-size:8pt}
.break{break-before:page}
"""
    css = css.replace("__ACCOUNT__", account)

    inner = f"""
<div class="hero">
  <div class="brandline">{logo}<div><h1>Quarterly Energy Statement</h1>
    <div class="sub">Northwind Utilities &middot; Consolidated portfolio account</div></div></div>
  <div class="meta"><span><b>Account</b> {account}</span>
    <span><b>Period</b> 01 Jul &ndash; 30 Sep 2026</span>
    <span><b>Issued</b> 2026-10-12</span>
    <span><b>Sites</b> 3</span></div>
</div>

<div class="kpis">{kpi_html}</div>

<h2>Executive summary</h2>
<div class="cols"><p>{paragraph(r, 5)}</p><p>{paragraph(r, 5)}</p></div>

<h2>Usage and cost analysis</h2>
<div class="panels">
  <div class="panel"><h3>Monthly charges (EUR)</h3>{bar_chart(r)}</div>
  <div class="panel"><h3>Cost breakdown</h3>{donut(r)}</div>
</div>

<div class="break"></div>
<h2>Detailed transactions</h2>
<p>All charges and credits applied to account <b>{account}</b> during the period.
Figures are stated in EUR exclusive of recoverable taxes where applicable.
<span class="badge">{nrows} entries</span></p>
{table}

<h2 class="break">Notes and terms</h2>
<div class="cols"><ul class="notes">{notes}</ul></div>
<div class="footer-note">Northwind Utilities Ltd &middot; Registered in Testland 01234567 &middot;
This statement is computer generated and valid without signature. Retain for your records.</div>
"""

    html = ("<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            "<title>B7 Quarterly Energy Statement</title>"
            f"<style>{css}</style></head><body>{inner}</body></html>")
    name = "b7_report.html"
    with open(os.path.join(outdir, name), "w", encoding="utf-8") as f:
        f.write(html)
    return {"id": "b7_report", "class": "B7_complex", "path": name,
            "nominal_pages": 12, "repeats": 1}


if __name__ == "__main__":
    import sys
    d = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    print(build(d))
