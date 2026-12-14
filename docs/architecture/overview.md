# Architecture overview

WebPrint is a thin rendering service around a patched WebKitGTK 6.0 print path.
Application code is Python; the only C++ lives in the WebKit fork.

## Components

```
                         ┌──────────────────────────────┐
  HTTP / CLI             │ api/webprint_render.py        │
  caller ───────────────►│  argument parsing, one-shot   │
                         └──────────────┬───────────────┘
                                        │
                         ┌──────────────▼───────────────┐
                         │ pyzwebkitgtk/engine.py        │
                         │  SecurityPolicy               │
                         │  webprint:// bundle scheme    │
                         │  WebKitSession (reused view)  │
                         │  WebKitEngine (one-shot)      │
                         └──────────────┬───────────────┘
                                        │ GTK print API
                         ┌──────────────▼───────────────┐
                         │ WebKitGTK 6.0 (fork, 2.54.1)  │
                         │  PrintContext                │
                         │   @page / margin boxes        │
                         │   named pages, string-set     │
                         │   element(), footnotes        │
                         │  WebPrintOperationGtk paint   │
                         └──────────────┬───────────────┘
                                        │ PDF bytes
            ┌───────────────────────────┼───────────────────────────┐
            │                           │                           │
 ┌──────────▼─────────┐      ┌──────────▼─────────┐      ┌──────────▼─────────┐
 │ runtime/worker.py  │      │ pdf/overlay.py     │      │ pdf/postprocess.py │
 │ warm process pool  │      │ styled HTML bands  │      │ metadata, outline, │
 │ recycling, timeouts│      │ merged into margin │      │ PDF/A via gs       │
 └──────────┬─────────┘      └──────────┬─────────┘      └──────────┬─────────┘
            │                           │                           │
            └───────────────────────────┴───────────────┬───────────┘
                                                        │
                                             ┌──────────▼─────────┐
                                             │ pdf/validate.py    │
                                             │ veraPDF gate       │
                                             └────────────────────┘
```

## Rendering flow

1. **Intake** — `WebKitEngine.render()` (or the worker) creates a
   `WebKitSession`, applies `SecurityPolicy` (JavaScript off by default), and
   serves the document from a `webprint://` bundle. The scheme is
   traversal/symlink-safe, size-capped and navigation-locked.
2. **Page setup** — page size, orientation and margins come from `@page`
   (`parse_page_css`) or explicit arguments. The engine also normalises
   fixed-height multi-column rules so content can fragment across pages.
3. **Print** — WebKit lays out the document for the page box and prints with
   Skia/PDF. The fork resolves margin boxes, running strings/elements,
   `target-counter()` maps and footnotes in `PrintContext`, and
   `WebPrintOperationGtk` paints them in page-device coordinates.
4. **Post-processing** — optional outline generation, metadata, PDF/A-2b/3b
   conversion (Ghostscript) and validation (veraPDF). The overlay module can
   render arbitrary HTML/CSS header/footer bands and merge them into the page
   margins.
5. **Worker mode** — `runtime/worker.py` keeps a warm view, renders jobs from a
   JSON list, recycles on page/memory thresholds, and applies overlays and
   post-processing in-process.

## Trust boundaries

- Untrusted HTML runs with JavaScript disabled by default and no file/net
  privileges beyond the bundle.
- WebKit cannot block network egress from Python, so the **no-network
  guarantee** holds only under `scripts/webprint6-sandbox.sh` (bwrap
  `--unshare-net`) or a `--network=none` container.
- The print timeout aborts the load/print itself and discards partial output,
  rather than merely stopping the wait.

## Paged-media implementation split

| Concern | Location |
|---|---|
| `@page` parsing, CSSOM, cascade, named pages | WebCore CSS / `PrintContext` |
| Margin-box geometry, running content, footnotes | `Source/WebCore/page/PrintContext` |
| Painting into page margins | `Source/WebKit/WebProcess/WebPage/gtk/WebPrintOperationGtk` |
| Two-pass `target-counter()` orchestration | `pyzwebkitgtk/target_counter.py` |

The runtime gate is the `WebPrintPagedMedia` setting; default WebKit behaviour
is unchanged when it is off.

## Related documents

- `webprint_status.md` — current state, limitations, remaining work.
- `docs/upstream-proposal.md` — proposed upstream split and open questions.
- `zipreport/zwebkitgtk` (`zwebkitgtk/UPSTREAM.md`) — library fork: pin, patches, build/release; `engine/webkit.lock` pins the release here.
- `zipreport/pyzwebkitgtk` — Python bindings project wrapping ZWebKitGTK.
- `docs/adr/0001-licensing.md`, `docs/licensing-signoff.md` — licensing.
