# Third-party notices

WebPrint is distributed under the **GNU Lesser General Public License, version
2.1 or later** (see `LICENSE`), matching WebKitGTK. It builds on and links
against the components below. Full license texts are collected in
[`licenses/`](licenses/). This file is an inventory, not legal advice.

## Linked / bundled

| Component | Where | License | License text / notes |
|---|---|---|---|
| WebKitGTK / ZWebKitGTK (fork of WebKit) | `zipreport/zwebkitgtk`, `libwebkitgtk-6.0.so` | **LGPL-2.1-or-later** (WebCore, JavaScriptCore) and **BSD-2-Clause** (WebKit/GTK API layer, parts of WTF) | dynamically linked; modified fork source: `zipreport/zwebkitgtk`; texts: `licenses/LGPL-2.1.txt` and root `LICENSE` of the fork |
| Paged.js v0.4.3 | `pyzwebkitgtk` (`src/pyzwebkitgtk/vendor/paged.polyfill.js`) | MIT, Copyright (c) 2018 Adam Hyde | `licenses/MIT-Paged.js.txt`; full notice also shipped in the package `vendor/` |
| pypdf | `pdf/` | BSD-3-Clause | `licenses/BSD-3-Clause-pypdf.txt` |
| reportlab | `pdf/` | BSD-3-Clause | `licenses/BSD-3-Clause-reportlab.txt` |
| ZipReport product brochure example | `benchmark/corpus/zipreport_product_brochure/` (benchmark corpus B8) | MIT, Copyright © 2020–2026 João Pinheiro | `licenses/MIT-ZipReport-brochure.txt`; sample adapted into the benchmark corpus |

## Invoked as separate programs (not linked or bundled)

These are called as external processes (argv, no shell), so they are not
combined works with this project. Their licenses apply to them; a distributed
image or binary bundle must carry their license texts and a pointer to their
corresponding source.

| Component | Where used | License | License text / notes |
|---|---|---|---|
| Ghostscript (`gs`) | `pdf/postprocess.py` (PDF/A) | **AGPL-3.0** (or commercial) | `licenses/AGPL-3.0.txt`; source: upstream Ghostscript |
| veraPDF (`java -jar`) | `pdf/validate.py` | GPL-3.0 / MPL-2.0 | `licenses/GPL-3.0.txt`, `licenses/MPL-2.0.txt`; source: upstream veraPDF |
| Java runtime | via veraPDF | GPL-2.0 with Classpath Exception | `licenses/Java-openjdk-copyright.txt`, `licenses/GPL-2.0.txt`; source: OpenJDK |
| poppler (`pdfinfo`, `pdftotext`) | engine, `pdf/outline.py` | GPL-2.0 | `licenses/GPL-2.0.txt`; source: upstream poppler |
| DejaVu / Noto / URW fonts | rendering | permissive (Bitstream Vera / OFL-1.1 / AFPL) | `licenses/fonts-DejaVu-copyright.txt` and distribution package notices |

## WebKit / WebKitGTK license texts

- LGPL-2.1: `licenses/LGPL-2.1.txt` (and the fork's root `LICENSE`)
- BSD-2-Clause and per-file notices: see the WebKit source headers and
  `zipreport/zwebkitgtk` (`LICENSE-BSD-2-Clause`, `Source/WebCore/LICENSE-APPLE`,
  `Source/ThirdParty/*`).

## Source availability

- WebPrint application code: this repository.
- ZWebKitGTK fork (LGPL-2.1/BSD-2): the `zipreport/zwebkitgtk` repository at the
  corresponding release tag plus the upstream WebKitGTK tarball pinned in
  `zwebkitgtk/PIN`/`SHA256SUMS`.
- Python bindings: `zipreport/pyzwebkitgtk` (LGPL-2.1-or-later; wheel includes
  `LICENSE` and the Paged.js notice).
- Ghostscript, veraPDF, OpenJDK, poppler: their upstream releases/distribution
  packages; ship their license texts and source pointers with any redistributed
  container/binary.

## Distribution status

For **source** distribution, the notices and license texts above are included in
this repository (`THIRD_PARTY_NOTICES.md` + `licenses/`). Before publishing a
binary bundle or container image, include this file and `licenses/` in the
image/release and ensure the source offer/pointers for the LGPL fork and the
GPL/AGPL/MPL tools are reachable. Release packaging steps and human legal
sign-off are tracked in `docs/licensing-signoff.md`.
