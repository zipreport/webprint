# WPT candidates

Skeletons authored for the parts of the WebPrint delta that are
standards-shaped (not copied from the WPT suite; if upstreamed, follow the
Web Platform Tests contribution and BSD-3-Clause licensing terms). They
are **not** run by this repository's CI: WPT print tests need upstream's print
reftest harness. The files mirror the WPT layout so they can be copied into
`web-platform-tests/wpt` and submitted with the upstream proposal
(`docs/upstream-proposal.md`).

## Coverage

| File | Feature | Assertion |
|---|---|---|
| `css/css-page/margin-boxes-parsing.html` | `@page` margin at-rules | margin rules appear in `CSSPageRule.cssRules` as `CSSMarginRule` with `name`/`style` |
| `css/css-page/margin-boxes-cascade.html` | per-name cascade | `@page :first` overrides `@page` only for the boxes it declares |
| `css/css-gcpm/string-set-parsing.html` | `string-set` / `string()` | typed value parses and serialises; `string()` accepts `first`/`start`/`last` |
| `css/css-gcpm/running-elements-parsing.html` | `position: running()` + `element()` | `position` accepts `running(name)`; `content: element(name)` parses |
| `css/css-page/named-pages-parsing.html` | named pages | `page: name` parses and `@page name` is collected |

Rendering assertions (margin-box placement, `counter(pages)`, vertical
orientation, footnote area) belong in print reftests; candidate names are listed
in `docs/upstream-proposal.md` and should be added once upstream exposes a print
test harness in WPT.

## Submission checklist

- [ ] Pick the correct WPT directory and naming (`*-parsing.html`,
      `*-rendering.html`, `.tentative.html` for unstable specs).
- [ ] Use `testharness.js` (`/resources/testharness.js`) and
      `/resources/testharnessreport.js`; do not rely on WebPrint-specific
      settings.
- [ ] Add the file to the relevant `META.yml` / lint expectations.
- [ ] Run `wpt lint` and `wpt run chrome <test>` (Chrome is the closest
      reference implementation for margin boxes).
- [ ] Mark engine-specific behaviour `testdriver.js`-free where possible.
- [ ] Link the upstream bugzilla entry in the proposal.
