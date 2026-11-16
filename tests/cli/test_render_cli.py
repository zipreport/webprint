#!/usr/bin/env python3
"""End-to-end tests for the CLI (`api/webprint_render.py`).

The other modules call the engine classes directly, which left the CLI at 0%
coverage: flag parsing, `--json` metrics, `--repeat`, the size-cap split between
`--max-doc-mb` and `--max-asset-mb`, and the error exit path were untested. This
module drives the real process, as an operator would.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(HERE, ".."))

from _common import Checker, gtk_init, mediabox_mm, pdf_pages, write  # noqa: E402

CLI = os.path.join(ROOT, "api", "webprint_render.py")

DOC = """<!doctype html><html><head><meta charset="utf-8"><style>
@page { size: A4; margin: 18mm }
body { font-family: sans-serif; font-size: 11pt }
p { margin: 0 0 6pt }
</style></head><body>__BODY__</body></html>"""


def body(n=8):
    return "".join("<p>Paragraph %d with enough words to make a line.</p>" % i
                   for i in range(n))


def run(args, timeout=180):
    return subprocess.run([sys.executable, CLI] + args, capture_output=True,
                          text=True, timeout=timeout)


def main():
    gtk_init()
    work = tempfile.mkdtemp(prefix="wp_cli_")
    c = Checker("cli")
    html = write(os.path.join(work, "doc.html"), DOC.replace("__BODY__", body()))

    # --- basic render -------------------------------------------------------
    out = os.path.join(work, "basic.pdf")
    proc = run(["render", html, "-o", out])
    c.check("render exits 0", proc.returncode == 0,
            (proc.stderr or proc.stdout)[-120:])
    c.check("render writes a PDF", os.path.exists(out) and pdf_pages(out) >= 1,
            f"exists={os.path.exists(out)}")
    c.check("render prints a one-line summary", "1p" in proc.stdout, proc.stdout.strip()[:80])

    # --- --json metrics -----------------------------------------------------
    jout = os.path.join(work, "json.pdf")
    proc = run(["render", html, "-o", jout, "--json"])
    payload = {}
    try:
        payload = json.loads(proc.stdout)
    except Exception:  # noqa: BLE001
        pass
    c.check("--json emits parseable metrics", bool(payload), proc.stdout[:80])
    c.check("--json reports pages, renders and throughput",
            payload.get("pages") == payload.get("renders", [{}])[0].get("pages")
            and payload.get("repeat") == 1
            and isinstance(payload.get("pages_per_s"), (int, float)),
            f"pages={payload.get('pages')} repeat={payload.get('repeat')} "
            f"pps={payload.get('pages_per_s')}")

    # --- --repeat -----------------------------------------------------------
    rout = os.path.join(work, "rep.pdf")
    proc = run(["render", html, "-o", rout, "--repeat", "2", "--json"])
    payload = json.loads(proc.stdout or "{}")
    c.check("--repeat renders N files with distinct names",
            os.path.exists(os.path.join(work, "rep.0.pdf"))
            and os.path.exists(os.path.join(work, "rep.1.pdf")),
            f"files={sorted(f for f in os.listdir(work) if f.startswith('rep.'))}")
    c.check("--repeat reports every render", payload.get("repeat") == 2
            and len(payload.get("renders", [])) == 2,
            f"repeat={payload.get('repeat')} renders={len(payload.get('renders', []))}")

    # --- --page-size / --margin reach the backend ---------------------------
    sout = os.path.join(work, "a5.pdf")
    run(["render", html, "-o", sout, "--page-size", "A5", "--margin", "12"])
    w_mm, h_mm = mediabox_mm(sout)
    c.check("--page-size A5 is honoured", abs(w_mm - 148) < 2 and abs(h_mm - 210) < 2,
            f"{w_mm:.1f}x{h_mm:.1f} mm")

    # --- --max-doc-mb rejects an oversized document -------------------------
    tiny = os.path.join(work, "tiny.pdf")
    proc = run(["render", html, "-o", tiny, "--max-doc-mb", "0.0001"])
    c.check("--max-doc-mb rejects the document cleanly",
            proc.returncode == 1 and "error:" in proc.stderr.lower(),
            f"rc={proc.returncode} stderr={proc.stderr.strip()[:80]}")

    # --- --max-asset-mb is separate from --max-doc-mb -----------------------
    # A stylesheet larger than the asset cap but smaller than the document cap
    # must be blocked, while the document itself is accepted.
    big_css = write(os.path.join(work, "big.css"), "/*" + "x" * 40000 + "*/")
    asset_doc = write(os.path.join(work, "asset.html"),
                      '<!doctype html><html><head><meta charset="utf-8">'
                      '<link rel="stylesheet" href="big.css"></head>'
                      "<body><p>ASSETDOC</p></body></html>")
    aout = os.path.join(work, "asset.pdf")
    proc = run(["render", asset_doc, "-o", aout, "--max-asset-mb", "0.001",
                "--max-doc-mb", "1", "--json"])
    payload = json.loads(proc.stdout or "{}")
    blocked = payload.get("renders", [{}])[0].get("blocked_assets", 0)
    c.check("--max-asset-mb caps assets independently of the document",
            proc.returncode == 0 and blocked >= 1,
            f"rc={proc.returncode} blocked={blocked} stderr={proc.stderr.strip()[:60]}")

    # --- --paged runs -------------------------------------------------------
    pout = os.path.join(work, "paged.pdf")
    proc = run(["render", html, "-o", pout, "--paged"])
    c.check("--paged renders", proc.returncode == 0 and os.path.exists(pout),
            (proc.stderr or proc.stdout)[-80:])

    # --- unknown subcommand -------------------------------------------------
    proc = run(["frobnicate"])
    c.check("unknown subcommand exits 2", proc.returncode == 2,
            f"rc={proc.returncode}")

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
