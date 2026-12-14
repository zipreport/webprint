"""Compatibility shim: target_counter lives in pyzwebkitgtk.target_counter."""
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
    import pyzwebkitgtk.target_counter as impl
    return impl


_impl = _load_impl()
sys.modules[__name__] = _impl
