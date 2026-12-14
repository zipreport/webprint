# ADR-0001: Licensing

- Status: Accepted (source release: notices/licenses included; project-owner sign-off recorded 2026-12-14; revisit before binary/image release)
- Context: WebPrint is a WebKitGTK fork plus a server-side HTML→PDF engine.

## Decision

1. **Project license: LGPL-2.1-or-later.** Chosen to match WebKitGTK (WebCore and
   JavaScriptCore are LGPL-2.1; the WebKit/GTK API layer is BSD-2-Clause) and to
   stay compatible with it. The engine/worker/app code is licensed the same.
2. **The zwebkitgtk fork is LGPL-2.1-or-later**, with upstream BSD-2-Clause
   notices preserved. The fork is published (source available) and the LGPL
   library is linked **dynamically** (`libwebkitgtk-6.0.so`), satisfying the
   LGPL relinkability requirement.
3. **Copyleft tools are invoked as separate programs**, not linked or embedded:
   Ghostscript (AGPL-3.0) for PDF/A, veraPDF (GPL-3.0/MPL-2.0), poppler
   (GPL-2.0), and a Java runtime. Shelling out to a separate executable is not a
   combined work, so these do not relicense WebPrint. A distributed image must
   still carry their license texts and a pointer to their source.
4. **Permissively licensed dependencies** (Paged.js MIT; pypdf/reportlab BSD;
   DejaVu/Noto/URW fonts) require only attribution.

## Consequences

- Public distribution (release or Docker image) must include `LICENSE` and
  `THIRD_PARTY_NOTICES.md`, and the source offer for the LGPL/AGPL/GPL parts
  (the fork repo covers our LGPL modifications; upstream covers the tools).
- Use **LGPL-2.1-or-later** (not -only) to keep the option of linking GPLv3-only
  code later.
- If Ghostscript is ever linked in-process instead of executed separately, this
  decision must be revisited (AGPL would then reach WebPrint).

## Current status

The source release includes `LICENSE`, `THIRD_PARTY_NOTICES.md` and the full
third-party notices packet in `licenses/`. Project-owner sign-off is recorded in
`docs/licensing-signoff.md` (2026-12-14); external counsel review is recommended
if required for your jurisdiction, and the distribution guidance in
`THIRD_PARTY_NOTICES.md` still applies before publishing a binary/image release.
