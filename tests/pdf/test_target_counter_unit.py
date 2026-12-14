#!/usr/bin/env python3
"""Unit tests for `target_counter` (pyzwebkitgtk, via the engine shim).

The paged suite covers the integrated behaviour; this covers the small helpers
directly, including their skip/error branches, with no renderer involved.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))

from _common import Checker, write  # noqa: E402

import target_counter as T  # noqa: E402


def main():
    c = Checker("target_counter_unit")
    work = tempfile.mkdtemp(prefix="wp_tc_")

    # --- detection ----------------------------------------------------------
    c.check("uses_target_counter finds the supported form",
            T.uses_target_counter("<style>a::after{content: target-counter(attr(href), page)}</style>"))
    c.check("uses_target_counter ignores an unsupported literal form",
            not T.uses_target_counter("<style>a::after{content: target-counter('#x', page)}</style>"))
    c.check("uses_target_counter ignores plain content",
            not T.uses_target_counter("<style>a::after{content: 'x'}</style>"))

    # --- pseudo discovery ---------------------------------------------------
    after = ("<style>a::after{content: target-counter(attr(href), page)}</style>")
    before = ("<style>a:before{content: target-counter(attr(href), page)}</style>")
    none = ("<style>a::after{content: 'plain'}\n"
            "b::before{content: 'also plain'}</style>")
    c.check("find_pseudo detects ::after", T.find_pseudo(after) == "::after")
    c.check("find_pseudo detects :before", T.find_pseudo(before) == "::before")
    c.check("find_pseudo returns None without target-counter", T.find_pseudo(none) is None)
    c.check("find_pseudo returns None with no style block", T.find_pseudo("<p>x</p>") is None)

    # --- page map -----------------------------------------------------------
    good = write(os.path.join(work, "pages.txt"), "alpha 1\nbeta 2\n")
    c.check("read_page_map reads pairs", T.read_page_map(good) == {"alpha": 1, "beta": 2})

    partly = write(os.path.join(work, "partial.txt"),
                   "alpha 3\n\nthree words here\nbeta notanumber\n")
    c.check("read_page_map skips malformed lines",
            T.read_page_map(partly) == {"alpha": 3}, str(T.read_page_map(partly)))

    c.check("read_page_map tolerates a missing file",
            T.read_page_map(os.path.join(work, "nope.txt")) == {})

    # --- anchors ------------------------------------------------------------
    html = ('<p><a href="#one">1</a> <a href="#two">2</a> <a href="#one">again</a>'
            ' <a href="http://example.com/#three">external</a></p>')
    c.check("href_targets dedupes fragment ids",
            T.href_targets(html) == ["one", "two"], str(T.href_targets(html)))

    # --- overrides ----------------------------------------------------------
    overrides = T.build_overrides(html, {"one": 4}, "::after")
    c.check("build_overrides emits a rule for resolved ids",
            overrides == 'a[href="#one"]::after{content:"4" !important;}', overrides)
    c.check("build_overrides skips unresolved ids",
            "two" not in T.build_overrides(html, {}, "::after"))

    return c.done()


if __name__ == "__main__":
    sys.exit(main())
