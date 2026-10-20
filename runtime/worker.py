#!/usr/bin/env python3
"""WebPrint warm worker: render many documents in one reused WebKit view.

Amortizes engine startup and font/resource initialization across jobs (ADR-004),
tracks resident memory of the whole process tree, and recycles on a document
count or memory high-water mark.

Usage:
  worker.py --jobs jobs.json [--warmup K] [--max-docs N] [--max-rss-mb M]
            [--js] [--json]

jobs.json: [{"input": path, "output": path, "page_size": "A4", "margin": 0}, ...]
Exit codes: 0 = all jobs done; 3 = recycled (restart worker).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from webkit_engine import (RenderError, SecurityPolicy, WebKitSession,  # noqa: E402
                           process_rss_mb)

PAGE = os.sysconf("SC_PAGE_SIZE")


def tree_rss_mb(root_pid):
    """Sum RSS (MiB) over the process tree rooted at root_pid."""
    kids = {}
    rss = {}
    try:
        for pid in os.listdir("/proc"):
            if not pid.isdigit():
                continue
            try:
                with open(f"/proc/{pid}/stat") as f:
                    parts = f.read().rsplit(") ", 1)[1].split()
                ppid = int(parts[1])
                rss_pages = int(parts[21])
            except (OSError, IndexError, ValueError):
                continue
            kids.setdefault(ppid, []).append(int(pid))
            rss[int(pid)] = rss_pages * PAGE
    except OSError:
        pass
    total, stack, seen = 0, [root_pid], set()
    while stack:
        p = stack.pop()
        if p in seen:
            continue
        seen.add(p)
        total += rss.get(p, 0)
        stack.extend(kids.get(p, ()))
    return total / (1024 * 1024)


def _apply_overlay(session, source, pdf, args, post_py, overlay_py, root, margin=None):
    """Merge styled header/footer bands into the rendered PDF, in place."""
    band_dir = pdf + ".bands"
    os.makedirs(band_dir, exist_ok=True)
    build = [post_py, overlay_py, "build-bands", "--content-pdf", pdf,
             "--source-html", source, "--header-mm", str(args.overlay_header_mm),
             "--footer-mm", str(args.overlay_footer_mm), "--out-dir", band_dir]
    if isinstance(margin, (int, float)):
        build += ["--content-margin-mm", str(margin)]
    for flag, val in (("--header", args.overlay_header), ("--footer", args.overlay_footer),
                      ("--first-header", args.first_header), ("--first-footer", args.first_footer)):
        if val:
            build += [flag, val]
    subprocess.run(build, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    merge = [post_py, overlay_py, "merge", "--content-pdf", pdf,
             "--header-mm", str(args.overlay_header_mm),
             "--footer-mm", str(args.overlay_footer_mm),
             "--out", pdf + ".merged.pdf"]
    # Bands use an arbitrary page size and must not share the warm worker's page
    # geometry; render them in a dedicated process.
    cli = os.path.join(root, "api", "webprint_render.py")
    for kind in ("header", "footer"):
        if getattr(args, "overlay_" + kind):
            html = os.path.join(band_dir, kind + ".html")
            out = os.path.join(band_dir, kind + ".pdf")
            fragment = getattr(args, "overlay_" + kind, None)
            staged = None
            bundle_root = band_dir
            if fragment:
                # Resolve relative assets (logos, CSS) beside the fragment.
                bundle_root = os.path.dirname(os.path.abspath(fragment))
                staged = os.path.join(bundle_root, f".webprint-band-{os.getpid()}-{kind}.html")
                shutil.copyfile(html, staged)
                html = staged
            cmd = [sys.executable, cli, "render", html, "-o", out]
            if fragment:
                cmd += ["--bundle-root", bundle_root]
            try:
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
            finally:
                if staged:
                    try:
                        os.remove(staged)
                    except OSError:
                        pass
            merge += [f"--{kind}-pdf", out]
    subprocess.run(merge, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.replace(pdf + ".merged.pdf", pdf)
    shutil.rmtree(band_dir, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="webprint-worker")
    ap.add_argument("--jobs", required=True)
    ap.add_argument("--warmup", type=int, default=0)
    ap.add_argument("--max-docs", type=int, default=0, help="0 = unlimited")
    ap.add_argument("--max-rss-mb", type=float, default=0, help="0 = unlimited")
    ap.add_argument("--js", action="store_true")
    ap.add_argument("--paged", action="store_true",
                    help="CSS paged media via bundled Paged.js (JS on)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--pdfa", default="none", choices=["none", "2b", "3b"])
    ap.add_argument("--outline", default="none", choices=["none", "auto"])
    ap.add_argument("--overlay-header", default=None, help="styled header HTML fragment")
    ap.add_argument("--overlay-footer", default=None, help="styled footer HTML fragment")
    ap.add_argument("--overlay-header-mm", type=float, default=14.0)
    ap.add_argument("--overlay-footer-mm", type=float, default=10.0)
    ap.add_argument("--first-header", default=None)
    ap.add_argument("--first-footer", default=None)
    for flag in ("header", "header-left", "header-right",
                 "footer", "footer-left", "footer-right", "stamp-margin-mm"):
        ap.add_argument("--" + flag, default=None)
    args = ap.parse_args(argv)
    ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    POST_PY = os.environ.get("WEBPRINT_PDF_PYTHON", os.path.join(ROOT, ".venv", "bin", "python"))
    POST = os.path.join(ROOT, "pdf", "postprocess.py")
    OVERLAY = os.path.join(ROOT, "pdf", "overlay.py")
    postproc = args.pdfa != "none" or args.outline != "none"
    overlay = bool(args.overlay_header or args.overlay_footer)

    jobs = json.load(open(args.jobs))
    Gtk.init()
    session = WebKitSession(policy=SecurityPolicy(js=args.js or args.paged), paged=args.paged)
    mypid = os.getpid()

    # uncounted warmup to reach steady state
    if jobs:
        first = jobs[0]
        warm_size = first.get("page_size")
        if isinstance(warm_size, list):
            warm_size = tuple(warm_size)
        for _ in range(args.warmup):
            try:
                session.render(first["input"], first["output"] + ".warmup",
                               page_size=warm_size, margin_mm=first.get("margin"))
                os.remove(first["output"] + ".warmup")
            except Exception:  # noqa: BLE001
                break

    rows = []
    peak_tree = tree_rss_mb(mypid)
    t0 = time.perf_counter()
    done = 0
    failures = 0
    failed_outputs = []
    recycled = False
    remaining = []
    for idx, job in enumerate(jobs):
        if args.max_docs and done >= args.max_docs:
            recycled = True
            remaining = [j.get("output") for j in jobs[idx:]]
            break
        post_s = 0.0
        work = postproc or overlay
        render_out = job["output"] + ".raw.pdf" if work else job["output"]
        try:
            page_size = job.get("page_size")
            if isinstance(page_size, list):
                page_size = tuple(page_size)  # JSON array -> custom (w, h)
            res = session.render(job["input"], render_out,
                                 page_size=page_size,
                                 margin_mm=job.get("margin"))
            if overlay:
                t_ov = time.perf_counter()
                _apply_overlay(session, job["input"], render_out, args, POST_PY, OVERLAY,
                               ROOT, job.get("margin"))
                post_s += time.perf_counter() - t_ov
            if postproc:
                t_post = time.perf_counter()
                post_args = ["--outline", args.outline, "--pdfa", args.pdfa]
                for flag in ("header", "header-left", "header-right",
                             "footer", "footer-left", "footer-right", "stamp-margin-mm"):
                    val = getattr(args, flag.replace("-", "_"))
                    if val is not None:
                        post_args += ["--" + flag, str(val)]
                subprocess.run([POST_PY, POST, "apply", render_out, "-o", job["output"],
                                "--source-html", job["input"]] + post_args, check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                post_s = time.perf_counter() - t_post
                os.remove(render_out)
            elif work:
                os.replace(render_out, job["output"])
        except Exception as e:  # noqa: BLE001 - isolate any per-job failure
            # Isolate per job: one bad document must not lose the rest of a batch.
            failures += 1
            failed_outputs.append(job.get("output"))
            print(f"job {done + 1} error: {e}", file=sys.stderr)
            for scratch in (render_out, render_out + ".bands"):
                try:
                    if os.path.isdir(scratch):
                        shutil.rmtree(scratch, ignore_errors=True)
                    elif os.path.exists(scratch):
                        os.remove(scratch)
                except OSError:
                    pass
            continue
        done += 1
        tree = tree_rss_mb(mypid)
        peak_tree = max(peak_tree, tree)
        rows.append({"n": done, "pages": res.pages,
                     "load_s": round(res.load_s, 4), "print_s": round(res.print_s, 4),
                     "post_s": round(post_s, 4), "tree_rss_mb": round(tree, 1)})
        if args.json:
            print(json.dumps(rows[-1]), flush=True)
        else:
            extra = f" post={post_s*1000:.0f}ms" if postproc else ""
            print(f"[{done}] {res.pages}p load={res.load_s*1000:.0f}ms "
                  f"print={res.print_s*1000:.0f}ms{extra} treeRSS={tree:.0f}MB", flush=True)
        if args.max_rss_mb and tree > args.max_rss_mb and idx + 1 < len(jobs):
            recycled = True
            remaining = [j.get("output") for j in jobs[idx + 1:]] + failed_outputs
            break

    wall = time.perf_counter() - t0
    pages = sum(r["pages"] for r in rows)
    rss, hwm = process_rss_mb()
    summary = {"docs": done, "failures": failures, "pages": pages,
               "pdfa": args.pdfa, "outline": args.outline,
               "wall_s": round(wall, 4),
               "pages_per_s": round(pages / wall, 2) if wall else None,
               "mean_doc_s": round(wall / done, 4) if done else None,
               "peak_tree_rss_mb": round(peak_tree, 1),
               "worker_rss_mb": round(rss, 1), "worker_hwm_mb": round(hwm, 1),
               "recycled": recycled, "remaining": remaining,
               "failed": failed_outputs}
    print("SUMMARY " + json.dumps(summary), file=sys.stderr)
    if recycled:
        return 3
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
