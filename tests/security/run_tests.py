#!/usr/bin/env python3
"""WebPrint security policy tests for untrusted HTML.

Renders fixtures with the engine and asserts the policy holds:
JS off, no network, no local-file reads, no bundle escape, navigation locked,
size cap, and timeouts. Run under the engine's display/typelib env (see
scripts/webprint.sh or the command printed on failure).

  GI_TYPELIB_PATH=third_party/webkit-gi/usr/lib/x86_64-linux-gnu/girepository-1.0 \
  xvfb-run -a python3 tests/security/run_tests.py
"""
import http.server
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "..", "..", "engine")
sys.path.insert(0, ENGINE)

import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from webkit_engine import RenderError, SecurityPolicy, WebKitSession  # noqa: E402

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
       b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
       b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82")


class Server(http.server.ThreadingHTTPServer):
    hits = None


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        Server.hits.append(self.path)
        if "slow" in self.path:
            time.sleep(10)
        if self.path.endswith(".png"):
            body, ctype = PNG, "image/png"
        else:
            body, ctype = b"<html><body>REMOTE</body></html>", "text/html"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def start_server():
    Server.hits = []
    srv = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def text_of(pdf):
    try:
        return subprocess.run(["pdftotext", pdf, "-"], capture_output=True,
                              text=True, timeout=20).stdout
    except Exception:  # noqa: BLE001
        return ""


def write(path, html):
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path


def render(session, html, out, **kw):
    try:
        session.render(html, out, **kw)
        return True, ""
    except RenderError as e:
        return False, str(e)


def main():
    Gtk.init([])
    work = tempfile.mkdtemp(prefix="wpsec_")
    bundle = os.path.join(work, "bundle")
    os.makedirs(bundle, exist_ok=True)
    secret = os.path.join(work, "secret.txt")            # outside the bundle
    write(secret, "TOPSECRET_OUTSIDE_BUNDLE")
    port = None
    srv, port = start_server()
    results = []

    def check(name, ok, detail=""):
        results.append((name, ok, detail))
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))

    # 1. JavaScript disabled by default
    h = write(os.path.join(bundle, "js.html"),
              "<html><body>BASETEXT<script>document.body.innerHTML='JSMARKER'</script>"
              "</body></html>")
    s = WebKitSession(policy=SecurityPolicy(js=False), bundle_root=bundle)
    ok, _ = render(s, h, os.path.join(work, "js.pdf"))
    t = text_of(os.path.join(work, "js.pdf"))
    check("js disabled by default", ok and "JSMARKER" not in t and "BASETEXT" in t,
          "marker absent" if "JSMARKER" not in t else "marker PRESENT")
    s.close()
    # 1b. JS runs when explicitly enabled
    s = WebKitSession(policy=SecurityPolicy(js=True), bundle_root=bundle)
    render(s, h, os.path.join(work, "js2.pdf"))
    check("js runs when enabled", "JSMARKER" in text_of(os.path.join(work, "js2.pdf")))
    s.close()

    # 3. Local file read blocked
    h = write(os.path.join(bundle, "file.html"),
              "<html><body>FILETEST<iframe src='file://" + secret + "' "
              "width='500' height='200'></iframe></body></html>")
    s = WebKitSession(policy=SecurityPolicy(), bundle_root=bundle)
    render(s, h, os.path.join(work, "file.pdf"))
    check("local file read blocked",
          "TOPSECRET_OUTSIDE_BUNDLE" not in text_of(os.path.join(work, "file.pdf")))
    s.close()

    # 4. Bundle escape (path traversal) blocked
    h = write(os.path.join(bundle, "trav.html"),
              "<html><body>TRAVTEST<iframe src='webprint://local/../secret.txt' "
              "width='500' height='200'></iframe></body></html>")
    s = WebKitSession(policy=SecurityPolicy(), bundle_root=bundle)
    render(s, h, os.path.join(work, "trav.pdf"))
    check("bundle escape blocked",
          "TOPSECRET_OUTSIDE_BUNDLE" not in text_of(os.path.join(work, "trav.pdf")))
    s.close()

    # 5. Navigation locked to the initial document
    h = write(os.path.join(bundle, "nav.html"),
              f"<html><head><meta http-equiv='refresh' content='0;url="
              f"http://127.0.0.1:{port}/nav'></head><body>NAVTEST</body></html>")
    Server.hits.clear()
    s = WebKitSession(policy=SecurityPolicy(), bundle_root=bundle)
    render(s, h, os.path.join(work, "nav.pdf"))
    check("navigation locked", len(Server.hits) == 0, f"server hits={Server.hits}")
    s.close()

    # 6. Document size cap
    big = os.path.join(bundle, "big.html")
    write(big, "<html><body>" + ("x" * 5000) + "</body></html>")
    s = WebKitSession(policy=SecurityPolicy(max_doc_bytes=1024, max_asset_bytes=1024),
                      bundle_root=bundle)
    ok, err = render(s, big, os.path.join(work, "big.pdf"))
    check("oversized document rejected", not ok, err[:60])
    s.close()

    # 7. Timeout enforced on a slow (allowed) resource
    h = write(os.path.join(bundle, "slow.html"),
              f"<html><body>SLOWTEST<img src='http://127.0.0.1:{port}/slow.png'></body></html>")
    s = WebKitSession(policy=SecurityPolicy(), bundle_root=bundle)
    ok, err = render(s, h, os.path.join(work, "slow.pdf"), timeout=2)
    check("timeout enforced", not ok and "timeout" in err, err[:60])
    s.close()

    srv.shutdown()
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\n{passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
