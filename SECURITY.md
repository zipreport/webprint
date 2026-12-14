# Security policy

WebPrint renders untrusted HTML/CSS to PDF using the ZWebKitGTK library fork.
Its security model combines the engine's resource policy, WebKitGTK hardening,
and process isolation for untrusted documents.

## Supported versions

Use the current `master` / release pinned in `engine/webkit.lock`
(`zwebkitgtk-2.54.5-r2`, `pyzwebkitgtk` 0.1.0) and the full integration test
suite. Older 2.54.1/2.52.6 forks and superseded bindings are unsupported.

## Reporting a vulnerability

Do **not** open a public issue for an unpatched vulnerability. Use GitHub's
private vulnerability reporting (Security → Advisories) for
`zipreport/webprint` (or the relevant sibling repository), or contact the
maintainers privately. Include the affected component/version, reproducer,
impact, and whether the issue reproduces with upstream WebKitGTK.

If the issue is in unmodified upstream WebKit, also report it through the
upstream WebKit security process. Response is best-effort; there is no
bounty or SLA.

## Consumer hardening

- Keep JavaScript disabled for untrusted documents (the default
  `SecurityPolicy`), and avoid plugins/media/storage/file access.
- Serve documents/assets from a confined bundle root with size, page-count and
  aggregate-byte limits (the engine enforces these).
- Run untrusted rendering under a network-isolated sandbox (`bwrap
  --unshare-net`; see `scripts/webprint6-sandbox.sh`).
- Treat PDF post-processing/external tools (`gs`, `java -jar`, `pdftotext`,
  `pdfinfo`) as separate attack surface; sandbox them and keep packages updated.
- Pin exact release versions/digests and verify the ZWebKitGTK manifest.
- See `zipreport/zwebkitgtk` `SECURITY.md` for fork-specific notes (including
  the internal measure-only marker and helper/bundle matching).
