#!/usr/bin/env python3
"""WebPrint CLI: render an HTML file to PDF using the WebKit engine.

Usage:
  webprint render input.html -o out.pdf [--js] [--timeout 60]
                             [--page-size A4] [--margin 0] [--repeat N] [--json]
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from webkit_engine import SecurityPolicy, WebKitEngine, RenderError  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(prog="webprint", description="WebPrint HTML->PDF engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render", help="render an HTML file to PDF")
    r.add_argument("input")
    r.add_argument("-o", "--output", required=True)
    r.add_argument("--js", action="store_true", help="enable page JavaScript (off by default)")
    r.add_argument("--timeout", type=int, default=60)
    r.add_argument("--page-size", default=None, help="A4|A3|A5|Letter|Legal (default: CSS @page)")
    r.add_argument("--margin", type=float, default=None, help="uniform margin in mm (default: CSS @page)")
    r.add_argument("--repeat", type=int, default=1, help="render N times (measures amortization)")
    r.add_argument("--json", action="store_true", help="emit JSON metrics")
    r.add_argument("--bundle-root", default=None,
                   help="directory the document may load assets from (default: its own dir)")
    r.add_argument("--max-doc-mb", type=float, default=64.0,
                   help="per-document HTML size cap in MB")
    r.add_argument("--max-asset-mb", type=float, default=None,
                   help="per-asset (image/CSS/JS) size cap in MB (default: --max-doc-mb)")
    r.add_argument("--max-pages", type=int, default=10000, help="page-count cap (0 = unlimited)")
    r.add_argument("--max-total-mb", type=float, default=256.0,
                   help="aggregate bytes served across a document")
    r.add_argument("--dpi", type=int, default=None,
                   help="print resolution in dpi (default: GTK backend, ~300)")
    r.add_argument("--ready-message", default=None,
                   help="wait for this script message before printing (e.g. Paged.js ready)")
    r.add_argument("--paged", action="store_true",
                   help="enable CSS paged media via the vendored Paged.js polyfill "
                        "(JS on; supports @page margin boxes, running elements, counters)")
    args = ap.parse_args(argv)

    if args.cmd == "render":
        asset_mb = args.max_asset_mb if args.max_asset_mb is not None else args.max_doc_mb
        policy = SecurityPolicy(js=args.js or args.paged,
                                max_doc_bytes=int(args.max_doc_mb * 1024 * 1024),
                                max_asset_bytes=int(asset_mb * 1024 * 1024),
                                max_pages=args.max_pages,
                                max_total_bytes=int(args.max_total_mb * 1024 * 1024))
        engine = WebKitEngine(timeout=args.timeout, page_size=args.page_size,
                              margin_mm=args.margin, policy=policy,
                              bundle_root=args.bundle_root, dpi=args.dpi,
                              ready_message=args.ready_message, paged=args.paged)
        base, ext = os.path.splitext(os.path.abspath(args.output))
        results = []
        t_all = time.perf_counter()
        for i in range(args.repeat):
            out = args.output if args.repeat == 1 else f"{base}.{i}{ext}"
            try:
                res = engine.render(args.input, out)
            except RenderError as e:
                print(f"error: {e}", file=sys.stderr)
                return 1
            results.append(res)
        wall = time.perf_counter() - t_all
        if args.json:
            import json
            total_pages = sum(r.pages for r in results)
            print(json.dumps({
                "input": os.path.abspath(args.input),
                "renders": [res.as_dict() for res in results],
                "repeat": args.repeat, "wall_s": round(wall, 4),
                "pages": total_pages,
                "pages_per_s": round(total_pages / wall, 2) if wall else None,
            }, indent=2))
        else:
            for res in results:
                print(f"{res.path}  {res.pages}p  {res.bytes} B  "
                      f"load={res.load_s*1000:.0f}ms print={res.print_s*1000:.0f}ms "
                      f"total={res.total_s*1000:.0f}ms")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
