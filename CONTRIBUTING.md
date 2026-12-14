# Contributing to WebPrint

WebPrint is a server-side HTML/CSS → PDF engine using the ZWebKitGTK library
fork and the `pyzwebkitgtk` Python bindings.

## Licensing of contributions

By contributing, you agree that your contributions are licensed under the
project license, **LGPL-2.1-or-later**, matching `LICENSE`. Keep upstream and
third-party copyright/license notices intact.

## Repositories

| Repo | Purpose |
|---|---|
| `zipreport/webprint` (this repo) | engine application: CLI, warm worker, PDF post-processing, benchmark, tests |
| `zipreport/zwebkitgtk` | patched WebKitGTK 6.0 library fork, build/release tooling, CSS paged-media docs (`PAGED_MEDIA.md`) |
| `zipreport/pyzwebkitgtk` | Python bindings package (`pyzwebkitgtk`) |

Local development expects sibling checkouts `../zwebkitgtk` and `../pyzwebkitgtk`
(or `ZWEBKITGTK_DIR` / `PYZWEBKITGTK_DIR`).

## Development workflow

1. Fork/branch from `master`; keep changes focused and add tests for behaviour
   changes.
2. Run the test suite in the build container:
   ```sh
   ./scripts/webprint-test.sh
   # or a single module
   ./scripts/webprint-test.sh tests/render/test_footnotes.py
   ```
   `WEBPRINT_STRICT_TESTS=1` is enforced by CI; see `docs/test-coverage.md` and
   `tests/mutation/README.md`.
3. CI is opt-in (no automatic push/PR triggers) — see `.github/workflows/ci.yml`.
4. For paged-media behaviour, keep in sync with `zipreport/zwebkitgtk`'s
   `PAGED_MEDIA.md` and `SUPPORT.md` contract/limitations.

## Reporting issues

Include the input HTML/CSS (minimal reproducer), output PDF if possible,
`zwebkitgtk`/`pyzwebkitgtk` versions (`engine/webkit.lock`), environment/build
configuration, expected vs actual outcome, and logs. For vulnerabilities see
[SECURITY.md](SECURITY.md).

## Code of conduct

Participation is governed by the [Code of Conduct](CODE_OF_CONDUCT.md).
