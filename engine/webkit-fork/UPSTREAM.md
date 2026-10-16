# Tracking upstream WebKitGTK

WebPrint targets specific **WebKitGTK stable releases** (even minor: 2.52, 2.54,
…); odd minors (2.53, 2.55) are development snapshots. We keep our delta small,
rebasable, and (where possible) upstreamable.

## Current pin

- `PIN` = **2.52.6** (also the Ubuntu 26.04 host package).
- Fork: `zipreport/zwebkitgtk` — base committed as tag `webkitgtk-2.52.6`,
  our changes as two commits, release tag `webprint-2.52.6-r1`.
- Change set = `patches/series/*.patch` (`git format-patch` of the two commits),
  each 20–30 KB; the squashed `patches/webprint-paged-media.patch` is the
  equivalent one-shot diff. Both touch ~31 files.

## How versions are tracked

1. **Detect.** `./check-upstream.sh` scrapes https://webkitgtk.org/releases/ and
   compares the latest stable against `PIN`. A scheduled CI job
   (`.github/workflows/upstream.yml`) runs it weekly and emails/opens an issue on
   drift. (Equivalent source: WebKit/WebKit tags `webkitgtk-<ver>` via the GitHub
   API.)
2. **Rebase.** `./rebase.sh <ver>` fetches+checksums the new tarball, extracts it,
   and re-applies `patches/series/*.patch` (3-way `git apply`, then `patch -p1`
   fallback), reporting conflicts. Conflicts are expected only in the ~10
   non-additive files (parser, `StyleRule.h`, `StyleComputedStyleBase.h`,
   `PrintContext.cpp`, `WebPrintOperationGtk.cpp`).
3. **Verify.** Build in Docker (`build.sh`, ccache) and run the gates below.
4. **Pin.** On green, update `PIN`, bump the fork to a new base tag + patch series,
   and tag `webprint-<ver>-r1`.

## Verification gates (per rebase)

- **Build**: from-source build green (ccache; `-j8` to avoid OOM on unified TUs).
- **Golden rendering**: paged-media fixtures (`benchmark/`, brower/feature
  fixtures) — image diff + PDF-structural + extracted-text assertions.
- **Differential**: compare margin-box output against **Blink** (Chrome), the only
  other engine with native `@page` margin boxes.
- **Conformance**: **veraPDF** on the PDF/A path.
- **Security**: `tests/security` (engine policy + bwrap sandbox) green.
- **Performance**: benchmark battery; fail on regression vs the previous pin.

## Reducing the delta over time

Upstream the standards-shaped parts so the fork shrinks:
- `CSSMarginRule` + `CSSPageRule : CSSGroupingRule` (CSSOM group rule),
- the `@page` margin-box parser/paint and `string-set`/`string()`,
- include WPT cases. Track via WebKit Bugzilla; land incrementally.

## Known non-upstreamable workaround

WebKitGTK does not re-apply an **arbitrary-length** `@page` size through the print
layout on warm process/view reuse (named sizes do). Bands therefore render in a
dedicated process (see `runtime/worker.py`). If a rebase happens to fix this,
promote it (remove the workaround) and note it here.

## Licensing

WebCore is **LGPL-2.1** (parts BSD/MIT). A modified fork imposes
source-availability obligations on redistribution; resolve before any commercial
ship (the fork + published patch series is the current mitigation).
