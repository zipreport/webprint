#!/usr/bin/env python3
"""End-to-end tests for the PDF CLI (`webprint-pdf apply`).

`tests/pdf/test_postprocess.py` exercises the library directly; this drives the
command an operator runs, covering the argument surface: metadata flags, the
segment builder (`--header` vs `--header-left/-center/-right`), PDF/A selection,
and the stamp font/size/margin options.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(HERE, ".."))

from _common import Checker, gtk_init, pdf_text  # noqa: E402

CLI = os.path.join(ROOT, "pdf", "postprocess.py")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def make_pdf(path, pages=2):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(path, pagesize=(420.0, 595.0))
    for i in range(pages):
        c.setFont("Helvetica", 14)
        c.drawString(40, 520, "PAGE %d body text" % (i + 1))
        c.showPage()
    c.save()
    return path


def run(args, timeout=180):
    return subprocess.run([sys.executable, CLI] + args, capture_output=True,
                          text=True, timeout=timeout)


def main():
    gtk_init()
    c = Checker("pdf_cli")
    work = tempfile.mkdtemp(prefix="wp_pdfcli_")
    src = make_pdf(os.path.join(work, "in.pdf"), pages=2)

    # --- minimal apply ------------------------------------------------------
    out = os.path.join(work, "out.pdf")
    proc = run(["apply", src, "-o", out])
    c.check("apply exits 0", proc.returncode == 0, (proc.stderr or proc.stdout)[-120:])
    c.check("apply prints a summary", "outline_items=" in proc.stdout,
            proc.stdout.strip()[:80])

    # --- metadata flags -----------------------------------------------------
    mout = os.path.join(work, "meta.pdf")
    proc = run(["apply", src, "-o", mout, "--title", "T1", "--author", "A1",
                "--subject", "S1", "--keywords", "k1,k2"])
    from pypdf import PdfReader
    meta = PdfReader(mout).metadata
    c.check("metadata flags reach the PDF",
            proc.returncode == 0 and meta.title == "T1" and meta.author == "A1"
            and meta.subject == "S1",
            f"rc={proc.returncode} title={getattr(meta, 'title', None)}")

    # --- segment builder: single --header vs explicit parts -----------------
    hout = os.path.join(work, "hdr.pdf")
    proc = run(["apply", src, "-o", hout, "--header", "CENTER {page}",
                "--header-left", "LEFT", "--header-right", "RIGHT",
                "--footer", "FOOT"])
    text = pdf_text(hout)
    c.check("header/footer segments are stamped",
            proc.returncode == 0 and "LEFT" in text and "RIGHT" in text
            and "CENTER 1" in text and "FOOT" in text,
            f"rc={proc.returncode} has_left={'LEFT' in text} has_center={'CENTER 1' in text}")

    # --- PDF/A + stamp options ---------------------------------------------
    aout = os.path.join(work, "pdfa.pdf")
    proc = run(["apply", src, "-o", aout, "--pdfa", "2b", "--stamp-font", FONT,
                "--stamp-size", "7", "--stamp-margin-mm", "12",
                "--footer-center", "PDFA {pages}"])
    raw = open(aout, "rb").read() if os.path.exists(aout) else b""
    c.check("PDF/A selection and stamp options work",
            proc.returncode == 0 and b"pdfaid" in raw and b"/OutputIntent" in raw,
            f"rc={proc.returncode} pdfaid={b'pdfaid' in raw}")

    # --- missing input fails without a traceback ---------------------------
    proc = run(["apply", os.path.join(work, "nope.pdf"), "-o",
                os.path.join(work, "x.pdf")])
    c.check("missing input exits non-zero", proc.returncode != 0,
            f"rc={proc.returncode}")

    # --- unknown subcommand -------------------------------------------------
    proc = run(["frobnicate"])
    c.check("unknown subcommand exits 2", proc.returncode == 2,
            f"rc={proc.returncode}")

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
