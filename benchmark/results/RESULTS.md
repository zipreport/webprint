# WebPrint engine benchmark — Chrome baseline

- Host: `workstation`, 28 vCPU, 62 GiB RAM, Ubuntu 26.04
- Engine: Google Chrome 154.0.8037.92 (headless, CDP `printToPDF`).
- Corpus: `corpus/` (deterministic; `corpus/manifest.json`). Realistic workload: **B8**, the [zipreport product_brochure example](https://github.com/zipreport/zipreport/tree/master/examples/reports/product_brochure) rendered statically (Jinja + inline SVG charts, no JS/CDN).
- Page counts are read from the output PDF.

> **Excluded engines:** wkhtmltopdf (QtWebKit) is deprecated and implements no modern paged-media CSS; WeasyPrint silently drops CSS the sample depends on (`backdrop-filter`, `text-shadow`, `background-clip:text`). Neither renders the sample faithfully, so their pages/s is not comparable.

> **Headline:** warm single-instance Chrome is **~207 pages/s** on synthetic B1 text but **~21 pages/s** on the B8 brochure. Synthetic corpora overstate achievable throughput 5-10x; the realistic document is the meaningful benchmark.

## 1. Single-instance throughput

### Scale (synthetic B1-B6)

| Engine | Mode | Pages | Wall s | pages/s | ms/page | peak RSS MB |
|---|---|---|---|---|---|---|
| Chrome CLI (cold) | cold | 814 | 8.512 | 95.62 | 10.5 | 315.7 |
| Chrome CDP (warm) | warm | 814 | 3.922 | 207.56 | 4.8 | 1394.0 |

### Short jobs (100x invoice)

| Engine | Mode | Pages | Wall s | pages/s | ms/page | peak RSS MB |
|---|---|---|---|---|---|---|
| Chrome CLI (cold) | cold | 100 | 57.958 | 1.73 | 579.6 | 216.4 |
| Chrome CDP (warm) | warm | 100 | 4.688 | 21.33 | 46.9 | 1100.2 |

### Quarterly report (B7, realistic)

| Engine | Mode | Pages | Wall s | pages/s | ms/page | peak RSS MB |
|---|---|---|---|---|---|---|
| Chrome CLI (cold) | cold | 48 | 4.872 | 9.85 | 101.5 | 223.7 |
| Chrome CDP (warm) | warm | 48 | 1.52 | 31.58 | 31.7 | 1047.1 |

### Product brochure (B8, zipreport)

| Engine | Mode | Pages | Wall s | pages/s | ms/page | peak RSS MB |
|---|---|---|---|---|---|---|
| Chrome CLI (cold) | cold | 64 | 5.816 | 11.0 | 90.9 | 227.0 |
| Chrome CDP (warm) | warm | 64 | 3.058 | 20.93 | 47.8 | 1011.8 |

## 2. Concurrency scaling (aggregate pages/s)

Cold = one process per document across N workers; warm = N persistent workers. Batches: 32x B1 text (119 pp), 24x B7 report (6 pp), 24x B8 brochure (8 pp).

### B1 text (synthetic)

| Engine | n=1 | n=2 | n=4 | n=8 | n=16 | n=28 | peak |
|---|---|---|---|---|---|---|---|
| Chrome CLI (cold) | 135.8 | 205.3 | 196.1 | 324.2 | 666.3 | 563.0 | 666.3 |
| Chrome CDP (warm) | 278.1 | 579.0 | 870.7 | 1128.4 | 1172.7 | 824.8 | 1172.7 |

### B7 report (realistic)

| Engine | n=1 | n=2 | n=4 | n=8 | n=16 | n=28 | peak |
|---|---|---|---|---|---|---|---|
| Chrome CLI (cold) | 10.6 | 18.3 | 31.6 | 14.3 | 24.0 | 44.1 | 44.1 |
| Chrome CDP (warm) | 43.4 | 58.3 | 76.9 | 81.3 | 77.8 | 36.7 | 81.3 |

### B8 brochure (zipreport)

| Engine | n=1 | n=2 | n=4 | n=8 | n=16 | n=28 | peak |
|---|---|---|---|---|---|---|---|
| Chrome CLI (cold) | 11.0 | 19.9 | 33.2 | 46.9 | 51.4 | 51.8 | 51.8 |
| Chrome CDP (warm) | 20.4 | 33.8 | 33.0 | 51.6 | 66.3 | 48.8 | 66.3 |

## 3. Chrome paged-media coverage

From `features/MATRIX.md` (one fixture per requirement, verified by PDF introspection; Chrome rendered via CDP with `printBackground`, `generateTaggedPDF`, `generateDocumentOutline`, `preferCSSPageSize`):

| Requirement | Chrome |
|---|---|
| CSS @page size / margins | Y |
| @page margin-box header | Y |
| counter(page) / counter(pages) | Y |
| string-set running header | N |
| Repeating table header/footer | Y |
| break-before / named pages | Y |
| Hyperlink annotations | Y |
| PDF outline / bookmarks | N |
| Embedded / subset fonts | Y |
| Tagged PDF (structure) | Y |
| PDF/A metadata | N |
| SVG text / CSS grid | Y |
| Deterministic output | Y |

Chrome covers nearly the full set. The gaps (`string-set` running content, PDF bookmarks/outline, PDF/A) are **PDF post-processing** concerns, not layout-engine gaps — favoring a render-engine + post-processing **hybrid** over a WebKit fork.

## 4. Findings vs. the plan

- **Throughput targets are optimistic for realistic input.** Warm Chrome is ~207 pages/s on synthetic B1 text but ~21 pages/s single-instance on the B8 brochure (~66 pages/s aggregate at 8-16 workers). The plan's 100-200 pages/s mixed-document target is met only on simple content.

- **Warm workers are essential** (~12x over cold on short jobs; ~2-3x on realistic docs) but cost ~1 GB RSS per Chrome worker, and scaling plateaus around 8-16 workers on heavy documents.

- **Feature gaps are post-processing, not layout** (see §3), which favors a hybrid over forking WebKit.

- **Synthetic B1-B6 numbers are ceilings, not forecasts**; B8 is the honest benchmark.


## 5. Reproduction

```
cd benchmark
python3 -m venv .venv && .venv/bin/pip install pypdf jinja2
npm install puppeteer-core
.venv/bin/python corpus/gen_corpus.py
.venv/bin/python harness/bench.py --suites scale,short,complex,brochure
BATCH_DOC=b8_brochure BATCH_N=24 .venv/bin/python harness/concurrency.py
python3 features/gen_fixtures.py && .venv/bin/python features/run_matrix.py
.venv/bin/python harness/report.py
```
