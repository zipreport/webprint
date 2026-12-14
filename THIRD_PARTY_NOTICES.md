# Third-party notices

WebPrint is distributed under the **GNU Lesser General Public License, version
2.1 or later** (see `LICENSE`), matching WebKitGTK. It builds on and links
against the components below. This file is an inventory; it is not legal advice.

## Linked / bundled

| component | where | license | notes |
|---|---|---|---|
| WebKitGTK (fork of WebKit) | `zwebkitgtk` fork (`zipreport/zwebkitgtk`), `libwebkitgtk-6.0.so` | **LGPL-2.1-or-later** (WebCore, JavaScriptCore) and **BSD-2-Clause** (WebKit/GTK API layer, parts of WTF) | **Modified** by this project (see the fork repo `zipreport/zwebkitgtk`). Linked dynamically. |
| Paged.js | `pyzwebkitgtk` (`src/pyzwebkitgtk/vendor/paged.polyfill.js`) | MIT | vendored, pinned by sha256 in the engine. |
| pypdf | `pdf/` | BSD-3-Clause | Python dependency. |
| reportlab | `pdf/` | BSD-3-Clause | Python dependency. |

## Invoked as separate programs (not linked)

These are called as external processes (argv, no shell), so they are not
combined works with this project. Their licenses apply to them; a distributed
image must carry their license texts and a pointer to their source.

| component | where used | license |
|---|---|---|
| Ghostscript (`gs`) | `pdf/postprocess.py` (PDF/A) | **AGPL-3.0** (or a commercial license) |
| veraPDF (`java -jar`) | `pdf/validate.py` | GPL-3.0 / MPL-2.0 |
| Java runtime | via veraPDF | GPL-2.0 with Classpath Exception |
| poppler (`pdfinfo`, `pdftotext`) | engine, `pdf/outline.py` | GPL-2.0 |
| DejaVu / Noto / URW fonts | rendering | permissive (Bitstream Vera / OFL-1.1 / AFPL) |

## WebKit / WebKitGTK license texts

- LGPL-2.1: `LICENSE` (this repository) and upstream
  https://www.gnu.org/licenses/old-licenses/lgpl-2.1.txt
- BSD-2-Clause and per-file notices: see the WebKit source headers
  (https://github.com/WebKit/WebKit, `Source/WebCore`, `Source/WebKit`).

## Status

This repository is currently **private and for development**. Before any public
release or distribution (including a Docker image), ship the license texts
above, confirm dynamic linking of the LGPL library, and provide/point to the
corresponding source for the LGPL/AGPL/GPL components. See
`docs/adr/0001-licensing.md`.
