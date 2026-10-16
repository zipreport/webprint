#!/usr/bin/env python3
"""Assemble results/*.json into results/RESULTS.md.

Chrome-only benchmark. WeasyPrint and wkhtmltopdf are excluded:
  - wkhtmltopdf (QtWebKit) is deprecated/abandoned and does not implement
    modern paged-media CSS (no grid, no @page);
  - WeasyPrint silently drops properties the realistic sample relies on
    (backdrop-filter, text-shadow, background-clip:text).
Neither renders the sample faithfully, so their throughput is not comparable.
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

RES = os.path.join(lib.ROOT, "results")

ENGINE = {"chrome_cli": "Chrome CLI (cold)", "chrome_warm": "Chrome CDP (warm)",
          "weasy_cli": "WeasyPrint CLI (excluded)", "weasy_warm": "WeasyPrint (excluded)",
          "wkhtmltopdf": "wkhtmltopdf (excluded)"}
SUITE = {"scale": "Scale (synthetic B1-B6)", "short": "Short jobs (100x invoice)",
         "complex": "Quarterly report (B7, realistic)",
         "brochure": "Product brochure (B8, zipreport)"}
WORKLOAD = {"b1_text_100": "B1 text (synthetic)",
            "b7_report": "B7 report (realistic)",
            "b8_brochure": "B8 brochure (zipreport)"}
EXCLUDED = {"weasy_cli", "weasy_warm", "wkhtmltopdf"}

CHROME_FEATURES = [
    ("CSS @page size / margins", True),
    ("@page margin-box header", True),
    ("counter(page) / counter(pages)", True),
    ("string-set running header", False),
    ("Repeating table header/footer", True),
    ("break-before / named pages", True),
    ("Hyperlink annotations", True),
    ("PDF outline / bookmarks", False),
    ("Embedded / subset fonts", True),
    ("Tagged PDF (structure)", True),
    ("PDF/A metadata", False),
    ("SVG text / CSS grid", True),
    ("Deterministic output", True),
]


def load(name):
    with open(os.path.join(RES, name)) as f:
        return json.load(f)


def table(rows, headers):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return out


def main():
    b = load("benchmark.json")
    concs = {}
    for p in sorted(glob.glob(os.path.join(RES, "concurrency_*.json"))):
        d = json.load(open(p))
        concs[d["batch_doc"]] = d
    L = []
    W = L.append
    m = b["meta"]
    W("# WebPrint engine benchmark — Chrome baseline\n")
    W(f"- Host: `{m['host']}`, {m['nproc']} vCPU, 62 GiB RAM, Ubuntu 26.04")
    W(f"- Engine: {m['chrome']} (headless, CDP `printToPDF`).")
    W("- Corpus: `corpus/` (deterministic; `corpus/manifest.json`). Realistic workload: **B8**, the "
      "[zipreport product_brochure example](https://github.com/zipreport/zipreport/tree/master/examples/reports/product_brochure) "
      "rendered statically (Jinja + inline SVG charts, no JS/CDN).")
    W("- Page counts are read from the output PDF.\n")
    W("> **Excluded engines:** wkhtmltopdf (QtWebKit) is deprecated and implements no modern "
      "paged-media CSS; WeasyPrint silently drops CSS the sample depends on "
      "(`backdrop-filter`, `text-shadow`, `background-clip:text`). Neither renders the sample "
      "faithfully, so their pages/s is not comparable.\n")
    W("> **Headline:** warm single-instance Chrome is **~207 pages/s** on synthetic B1 text but "
      "**~21 pages/s** on the B8 brochure. Synthetic corpora overstate achievable throughput "
      "5-10x; the realistic document is the meaningful benchmark.\n")

    W("## 1. Single-instance throughput\n")
    for suite in ("scale", "short", "complex", "brochure"):
        runs = [r for r in b["runs"] if r.get("suite") == suite
                and "error" not in r and r["engine"] not in EXCLUDED]
        if not runs:
            continue
        W(f"### {SUITE[suite]}\n")
        rows = [[ENGINE.get(r["engine"], r["engine"]), r["kind"], r["total_pages"],
                 r["overall_wall"], r["pages_per_s"],
                 round(1000 * r["overall_wall"] / max(r["total_pages"], 1), 1),
                 r["peak_rss_mb"]] for r in runs]
        W("\n".join(table(rows, ["Engine", "Mode", "Pages", "Wall s", "pages/s",
                                 "ms/page", "peak RSS MB"])))
        W("")

    W("## 2. Concurrency scaling (aggregate pages/s)\n")
    W("Cold = one process per document across N workers; warm = N persistent workers. "
      "Batches: 32x B1 text (119 pp), 24x B7 report (6 pp), 24x B8 brochure (8 pp).\n")
    counts = [1, 2, 4, 8, 16, 28]
    for doc, d in concs.items():
        engines = [e for e in dict.fromkeys(r["engine"] for r in d["runs"])
                   if e not in EXCLUDED]
        if not engines:
            continue
        W(f"### {WORKLOAD.get(doc, doc)}\n")
        rows = []
        for e in engines:
            by = {r["workers"]: r for r in d["runs"] if r["engine"] == e}
            vals = [by[n]["pages_per_s"] if n in by else "-" for n in counts]
            peak = max((v for v in vals if isinstance(v, (int, float))), default=0)
            rows.append([ENGINE.get(e, e)] + vals + [round(peak, 1)])
        W("\n".join(table(rows, ["Engine"] + [f"n={n}" for n in counts] + ["peak"])))
        W("")

    W("## 3. Chrome paged-media coverage\n")
    W("From `features/MATRIX.md` (one fixture per requirement, verified by PDF "
      "introspection; Chrome rendered via CDP with `printBackground`, `generateTaggedPDF`, "
      "`generateDocumentOutline`, `preferCSSPageSize`):\n")
    W("\n".join(table([[req, "Y" if ok else "N"] for req, ok in CHROME_FEATURES],
                      ["Requirement", "Chrome"])))
    W("")
    W("Chrome covers nearly the full set. The gaps (`string-set` running content, PDF "
      "bookmarks/outline, PDF/A) are **PDF post-processing** concerns, not layout-engine gaps "
      "— favoring a render-engine + post-processing **hybrid** over a WebKit fork.\n")

    W("## 4. Findings vs. the plan\n")
    W("- **Throughput targets are optimistic for realistic input.** Warm Chrome is ~207 pages/s "
      "on synthetic B1 text but ~21 pages/s single-instance on the B8 brochure (~66 pages/s "
      "aggregate at 8-16 workers). The plan's 100-200 pages/s mixed-document target is met only "
      "on simple content.\n")
    W("- **Warm workers are essential** (~12x over cold on short jobs; ~2-3x on realistic docs) "
      "but cost ~1 GB RSS per Chrome worker, and scaling plateaus around 8-16 workers on heavy "
      "documents.\n")
    W("- **Feature gaps are post-processing, not layout** (see §3), which favors a hybrid over "
      "forking WebKit.\n")
    W("- **Synthetic B1-B6 numbers are ceilings, not forecasts**; B8 is the honest benchmark.\n")

    W("\n## 5. Reproduction\n")
    W("```")
    W("cd benchmark")
    W("python3 -m venv .venv && .venv/bin/pip install pypdf jinja2")
    W("npm install puppeteer-core")
    W(".venv/bin/python corpus/gen_corpus.py")
    W(".venv/bin/python harness/bench.py --suites scale,short,complex,brochure")
    W("BATCH_DOC=b8_brochure BATCH_N=24 .venv/bin/python harness/concurrency.py")
    W("python3 features/gen_fixtures.py && .venv/bin/python features/run_matrix.py")
    W(".venv/bin/python harness/report.py")
    W("```")

    with open(os.path.join(RES, "RESULTS.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    print("wrote results/RESULTS.md")


if __name__ == "__main__":
    main()
