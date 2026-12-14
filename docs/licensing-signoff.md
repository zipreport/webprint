# Licensing sign-off checklist

Companion to `docs/adr/0001-licensing.md` and `THIRD_PARTY_NOTICES.md`.
Project license: **LGPL-2.1-or-later**. Complete this before the first public
release; record the reviewer and date.

## Components

| Component | License | Use | Obligation |
|---|---|---|---|
| WebPrint engine/worker/app | LGPL-2.1-or-later | our code | source + notice |
| WebKitGTK fork (`libwebkitgtk-6.0`) | LGPL-2.1 (WebCore/JSC), BSD-2 (API) | dynamically linked | source offer + notices, relinkable |
| WebKitGTK upstream | same as above | base | notices |
| Paged.js | MIT | vendored JS (`pyzwebkitgtk/src/pyzwebkitgtk/vendor`) | attribution |
| pypdf | BSD-3-Clause | PDF post-process | attribution |
| reportlab | BSD-3-Clause | PDF generation helpers | attribution |
| Ghostscript | AGPL-3.0 | separate process (`gs`) | license text + source offer |
| veraPDF | GPL-3.0 / MPL-2.0 | separate process/JAR | license text + source offer |
| poppler (`pdftotext`/`pdfinfo`) | GPL-2.0 | separate process | license text + source offer |
| Java runtime | GPL-2.0 + CE | separate process (veraPDF) | license text |
| Fonts (DejaVu/Noto/URW) | permissive | rendering | attribution |

## Checklist

- [x] `LICENSE` present and matches the project license (verified 2026-10-31).
- [x] `THIRD_PARTY_NOTICES.md` lists every component above with its license
      (verified 2026-10-31).
- [ ] Released artifacts include the notices and license texts for
      Ghostscript/veraPDF/poppler/Java (separate processes).
- [ ] Source offer/pointer for the LGPL fork and the GPL/AGPL tools is reachable
      from the release.
- [ ] The fork is distributed as source (patches are not sufficient for the
      LGPL library) or the exact corresponding source is offered.
- [x] The library is dynamically linked (LGPL relinkability) — `pyzwebkitgtk/src/pyzwebkitgtk/engine.py`
      loads WebKit 6.0 through GObject introspection (`libwebkitgtk-6.0.so`); no static
      link (verified 2026-10-31).
- [x] No AGPL/GPL tool is linked in-process or bundled into WebPrint binaries —
      Ghostscript, veraPDF and poppler are invoked as separate processes via
      `subprocess` (verified 2026-10-31).
- [x] Vendored Paged.js hash pin matches `PAGED_JS_SHA256`
      (`f59f3618…5269f`, verified 2026-10-31).
- [ ] Human legal review completed.

Reviewer: __________________  Date: __________
