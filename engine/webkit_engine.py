"""Compatibility shim for zpdf imports.

The Python binding layer now lives in the separate ``zipreport/pyzwebkitgtk``
project (``pyzwebkitgtk.engine``). zpdf keeps this module so existing imports
(``from webkit_engine import WebKitEngine``) keep working while the sibling
checkout is mounted in the container (``/pyzwebkitgtk``) or checked out next to
this repository (``../pyzwebkitgtk``). Set ``PYZWEBKITGTK_SRC`` to override.
"""
import os
import sys


def _load_impl():
    candidates = []
    env = os.environ.get("PYZWEBKITGTK_SRC")
    if env:
        candidates.append(env)
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    candidates.append(os.path.join(root, "..", "pyzwebkitgtk", "src"))
    candidates.append(os.path.join(root, "pyzwebkitgtk", "src"))
    for cand in candidates:
        if cand and os.path.isdir(cand):
            cand = os.path.abspath(cand)
            if cand not in sys.path:
                sys.path.insert(0, cand)
            break
    try:
        import pyzwebkitgtk.engine as impl
    except ImportError as exc:  # pragma: no cover - environment error path
        raise ImportError(
            "pyzwebkitgtk bindings not found; clone zipreport/pyzwebkitgtk beside "
            "this repo or set PYZWEBKITGTK_SRC to its src directory (%s)" % exc
        ) from exc
    return impl


_impl = _load_impl()
# Make ``import webkit_engine`` resolve to the real module object so tests and
# callers that patch module globals (e.g. VENDOR_DIR) affect the implementation.
sys.modules[__name__] = _impl
