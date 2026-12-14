# WebPrint

Server-side HTML/CSS → PDF engine for large-scale document generation
(invoices, statements, reports). WebPrint renders with a **WebKitGTK 6.0**
headless session and extends WebKit's print path with native CSS Paged Media,
so documents do not need a JavaScript pagination polyfill.

## Repository layout

| Path | Contents |
|---|---|
| `engine/` | Compatibility shims (`webkit_engine`, `target_counter`), `webkit.lock` and strategy notes; bindings live in `zipreport/pyzwebkitgtk` |
| `api/` | `webprint_render.py` command-line interface |
| `runtime/` | Warm worker (reused view, recycling, overlays, post-processing) |
| `pdf/` | Outline, metadata/PDF-A post-processing, validation, styled overlay merge |
| `scripts/` | Build/test/render entry points and the sandbox wrapper |
| `tests/` | Render, differential, runtime, security and PDF test modules |
| `benchmark/` | Deterministic corpus, competitor harness and results |
| `zipreport/zwebkitgtk` | ZWebKitGTK library fork: source history, 69-patch series, build/release tooling |
| `zipreport/pyzwebkitgtk` | Python bindings project: headless print engine, warm sessions, `target-counter()`, runtime staging |
| `docs/` | Architecture notes, upstream proposal, licensing checklist, ADRs |

Start with [`docs/architecture/overview.md`](docs/architecture/overview.md) for
the component map, [`webprint_status.md`](webprint_status.md) for the current
state, [`SUPPORT.md`](SUPPORT.md) for support and
[`CONTRIBUTING.md`](CONTRIBUTING.md)/[`SECURITY.md`](SECURITY.md) for
contribution and vulnerability reporting.

## Quick start

The engine links the from-source WebKitGTK build and runs inside its Docker
image:

```bash
# Clone/inspect the two sibling projects (expected at ../zwebkitgtk and
# ../pyzwebkitgtk; scripts also accept ZWEBKITGTK_DIR / PYZWEBKITGTK_DIR)
git clone git@github.com:zipreport/zwebkitgtk.git ../zwebkitgtk
git clone git@github.com:zipreport/pyzwebkitgtk.git ../pyzwebkitgtk
# Build the pinned ZWebKitGTK library fork image (engine/webkit.lock pins the release)
(cd ../zwebkitgtk/zwebkitgtk && GTK4=ON ./build.sh)

# Render HTML -> PDF
./scripts/webprint6.sh render page.html -o out.pdf

# Styled header/footer bands
./scripts/webprint-overlay.sh page.html out.pdf header.html footer.html

# Metadata, outline, PDF/A-2b, then validate
./scripts/webprint-pdf.sh apply in.pdf -o out.pdf --source-html page.html \
  --outline auto --pdfa 2b
./scripts/webprint-validate.sh out.pdf --flavour 2b

# Untrusted content: render with no network
./scripts/webprint6-sandbox.sh render page.html -o out.pdf

# Full test suite (container + xvfb)
./scripts/webprint-test.sh
```

## Supported paged-media features

- `@page` margin boxes (all 16), `counter(page)`/`counter(pages)`,
  `:first`/`:left`/`:right`/`:nth()`/`:blank`, named pages, arbitrary page sizes.
- `string-set` / `string()` running content with `first`/`start`/`last`.
- `content: element(name)` running elements (render-subtree paint; wide content
  is scaled to fit).
- **Approximate footnotes (horizontal single-column)** — `float: footnote`
  with `::footnote-call` and `::footnote-marker`, a shared line model for
  reservation and paint, and truncation to the reserved band. Unsupported
  shapes use the bottom-margin fallback: vertical/flipped writing, RTL call
  anchoring, tiled pages, multi-column, block-level notes, author `left`/`right`
  insets, rich note content (images/bold runs), overflow/continuation, and
  clip-window line cuts.
- Vertical writing modes for pagination, margin boxes and the vertical footnote
  margin band.

Known limitations are tracked in [`webprint_status.md`](webprint_status.md) and
[`docs/upstream-proposal.md`](docs/upstream-proposal.md).

## License

LGPL-2.1-or-later. See `LICENSE`, `THIRD_PARTY_NOTICES.md`, `licenses/`,
`docs/adr/0001-licensing.md` and `docs/licensing-signoff.md`. ZWebKitGTK
(LGPL-2.1-or-later / BSD-2-Clause) is linked dynamically; Ghostscript, veraPDF,
poppler and Java are invoked as separate processes. Include the notices and
license texts with any redistributed binary/image and keep the corresponding
source offer reachable. Public binary/image distribution requires the human
legal sign-off recorded in `docs/licensing-signoff.md`.
