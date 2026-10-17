#!/usr/bin/env python3
"""Network egress must be blocked by a process sandbox, not by WebKit.

Unsandboxed, the engine fetches a referenced resource (WebKitGTK cannot block
egress internally). Under `bwrap --unshare-net` the same render must complete
successfully (exit 0) yet make no request.
"""
import http.server
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import gtk_init  # noqa: E402

HITS = []


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        HITS.append(self.path)
        body = b"x"
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def _child(fixture, out):
    gtk_init()
    from webkit_engine import WebKitEngine
    try:
        WebKitEngine(timeout=30).render(fixture, out)
        return 0
    except Exception as e:  # noqa: BLE001
        print(f"child render error: {e}", file=sys.stderr)
        return 1


def main():
    if len(sys.argv) > 3 and sys.argv[1] == "--child":
        return _child(sys.argv[2], sys.argv[3])

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    from _common import Checker
    c = Checker("network_isolation")

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    work = tempfile.mkdtemp(prefix="wp_net_")
    fixture = os.path.join(work, "net.html")
    with open(fixture, "w") as f:
        f.write(f"<body>NET<img src='http://127.0.0.1:{port}/pixel.png'></body>")

    def run(prefix):
        p = subprocess.run(prefix + [sys.executable, os.path.abspath(__file__),
                                     "--child", fixture, os.path.join(work, "o.pdf")],
                           env=os.environ, cwd=work, capture_output=True, text=True)
        return p.returncode, (p.stderr or "")

    HITS.clear()
    rc, _ = run([])
    c.check("unsandboxed render reaches the network",
            rc == 0 and len(HITS) >= 1, f"rc={rc} hits={HITS}")

    bwrap = shutil.which("bwrap")
    if not bwrap:
        c.skip("sandboxed render has no network", "bwrap not installed")
    else:
        HITS.clear()
        prefix = [bwrap, "--unshare-net", "--unshare-pid", "--die-with-parent",
                  "--ro-bind", "/", "/", "--dev-bind", "/dev", "/dev",
                  "--proc", "/proc", "--tmpfs", "/dev/shm", "--bind", "/tmp", "/tmp"]
        rc, err = run(prefix)
        if rc != 0 and "namespace" in err and "Operation not permitted" in err:
            c.skip("sandboxed render has no network",
                   "bwrap namespaces not permitted here; enforce via "
                   "docker --network=none / host sandbox")
        else:
            c.check("sandboxed render has no network and still succeeds",
                    rc == 0 and len(HITS) == 0, f"rc={rc} hits={HITS} err={err[-80:]}")

    srv.shutdown()
    return c.done()


if __name__ == "__main__":
    sys.exit(main())
