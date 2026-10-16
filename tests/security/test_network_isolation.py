#!/usr/bin/env python3
"""Network egress is blocked by the process sandbox, not by WebKit.

Renders a document that references a local HTTP server. Unsandboxed, the
resource is fetched; under scripts/webprint-sandbox.sh (bwrap --unshare-net) it
is not. Does not need a display: it shells out to the wrappers.
"""
import http.server
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
HITS = []


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        HITS.append(self.path)
        body = b"<html><body>REMOTE</body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def run(wrapper, fixture, out):
    return subprocess.run([wrapper, "render", fixture, "-o", out],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          cwd=ROOT, timeout=120).returncode


def main():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", free_port()), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    work = tempfile.mkdtemp(prefix="wpnet_")
    fixture = os.path.join(work, "net.html")
    with open(fixture, "w") as f:
        f.write(f"<html><body>NET<img src='http://127.0.0.1:{port}/pixel.png'></body></html>")

    results = []

    def check(name, ok, detail=""):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))

    HITS.clear()
    run(os.path.join(ROOT, "scripts", "webprint.sh"), fixture, os.path.join(work, "a.pdf"))
    check("unsandboxed render reaches the network", len(HITS) >= 1, f"hits={HITS}")

    HITS.clear()
    run(os.path.join(ROOT, "scripts", "webprint-sandbox.sh"), fixture, os.path.join(work, "b.pdf"))
    check("sandboxed render has no network", len(HITS) == 0, f"hits={HITS}")

    srv.shutdown()
    passed = sum(results)
    print(f"\n{passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
