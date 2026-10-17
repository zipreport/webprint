# Tracking upstream WebKitGTK

WebPrint targets specific **WebKitGTK stable releases** (even minor: 2.52, 2.54,
…); odd minors (2.53, 2.55) are development snapshots. We keep our delta small,
rebasable, and (where possible) upstreamable.

## Current pin

- `PIN` = **2.52.6** (also the Ubuntu 26.04 host package).
- Fork: `zipreport/zwebkitgtk` (private).
- Change set = `patches/series/*.patch` (`git format-patch` of the two commits),
  each 20–30 KB; the squashed `patches/webprint-paged-media.patch` is the
  equivalent one-shot diff. Both touch ~31 files.

## Branches (fork = code review surface)

The fork holds our changes on a **review branch**, not only as patches:

| ref | contents |
|---|---|
| `webkitgtk-2.52.6` (tag) | pristine upstream base (our original pin) |
| `webkitgtk-2.54.1` (tag) / `upstream` | pristine base for the next stable |
| `webprint/paged-media` | **our delta** — the 2 commits, kept here for review/PR |
| `master` | integrated fork (base + delta) |

Review: `git log webkitgtk-2.52.6..webprint/paged-media` and
`git diff webkitgtk-2.52.6..webprint/paged-media --stat`.

## Rebase to 2.54.1 (performed)

`git rebase webkitgtk-2.54.1 webprint/paged-media` was run for real and pushed as
branch **`webprint/paged-media-2.54`** (master stays on the working 2.52.6 line).

Git-level result: both commits replayed. Conflicts resolved — 6 files in the
margin-box commit, 5 in the string-set commit (`Sources.txt`, `CSSValueKeywords.in`,
`CSSPropertyParserConsumer+Content.cpp`, `PrintContext.cpp`, `StyleBuilderCustom.h`).

**Build status on 2.54.1:** the margin-box commit is buildable; the string-set
commit needs porting to 2.54.1's refactored value model before the tree compiles:
- `RenderStyle` → `Style::ComputedStyle`; `String` inside `namespace Style` now
  binds to `Style::String` (must use `WTF::String`).
- `CSSPrimitiveValue` stripped of `valueID()/isCustomIdent()/customIdent()/isString()/stringValue()/createCustomIdent()`;
  values are now typed classes (`CSSKeywordValue`, `CSS::String`, `CSS::CustomIdent`)
  read via `ToStyle`/`ToCSS`.
- The `content` property became a typed model (`CSS::Content` / `Style::Content`
  `VisibleContentListItem` variants); `forwardInheritedValue` was unified (our
  per-type overload is obsolete).
Adaptations made so far: `StyleNamedStrings` renames, `Content.cpp` rebuilt from
the 2.54.1 base + our `consumeStringSet`/`string()`; remaining: rewrite
`CSSValueConversion<NamedStrings>` + `CSSValueCreation<NamedStrings>` against the
typed value API, then rebuild.

## Rebase trial notes (reference)

`git rebase webkitgtk-2.54.1 webprint/paged-media` replayed both commits.
**Result: 6 of 20 files in commit 1 conflicted** (1–2 hunks each); the rest
applied cleanly.

Conflicted (all files upstream also changed):
`Source/WebCore/Sources.txt`, `css/CSSPageRule.cpp`, `css/StyleRule.cpp`,
`css/StyleRule.h`, `page/PrintContext.cpp`,
`WebKit/WebProcess/WebPage/gtk/WebPrintOperationGtk.cpp`.

Cleanly applied: `CMakeLists.txt`, the new `CSSMarginRule.*`, `CSSPageRule.h/.idl`,
`CSSAtRuleID.*`, `CSSParser*`, `PageRuleCollector.*`, `PrintContext.h`.

Typical conflict cause is context/API drift (e.g. 2.54.1 added `LIFETIME_BOUND` to
`StyleRulePage::selector()`), so resolution is manual but localized — roughly a
half-day rebase, not a re-port. The trial was aborted (branch left clean) and is
reproducible: `git rebase webkitgtk-2.54.1 webprint/paged-media`.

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
