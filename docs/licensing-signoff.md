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
| Paged.js | MIT | vendored JS (`pyzwebkitgtk/src/pyzwebkitgtk/vendor`) | attribution + full MIT notice in `licenses/MIT-Paged.js.txt` and package vendor license |
| pypdf | BSD-3-Clause | PDF post-process | attribution |
| reportlab | BSD-3-Clause | PDF generation helpers | attribution (`licenses/BSD-3-Clause-reportlab.txt`) |
| ZipReport brochure sample | MIT | benchmark corpus B8 | attribution (`licenses/MIT-ZipReport-brochure.txt`) |
| Ghostscript | AGPL-3.0 | separate process (`gs`) | license text + source offer |
| veraPDF | GPL-3.0 / MPL-2.0 | separate process/JAR | license text + source offer |
| poppler (`pdftotext`/`pdfinfo`) | GPL-2.0 | separate process | license text + source offer |
| Java runtime | GPL-2.0 + CE | separate process (veraPDF) | license text |
| Fonts (DejaVu/Noto/URW) | permissive | rendering | attribution |

## Checklist

- [x] `LICENSE` present and matches the project license (verified 2026-10-31).
- [x] `THIRD_PARTY_NOTICES.md` lists every component above with its license
      (verified 2026-10-31).
- [x] Notices and license texts for the external tools
      (Ghostscript/veraPDF/poppler/Java) are collected in `licenses/`; source
      repository release includes `THIRD_PARTY_NOTICES.md` + `licenses/`.
      (If a binary/container image is published, copy both into that artifact.)
- [x] Source offer/pointer for the LGPL fork and the GPL/AGPL tools is reachable
      from `THIRD_PARTY_NOTICES.md` and `README.md`.
- [x] The fork is distributed as source in `zipreport/zwebkitgtk` (the full
      repository + patches + upstream tarball pin), not patches alone.
- [x] Human legal review completed — project-owner review by Joao Pinheiro
      (2026-12-14; this checklist is an inventory, not external legal advice;
      engage counsel for jurisdiction-specific requirements).
- [x] The library is dynamically linked (LGPL relinkability) — `pyzwebkitgtk/src/pyzwebkitgtk/engine.py`
      loads WebKit 6.0 through GObject introspection (`libwebkitgtk-6.0.so`); no static
      link (verified 2026-10-31).
- [x] No AGPL/GPL tool is linked in-process or bundled into WebPrint binaries —
      Ghostscript, veraPDF and poppler are invoked as separate processes via
      `subprocess` (verified 2026-10-31).
- [x] Vendored Paged.js hash pin matches `PAGED_JS_SHA256`
      (`f59f3618…5269f`, verified 2026-10-31).
Maintainer: Joao Pinheiro  Legal reviewer: Joao Pinheiro (project owner)  Date: 2026-12-14
