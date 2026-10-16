#!/usr/bin/env python3
"""Render every feature fixture with each engine and detect support from the
resulting PDF. Produces features/MATRIX.md and features/matrix.json.

Detection is PDF-introspection based (pypdf): text presence per page, page
geometry, annotations, outlines, font descriptors, structure metadata, raw
bytes for XMP.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "harness"))
import lib  # noqa: E402

FIX = ["size", "margin_top", "page_counter", "page_total", "string_set",
       "thead_repeat", "tfoot_repeat", "break_before", "named_pages", "links",
       "bookmarks", "fonts", "svg_text", "grid", "determinism"]
OUT = os.path.join(HERE, "_out")
CHROME = os.environ.get("CHROME", "google-chrome")
VENV_PY = os.path.join(ROOT, ".venv", "bin", "python")
WK = os.path.join(ROOT, "engines", "wkhtmltox", "usr", "local", "bin", "wkhtmltopdf")
A5 = (419.53, 595.28)
A4 = (595.28, 841.89)


def reader(p):
    from pypdf import PdfReader
    return PdfReader(p)


def texts(rd):
    return [(pg.extract_text() or "") for pg in rd.pages]


def raw(p):
    with open(p, "rb") as f:
        return f.read()


# ---------------------------------------------------------------- renderers
def render_chrome(jobs):
    spec = os.path.join(OUT, "chrome_jobs.json")
    json.dump(jobs, open(spec, "w"))
    subprocess.run(["node", os.path.join(ROOT, "harness", "chrome_features.mjs"), spec],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)


def render_weasy(jobs):
    from weasyprint import HTML
    for j in jobs:
        HTML(filename=j["path"]).write_pdf(j["out"])


def render_wk(jobs):
    for j in jobs:
        subprocess.run([WK, "--quiet", "--enable-local-file-access", "--print-media-type",
                        j["path"], j["out"]], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=900)


_ALL_ENGINES = {
    "Chrome": render_chrome,
    "WeasyPrint": render_weasy,
    "wkhtmltopdf": render_wk,
}
_keep = os.environ.get("FEATURE_ENGINES", "Chrome").split(",")
ENGINES = {k: v for k, v in _ALL_ENGINES.items() if k in _keep}


def render_all():
    for eng in ENGINES:
        os.makedirs(os.path.join(OUT, eng), exist_ok=True)
    for eng, fn in ENGINES.items():
        jobs = []
        for f in FIX:
            p = os.path.join(HERE, f + ".html")
            jobs.append({"id": f, "path": p, "out": os.path.join(OUT, eng, f + ".pdf")})
            if f == "determinism":
                jobs.append({"id": f + "_2", "path": p,
                             "out": os.path.join(OUT, eng, f + ".2.pdf")})
        print(f"render {eng} ({len(jobs)} jobs)", flush=True)
        fn(jobs)


# ---------------------------------------------------------------- detectors
def near(a, b, tol=6):
    return abs(a - b) <= tol


def d_size(pdf):
    rd = reader(pdf)
    mb = rd.pages[0].mediabox
    w, h = float(mb.width), float(mb.height)
    ok = near(w, A5[0]) and near(h, A5[1])
    return ok, f"{w:.0f}x{h:.0f}pt (A5={A5[0]:.0f}x{A5[1]:.0f})"


def _pages_with(t, needle):
    return sum(1 for x in t if needle in x)


def d_runhead(pdf):
    t = texts(reader(pdf))
    c = _pages_with(t, "RUNHEAD")
    return c >= 2, f"{c}/{len(t)} pages carry header"


def d_pagecounter(pdf):
    t = texts(reader(pdf))
    c = _pages_with(t, "PAGE ")
    seq = ("PAGE 1" in "".join(t)) and (len(t) < 2 or "PAGE 2" in "".join(t))
    return seq and c >= min(2, len(t)), f"'PAGE 1'&'PAGE 2'={seq}, {c}/{len(t)} pages"


def d_pagetotal(pdf):
    t = texts(reader(pdf))
    n = len(t)
    ok = f"TOTAL {n}" in "".join(t)
    return ok, f"expected 'TOTAL {n}'"


def d_stringset(pdf):
    t = texts(reader(pdf))
    c = _pages_with(t, "H:")
    return c >= 2, f"{c}/{len(t)} pages show running string"


def d_thead(pdf):
    t = texts(reader(pdf))
    c = _pages_with(t, "HEADCELL")
    return c >= 2, f"header on {c}/{len(t)} pages"


def d_tfoot(pdf):
    t = texts(reader(pdf))
    c = _pages_with(t, "FOOTCELL")
    return c >= 2, f"footer on {c}/{len(t)} pages"


def d_break(pdf):
    rd = reader(pdf)
    t = texts(rd)
    idx = {}
    for m in ("MARK1", "MARK2", "MARK3"):
        idx[m] = next((i for i, x in enumerate(t) if m in x), -1)
    good = len({v for v in idx.values() if v >= 0}) == 3 and list(idx.values()) == sorted(idx.values())
    return good, f"pages={len(t)} idx={idx}"


def d_named(pdf):
    rd = reader(pdf)
    sizes = {(round(float(p.mediabox.width)), round(float(p.mediabox.height))) for p in rd.pages}
    return len(sizes) >= 2, f"{len(sizes)} distinct page sizes"


def d_links(pdf):
    rd = reader(pdf)
    for pg in rd.pages:
        for a in (pg.get("/Annots") or []):
            try:
                if a.get_object().get("/Subtype") == "/Link":
                    return True, "link annotation present"
            except Exception:  # noqa: BLE001
                pass
    return False, "no link annotations"


def d_outline(pdf):
    rd = reader(pdf)
    try:
        o = rd.outline
        return bool(o), f"{len(o)} top-level entries" if o else "empty outline"
    except Exception as e:  # noqa: BLE001
        return False, f"outline error: {e}"[:60]


def d_fonts(pdf):
    rd = reader(pdf)
    found = False
    for pg in rd.pages:
        fonts = (pg.get("/Resources") or {}).get("/Font")
        if not fonts:
            continue
        for fk in fonts:
            try:
                fo = fonts[fk].get_object()
                descs = []
                if "/FontDescriptor" in fo:
                    descs.append(fo["/FontDescriptor"])
                for df in fo.get("/DescendantFonts", []):
                    dfo = df.get_object()
                    if "/FontDescriptor" in dfo:
                        descs.append(dfo["/FontDescriptor"])
                for d in descs:
                    do = d.get_object()
                    if any(k in do for k in ("/FontFile", "/FontFile2", "/FontFile3")):
                        found = True
            except Exception:  # noqa: BLE001
                pass
    return found, "font program embedded" if found else "no embedded font program"


def d_tagged(pdf):
    rd = reader(pdf)
    root = rd.trailer["/Root"]
    marked = root.get("/MarkInfo")
    struct = "/StructTreeRoot" in root
    ok = bool(marked and marked.get_object().get("/Marked")) or struct
    return ok, f"MarkInfo={bool(marked)} StructTreeRoot={struct}"


def d_pdfa(pdf):
    ok = b"pdfaid" in raw(pdf)
    return ok, "XMP pdfaid present" if ok else "no PDF/A XMP"


def d_text(pdf):
    t = texts(reader(pdf))
    n = sum(len(x) for x in t)
    return n > 50, f"{n} chars extracted"


def d_svg(pdf):
    t = texts(reader(pdf))
    return "SVGTEXT" in "".join(t), "SVG text extractable" if "SVGTEXT" in "".join(t) else "SVG text not extractable"


def d_grid(pdf):
    t = texts(reader(pdf))
    joined = "".join(t)
    compact = len(t) <= 3
    allitems = "ITEM40" in joined
    return compact and allitems, f"{len(t)} pages, all items={'yes' if allitems else 'no'}"


def _norm_dates(b):
    b = re.sub(rb"/(CreationDate|ModDate)\s*\([^)]*\)", b"", b)
    b = re.sub(rb"/ID\s*\[[^\]]*\]", b"", b)
    return b


def d_determinism(pdf, pdf2):
    t1 = "".join(texts(reader(pdf)))
    t2 = "".join(texts(reader(pdf2)))
    content = t1 == t2
    bytes_eq = hashlib.sha256(_norm_dates(raw(pdf))).hexdigest() == \
        hashlib.sha256(_norm_dates(raw(pdf2))).hexdigest()
    return content, f"text-identical={content}, bytes-identical-ex-dates={bytes_eq}"


# features whose detector reads an existing fixture rendered for another feature
SRC = {"tagged": "bookmarks", "pdfa": "bookmarks"}

FEATURES = [
    ("size", "CSS @page size", d_size),
    ("margin_top", "@page margin-box header", d_runhead),
    ("page_counter", "counter(page)", d_pagecounter),
    ("page_total", "counter(pages)", d_pagetotal),
    ("string_set", "string-set running header", d_stringset),
    ("thead_repeat", "Repeating table header", d_thead),
    ("tfoot_repeat", "Repeating table footer", d_tfoot),
    ("break_before", "break-before: page", d_break),
    ("named_pages", "Named pages (mixed size)", d_named),
    ("links", "PDF hyperlink annotations", d_links),
    ("bookmarks", "PDF outline / bookmarks", d_outline),
    ("fonts", "Embedded / subset fonts", d_fonts),
    ("tagged", "Tagged PDF (structure)", d_tagged),
    ("pdfa", "PDF/A metadata", d_pdfa),
    ("svg_text", "SVG text preserved", d_svg),
    ("grid", "CSS grid layout", d_grid),
    ("determinism", "Deterministic output", d_determinism),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    if "--no-render" not in sys.argv:
        render_all()
    engines = list(ENGINES)
    results = {}
    for eng in engines:
        results[eng] = {}
        for fid, label, det in FEATURES:
            src = SRC.get(fid, fid)
            p = os.path.join(OUT, eng, src + ".pdf")
            if not os.path.exists(p):
                results[eng][fid] = {"ok": None, "evidence": "missing output"}
                continue
            try:
                if det is d_determinism:
                    ok, ev = det(p, os.path.join(OUT, eng, fid + ".2.pdf"))
                elif det is d_size or det is d_named or det is d_grid or det is d_text or det is d_svg:
                    ok, ev = det(p)
                else:
                    ok, ev = det(p)
                results[eng][fid] = {"ok": bool(ok), "evidence": ev}
            except Exception as e:  # noqa: BLE001
                results[eng][fid] = {"ok": None, "evidence": f"error: {e}"[:80]}

    L = ["# Paged-media feature matrix — existing engines\n",
         "Rendered from `features/*.html`; support detected by PDF introspection "
         "(text per page, geometry, annotations, outline, font descriptors, "
         "structure metadata, XMP). Chrome rendered via CDP `printToPDF` with "
         "`printBackground`, `generateTaggedPDF`, `generateDocumentOutline` and "
         "`preferCSSPageSize` enabled; all engines use print media.\n",
         "Legend: **Y** supported · **~** partial/option-dependent · **N** not supported.\n",
         "| Requirement | " + " | ".join(engines) + " |",
         "|---|" + "---:|" * len(engines)]
    for fid, label, det in FEATURES:
        cells = []
        for eng in engines:
            r = results[eng][fid]
            mark = "Y" if r["ok"] else ("N" if r["ok"] is False else "?")
            cells.append(mark)
        L.append(f"| {label} | " + " | ".join(cells) + " |")
    L.append("\n### Evidence\n")
    for fid, label, det in FEATURES:
        L.append(f"**{label}**")
        for eng in engines:
            r = results[eng][fid]
            L.append(f"- {eng}: {r['evidence']}")
        L.append("")

    with open(os.path.join(HERE, "matrix.json"), "w") as f:
        json.dump(results, f, indent=2)
    with open(os.path.join(HERE, "MATRIX.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    print("wrote features/MATRIX.md")
    # console summary
    for eng in engines:
        ys = sum(1 for fid, _, _ in FEATURES if results[eng][fid]["ok"])
        print(f"  {eng}: {ys}/{len(FEATURES)} supported")


if __name__ == "__main__":
    main()
