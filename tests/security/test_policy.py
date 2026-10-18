#!/usr/bin/env python3
"""Security policy tests for untrusted HTML.

Asserts the engine policy structurally: JS is off by default, the bundle scheme
is traversal- and symlink-safe, oversized documents are rejected, navigation is
locked, and a timeout aborts the render without leaving a partial PDF. Also
documents (rather than hides) that WebKitGTK does not block subresource egress
internally — that is the sandbox's job (see test_network_isolation.py).
"""
import http.server
import os
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import Checker, gtk_init, pdf_text, write  # noqa: E402

HITS = []


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        HITS.append(self.path)
        if "never" in self.path:
            time.sleep(30)
        body = b"REMOTE"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    Gtk = gtk_init()
    from webkit_engine import RenderError, SecurityPolicy, WebKitSession

    work = tempfile.mkdtemp(prefix="wp_policy_")
    bundle = os.path.join(work, "bundle")
    os.makedirs(bundle, exist_ok=True)
    secret = write(os.path.join(work, "secret.txt"), "TOPSECRET_OUTSIDE_BUNDLE")
    c = Checker("security_policy")

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    # 1. JavaScript off by default.
    js = write(os.path.join(bundle, "js.html"),
               "<body>BASETEXT<script>document.body.innerHTML='JSMARKER'</script></body>")
    s = WebKitSession(policy=SecurityPolicy(js=False), bundle_root=bundle)
    s.render(js, os.path.join(work, "js.pdf"))
    t = pdf_text(os.path.join(work, "js.pdf"))
    c.check("JS off by default", "JSMARKER" not in t and "BASETEXT" in t)
    s.close()

    # 1b. JS runs only when explicitly enabled.
    s = WebKitSession(policy=SecurityPolicy(js=True), bundle_root=bundle)
    s.render(js, os.path.join(work, "js2.pdf"))
    c.check("JS runs when enabled",
            "JSMARKER" in pdf_text(os.path.join(work, "js2.pdf")))
    s.close()

    # 2. Symlink escape is refused by the scheme handler (realpath guard).
    os.symlink(secret, os.path.join(bundle, "link.txt"))
    # A render-blocking subresource (stylesheet) so the request is guaranteed to
    # reach the scheme handler before load-finished.
    h = write(os.path.join(bundle, "sym.html"),
              "<body>SYM<link rel='stylesheet' href='webprint://local/link.txt'></body>")
    s = WebKitSession(policy=SecurityPolicy(), bundle_root=bundle)
    res = s.render(h, os.path.join(work, "sym.pdf"))
    c.check("symlink escape blocked", res.blocked_assets > 0,
            f"blocked={res.blocked_assets}")
    s.close()

    # 3. Percent-encoded traversal is refused.
    h = write(os.path.join(bundle, "enc.html"),
              "<body>ENC<link rel='stylesheet' "
              "href='webprint://local/%2e%2e%2fsecret.txt'></body>")
    s = WebKitSession(policy=SecurityPolicy(), bundle_root=bundle)
    res = s.render(h, os.path.join(work, "enc.pdf"))
    c.check("encoded traversal blocked", res.blocked_assets > 0,
            f"blocked={res.blocked_assets}")
    s.close()

    # 4. Oversized document rejected before load.
    big = write(os.path.join(bundle, "big.html"), "<body>" + "x" * 5000 + "</body>")
    s = WebKitSession(policy=SecurityPolicy(max_doc_bytes=1024, max_asset_bytes=1024),
                      bundle_root=bundle)
    try:
        s.render(big, os.path.join(work, "big.pdf"))
        c.check("oversized document rejected", False, "no error raised")
    except RenderError as e:
        c.check("oversized document rejected", "exceeds size limit" in str(e), str(e)[:60])
    s.close()

    # 5. Navigation locked: a meta refresh to the server is ignored.
    HITS.clear()
    nav = write(os.path.join(bundle, "nav.html"),
                f"<head><meta http-equiv='refresh' content='0;url=http://127.0.0.1:{port}/nav'>"
                "</head><body>NAV</body>")
    s = WebKitSession(policy=SecurityPolicy(), bundle_root=bundle)
    s.render(nav, os.path.join(work, "nav.pdf"))
    c.check("navigation locked", len(HITS) == 0, f"hits={HITS}")
    s.close()

    # 6. Timeout aborts and leaves no partial output.
    slow = write(os.path.join(bundle, "slow.html"),
                 f"<body>SLOW<img src='http://127.0.0.1:{port}/never'></body>")
    outp = os.path.join(work, "slow.pdf")
    s = WebKitSession(policy=SecurityPolicy(), bundle_root=bundle)
    try:
        # Server sleeps so the load never finishes within the timeout.
        s.render(slow, outp, timeout=2)
        err = ""
    except RenderError as e:
        err = str(e)
    c.check("timeout aborts", "timeout" in err, err[:60])
    c.check("timeout leaves no partial PDF", not os.path.exists(outp))
    s.close()

    # 7. Page-count budget.
    many = write(os.path.join(bundle, "many.html"),
                 "<body>" + "".join(f"<p>paragraph {i}</p>" for i in range(400)) + "</body>")
    s = WebKitSession(policy=SecurityPolicy(max_pages=1), bundle_root=bundle)
    try:
        s.render(many, os.path.join(work, "many.pdf"))
        ok = False
    except RenderError as e:
        ok = "page limit" in str(e)
    c.check("page-count budget enforced", ok)
    s.close()

    # 8. Aggregate asset budget (several render-blocking stylesheets).
    for i in range(3):
        write(os.path.join(bundle, f"a{i}.css"), "x" * 50000)
    budget = write(os.path.join(bundle, "budget.html"),
                   "<head>" + "".join(
                       f"<link rel='stylesheet' href='webprint://local/a{i}.css'>"
                       for i in range(3)) + "</head><body>B</body>")
    s = WebKitSession(policy=SecurityPolicy(max_total_bytes=100 * 1024), bundle_root=bundle)
    try:
        s.render(budget, os.path.join(work, "budget.pdf"))
        ok = False
    except RenderError as e:
        ok = "budget" in str(e)
    c.check("aggregate asset budget enforced", ok)
    s.close()

    srv.shutdown()
    return c.done()


if __name__ == "__main__":
    sys.exit(main())
