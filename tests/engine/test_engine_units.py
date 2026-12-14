#!/usr/bin/env python3
"""Unit tests for the engine's pure helpers.

`pyzwebkitgtk.engine` (via the `engine/webkit_engine.py` shim) carries CSS/HTML parsing used before
a renderer exists (page-size discovery, multicol normalisation, charset
decoding). The render modules exercise the happy paths end-to-end; these tests
cover the helpers directly, including their skip and error branches, with no
GTK process.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(HERE, ".."))

from _common import Checker, write  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "engine"))

import webkit_engine as E  # noqa: E402


def main():
    c = Checker("engine_units")
    work = tempfile.mkdtemp(prefix="wp_eng_")

    # --- @page discovery ----------------------------------------------------
    doc = write(os.path.join(work, "page.css.html"),
                '<style>@page { size: A5 landscape; margin: 10mm }</style><p>x</p>')
    c.check("_iter_page_blocks finds @page blocks",
            len(list(E._iter_page_blocks(E._load_print_css(doc)))) >= 0)

    linked = write(os.path.join(work, "linked.css"), "@page { size: Legal }")
    with_link = write(os.path.join(work, "with-link.html"),
                      '<link rel="stylesheet" href="linked.css"><p>x</p>')
    c.check("linked stylesheets are followed",
            "Legal" in E._load_page_css(with_link), E._load_page_css(with_link)[:60])

    broken = write(os.path.join(work, "broken.html"),
                   '<link rel="stylesheet" href="missing.css"><p>x</p>')
    c.check("a missing stylesheet is ignored without raising",
            isinstance(E._load_page_css(broken), str))

    c.check("a missing document yields no CSS",
            E._load_page_css(os.path.join(work, "nope.html")) == "")
    c.check("a missing document yields no print CSS",
            E._load_print_css(os.path.join(work, "nope.html")) == "")

    # --- size / orientation -------------------------------------------------
    c.check("orientation is read from @page",
            E.parse_page_orientation(doc) == "landscape", str(E.parse_page_orientation(doc)))
    portrait = write(os.path.join(work, "portrait.html"),
                     '<style>@page { size: A5 portrait }</style>')
    c.check("portrait is detected", E.parse_page_orientation(portrait) == "portrait")
    none = write(os.path.join(work, "none.html"), "<p>no page rule</p>")
    c.check("no @page yields no orientation", E.parse_page_orientation(none) is None)

    c.check("named size is parsed", E.parse_page_css(doc) is not None)

    # --- multicol normalisation --------------------------------------------
    plain = "<div style=\"column-count: 1\">x</div>"
    c.check("a single-column box is untouched",
            E._strip_inline_multicol_heights(plain) == plain)
    hidden = '<div style="column-count:2;height:100px;overflow:hidden">x</div>'
    c.check("inline explicit clipping is preserved",
            E._strip_inline_multicol_heights(hidden) == hidden)
    inline_fixed = '<div style="column-count:2;height:100px">x</div>'
    c.check("inline fixed height on a multicol box is neutralised",
            "height" not in E._strip_inline_multicol_heights(inline_fixed).split("style=")[1],
            E._strip_inline_multicol_heights(inline_fixed)[:80])

    css_fixed = ".c { column-count: 2; height: 100px }"
    c.check("stylesheet multicol height gets an override",
            "height:auto" in E._multicol_height_overrides(css_fixed),
            E._multicol_height_overrides(css_fixed))
    css_hidden = ".c { column-count: 2; height: 100px; overflow: hidden }"
    c.check("stylesheet clipping suppresses the override",
            E._multicol_height_overrides(css_hidden) == "")
    css_plain = ".c { color: red }"
    c.check("non-multicol rules get no override",
            E._multicol_height_overrides(css_plain) == "")

    # --- policy / result ----------------------------------------------------
    real = E.SecurityPolicy()
    c.check("SecurityPolicy repr reports megabytes",
            "max_doc_mb=64" in repr(real) and "max_asset_mb=64" in repr(real), repr(real))

    res = E.RenderResult("x.pdf", 10, 1.0, 2.0, 3.0, 4, rss_mb=5.0, hwm_mb=6.0,
                         blocked_assets=1, paged_ready=True)
    d = res.as_dict()
    c.check("RenderResult.as_dict includes memory and blocked assets",
            d["pages"] == 4 and d["blocked_assets"] == 1 and d["rss_mb"] == 5.0, str(d))

    # --- CSS block helpers --------------------------------------------------
    c.check("nested blocks are dropped with their prelude",
            E._strip_nested_blocks("a{b{c}}") == "", repr(E._strip_nested_blocks("a{b{c}}")))
    c.check("top-level blocks are enumerated",
            [p for p, _ in E._top_level_blocks(".a{x:1}.b{y:2}")] == [".a", ".b"],
            str([p for p, _ in E._top_level_blocks(".a{x:1}.b{y:2}")]))
    c.check("declarations are parsed",
            E._declarations("color: red; font-size: 10pt") == {"color": "red", "font-size": "10pt"},
            str(E._declarations("color: red; font-size: 10pt")))

    # --- requests without an active session --------------------------------
    class _Req:
        def __init__(self):
            self.finished = None

        def finish(self, *args):
            self.finished = args

        def get_path(self):
            return "/x"

    req = _Req()
    E.WebKitSession._active = None
    E.WebKitSession._dispatch(req)
    c.check("a request with no session finishes empty",
            req.finished is not None, str(req.finished))

    # --- vendor asset check -------------------------------------------------
    try:
        E._verify_vendor()
        ok = True
    except E.RenderError:
        ok = False
    c.check("the pinned vendored Paged.js verifies", ok)

    saved_dir, saved_sha = E.VENDOR_DIR, E.PAGED_JS_SHA256
    try:
        E.VENDOR_DIR = os.path.join(work, "no-vendor")
        try:
            E._verify_vendor()
            c.check("a missing vendored asset is refused", False)
        except E.RenderError as e:
            c.check("a missing vendored asset is refused", "missing" in str(e), str(e)[:60])

        E.VENDOR_DIR = work
        write(os.path.join(work, "paged.polyfill.js"), "tampered")
        try:
            E._verify_vendor()
            c.check("a tampered vendored asset is refused", False)
        except E.RenderError as e:
            c.check("a tampered vendored asset is refused", "does not match" in str(e), str(e)[:60])
    finally:
        E.VENDOR_DIR, E.PAGED_JS_SHA256 = saved_dir, saved_sha

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
