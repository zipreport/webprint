"""Derive a PDF outline (bookmarks) and metadata from the source HTML.

WebKit's print path does not emit an outline, so we reconstruct one from the
document's heading structure and map each heading to the page whose text
contains it (via pdftotext). No JavaScript required.
"""
import html.parser
import re
import subprocess
from html.parser import HTMLParser

_WS = re.compile(r"\s+")


def _norm(s):
    return _WS.sub(" ", s).strip().casefold()


class _Extract(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self.meta = {"title": None, "author": None, "description": None, "keywords": None}
        self._h = None
        self._buf = []
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._h = int(tag[1])
            self._buf = []
        elif tag == "title":
            self._in_title = True
            self._buf = []
        elif tag == "meta":
            a = {k.lower(): (v or "") for k, v in attrs}
            name = a.get("name", "").lower()
            if name in self.meta and not self.meta[name]:
                self.meta[name] = a.get("content", "")

    def handle_endtag(self, tag):
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._h is not None:
            text = _WS.sub(" ", "".join(self._buf)).strip()
            if text:
                self.headings.append({"level": self._h, "text": text})
            self._h = None
        elif tag == "title" and self._in_title:
            self.meta["title"] = _WS.sub(" ", "".join(self._buf)).strip()
            self._in_title = False

    def handle_data(self, data):
        if self._h is not None or self._in_title:
            self._buf.append(data)


def extract(source_html):
    """Return (headings, meta) parsed from an HTML file."""
    p = _Extract()
    with open(source_html, encoding="utf-8", errors="replace") as f:
        p.feed(f.read())
    return p.headings, p.meta


def page_texts(pdf_path):
    proc = subprocess.run(["pdftotext", "-layout", pdf_path, "-"],
                          capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"pdftotext failed: {proc.stderr.strip()[:200]}")
    return proc.stdout.split("\f")


def _contains(text, needle):
    if not needle:
        return False
    return re.search(r"(?<!\w)" + re.escape(needle) + r"(?!\w)", text) is not None


def assign_pages(pdf_path, headings):
    """Attach a 1-based page to each heading by text match at or after the
    previous heading's page (document order).

    Searching the whole document from page 1 lets a table of contents (which
    repeats every heading) — or any earlier occurrence of the text — steal the
    destination. A monotonic cursor keeps headings in reading order.
    """
    pages = [_norm(t) for t in page_texts(pdf_path)]
    needles = [_norm(h["text"])[:60] for h in headings]

    # A page that repeats *every* heading is a table of contents / index, not
    # where the sections live; exclude it so it cannot steal the destinations.
    toc = set()
    if len(needles) >= 2 and all(needles):
        for i, t in enumerate(pages):
            if all(_contains(t, n) for n in needles):
                toc.add(i)

    items = []
    cursor = 1
    for h, needle in zip(headings, needles):
        page = cursor
        if needle:
            for i in range(cursor - 1, len(pages)):
                if i in toc:
                    continue
                if _contains(pages[i], needle):
                    page = i + 1
                    break
        cursor = page
        items.append({"level": h["level"], "title": h["text"], "page": page})
    return items


if __name__ == "__main__":
    import json
    import sys
    heads, meta = extract(sys.argv[1])
    print(json.dumps({"meta": meta, "headings": heads}, indent=2))
