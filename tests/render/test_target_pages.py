#!/usr/bin/env python3
"""Phase 1 of target-counter: the element id -> page map computed by
PrintContext after pagination (dumped for inspection when
WEBPRINT_TARGET_PAGES_FILE is set)."""
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import Checker, gtk_init, pdf_page_texts, write  # noqa: E402


def main():
    gtk_init()
    from webkit_engine import WebKitEngine

    work = tempfile.mkdtemp(prefix="wp_targetpages_")
    c = Checker("target_pages")
    body = ('<h1 id="ch1">One</h1>'
            + "".join(f"<p>{'lorem ipsum dolor sit amet ' * 30}</p>" for _ in range(60))
            + '<h1 id="ch2">Two</h1>')
    html = write(os.path.join(work, "doc.html"),
                 '<style>@page{size:A5;margin:18mm}body{font-family:sans-serif}</style>'
                 '<body>' + body + '</body>')
    dump = os.path.join(work, "pages.txt")
    os.environ["WEBPRINT_TARGET_PAGES_FILE"] = dump
    try:
        WebKitEngine(timeout=120).render(html, os.path.join(work, "out.pdf"))
    finally:
        os.environ.pop("WEBPRINT_TARGET_PAGES_FILE", None)

    pages = {}
    if os.path.exists(dump):
        with open(dump) as f:
            for line in f:
                parts = line.split()
                if len(parts) == 2:
                    pages[parts[0]] = int(parts[1])

    c.check("id -> page map produced", bool(pages), f"{pages}")
    c.check("ch1 maps to page 1", pages.get("ch1") == 1, f"ch1={pages.get('ch1')}")
    c.check("ch2 maps to a later page", pages.get("ch2", 0) >= 2, f"ch2={pages.get('ch2')}")

    # Phase 2: target-counter(attr(href), page) parses into the typed content
    # model and renders a placeholder (empty) without breaking the document.
    body2 = ('<p>See <a href="#ch2">chapter</a>.</p>'
             + "".join(f"<p>{'lorem ipsum dolor sit amet ' * 30}</p>" for _ in range(20))
             + '<h1 id="ch2">Two</h1>')
    html2 = write(os.path.join(work, "tc.html"),
                  '<style>a::after{content:target-counter(attr(href), page);}'
                  'body{font-family:sans-serif}</style><body>' + body2 + '</body>')
    from _common import pdf_text
    out2 = os.path.join(work, "tc.pdf")
    try:
        WebKitEngine(timeout=120).render(html2, out2)
        text2 = pdf_text(out2)
        c.check("target-counter parses without breaking layout",
                "See" in text2 and "chapter" in text2)
        c.check("target-counter not rendered as literal text",
                "target-counter(" not in text2)
    except Exception as e:  # noqa: BLE001
        c.check("target-counter parses without breaking layout", False, str(e))

    # Phase 3: engine two-pass resolves target-counter(attr(href), page).
    from _common import pdf_text
    target_body = ('<p>See <a href="#ch2">chapter</a>.</p>'
                   + "".join(f"<p>{'lorem ipsum dolor sit amet ' * 30}</p>" for _ in range(30))
                   + '<h1 id="ch2">Two</h1>')
    # Expected page from a plain render (no target-counter) with the dump.
    plain = write(os.path.join(work, "plain.html"),
                  '<style>body{font-family:sans-serif}</style><body>' + target_body + '</body>')
    dump2 = os.path.join(work, "plain_pages.txt")
    os.environ["WEBPRINT_TARGET_PAGES_FILE"] = dump2
    try:
        WebKitEngine(timeout=120).render(plain, os.path.join(work, "plain.pdf"))
    finally:
        os.environ.pop("WEBPRINT_TARGET_PAGES_FILE", None)
    expected = {}
    if os.path.exists(dump2):
        with open(dump2) as f:
            for line in f:
                parts = line.split()
                if len(parts) == 2:
                    expected[parts[0]] = int(parts[1])

    tc = write(os.path.join(work, "tc2.html"),
               '<style>a::after{content:target-counter(attr(href), page);}'
               'body{font-family:sans-serif}</style><body>' + target_body + '</body>')
    out3 = os.path.join(work, "tc2.pdf")
    WebKitEngine(timeout=180).render(tc, out3)
    text3 = pdf_text(out3)
    m = re.search(r"chapter\s*(\d+)", text3)
    c.check("target-counter resolves to the target page",
            m is not None and "ch2" in expected and int(m.group(1)) == expected["ch2"],
            f"rendered={m.group(1) if m else None} expected={expected.get('ch2')}")

    # F3: the override must win over an author rule with equal specificity
    # (`.toc a::after`), not leave the native placeholder "0".
    tc_author = write(os.path.join(work, "tc_author.html"),
                      '<style>.toc a::after{content:target-counter(attr(href), page);}'
                      'body{font-family:sans-serif}</style>'
                      '<body><p class="toc">See <a href="#ch2">chapter</a>.</p>'
                      + "".join(f"<p>{'lorem ipsum dolor sit amet ' * 30}</p>" for _ in range(30))
                      + '<h1 id="ch2">Two</h1></body>')
    outa = os.path.join(work, "tc_author.pdf")
    WebKitEngine(timeout=180).render(tc_author, outa)
    ma = re.search(r"chapter\s*(\d+)", pdf_text(outa))
    c.check("target-counter override wins over author rule",
            ma is not None and "ch2" in expected and int(ma.group(1)) == expected["ch2"],
            f"rendered={ma.group(1) if ma else None} expected={expected.get('ch2')}")

    # Warm session: render a plain doc first (spawns the WebProcess), then a
    # target-counter doc on the same reused session.
    warm = WebKitEngine(timeout=180)
    after = os.path.join(work, "warm_after.pdf")
    try:
        warm.render(plain, os.path.join(work, "warm_plain.pdf"))
        warm.render(tc, os.path.join(work, "warm_tc.pdf"))
        # The measure-only pass marker and the override style sheet must not
        # leak into the next document on the same reused WebView.
        warm.render(plain, after)
    finally:
        warm.close()
    m2 = re.search(r"chapter\s*(\d+)", pdf_text(os.path.join(work, "warm_tc.pdf")))
    c.check("target-counter on a warm session",
            m2 is not None and int(m2.group(1)) == expected.get("ch2"),
            f"rendered={m2.group(1) if m2 else None} expected={expected.get('ch2')}")
    ta = pdf_text(after)
    c.check("session renders normally after a target-counter document",
            "See" in ta and "Two" in ta and "chapter" in ta, ta[:60])

    # Author HTML must not be able to assert the engine's measure-only marker
    # (which would otherwise produce a blank page in the fork's print path).
    spoof = write(os.path.join(work, "marker_spoof.html"),
                  '<html data-webprint-target-pages-only="1"><body>'
                  '<p>VISIBLESPOOF</p></body></html>')
    spoof_pdf = os.path.join(work, "marker_spoof.pdf")
    WebKitEngine(timeout=60).render(spoof, spoof_pdf)
    c.check("author-spoofed measure marker is ignored",
            "VISIBLESPOOF" in pdf_text(spoof_pdf), pdf_text(spoof_pdf)[:40])

    # target-counter + footnote in one document: the measure-only first pass
    # must not drop footnote painting from the final pass.
    combo_body = ('<p>See <a href="#end">end</a>.</p>'
                  '<p>Ref<span class="fn">COMBOFOOTNOTE</span>.</p>'
                  + "".join(f'<p>{"lorem ipsum dolor sit amet " * 30}</p>' for _ in range(20))
                  + '<h1 id="end">End</h1>')
    combo = write(os.path.join(work, "combo.html"),
                  '<style>a::after{content:target-counter(attr(href), page);}'
                  '.fn{float:footnote;font-size:9pt}body{font-family:sans-serif}</style>'
                  '<body>' + combo_body + '</body>')
    combo_pdf = os.path.join(work, "combo.pdf")
    WebKitEngine(timeout=180).render(combo, combo_pdf)
    ctext = pdf_text(combo_pdf)
    cpages = pdf_page_texts(combo_pdf)
    end_page = next((i + 1 for i, p in enumerate(cpages) if "End" in p.split()), None)
    cm = re.search(r"See\s+end\s*(\d+)", ctext)
    c.check("target-counter + footnote renders both",
            "COMBOFOOTNOTE" in ctext and "target-counter(" not in ctext
            and cm is not None and end_page is not None and int(cm.group(1)) == end_page,
            f"m={cm.group(1) if cm else None} end_page={end_page} note={'COMBOFOOTNOTE' in ctext}")

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
