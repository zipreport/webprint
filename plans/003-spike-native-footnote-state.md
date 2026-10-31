# Plan 003: RFC for a native footnote render state (Route A1a)

> **Status: BLOCKED — RFC, not executable.** Two verifier passes showed that A1a
> is not a small spike: it requires a new render-tree state with parity in both
> the legacy and modern layout trees, a real inline call box, and a print owner
> that does not change page count. That is an XL WebKit port spanning
> `rendering/`, `layout/`, the CSS parser and the print path. The operator must
> authorize that scope before an executable plan is written.

## Status

- **Priority**: P1
- **Effort**: XL
- **Risk**: HIGH
- **Depends on**: operator authorization of the XL scope
- **Category**: direction
- **Planned at**: commit `615562c`, 2026-10-31
- **Issue**: —
- **Premise verified**: n/a — blocked; verifiers rejected the bounded-spike
  premise.

## Why the bounded spike failed

The spike proposed adding `isFootnote` to `RenderObject`, skipping it in
`RenderBlockFlow`, inserting an inline placeholder, and adding a print container.
Verifiers found that each piece is blocked by the current tree:

1. **The state is inert under the current parser.** `CSSParser.cpp:2064-2082`
   injects `position:absolute` for `float: footnote`, so `isOutOfFlowPositioned()`
   is already true and the note is already out of flow. A new `isInFlow()` branch
   cannot be exercised without removing the parser rewrite — which changes screen
   layout and is outside the spike's scope.
2. **The blast radius is not 10 call sites.** `isInFlow()` has ~47 direct call
   sites across 21 files; `isFloatingOrOutOfFlowPositioned()` has ~41. The new
   state must also be propagated to the **modern layout tree**: `LayoutBox`
   derives `isFloatingPositioned()` from `style.floating() != Float::None`
   (`LayoutBox.h:91,103`, `LayoutBox.cpp:201-207`), so a `Float::Footnote` box is
   still a float to flex/grid/inline layout.
3. **A zero-size inline placeholder cannot carry a call.** An empty
   `RenderInline` has no width or text; the call digit is painted out-of-band
   from `fn.callX` (`WebPrintOperationGtk.cpp:1143-1160`). A working call needs a
   real inline box with width/content, and `computeFootnotes()` must consume its
   position (`PrintContext.cpp:996-1017`).
4. **The print owner changes pagination.** An out-of-flow container on
   `RenderView` still contributes overflow (`RenderBlock::addOverflowFromOutOfFlowBoxes`,
   `RenderBlock.cpp:684-694`), and page count is computed from
   `renderView()->documentRect()` before the solver (`PrintContext.cpp:223,252`).
   A tall container therefore raises page count — the A2 problem, not a spike.
5. **Measurement and paint disagree.** The solver already reads the hidden box
   height (`PrintContext.cpp:257-259`), while the painter re-wraps with
   `countLines()` (`WebPrintOperationGtk.cpp:1049,1104`). A new measurement
   owner does not fix what is printed.

## Current state (verified)

- Parser rewrite: `CSSParser.cpp:2064-2082`.
- Flow predicates: `RenderObject.h:661,665,688,1011-1012`; `setFloating` at
  `:773`.
- Float machinery: `RenderBox.cpp:539`; `FloatingObjects.cpp:59-63`;
  `RenderBlockFlow.cpp:2798,2867`; `RenderBlock.cpp:2379-2382`.
- Modern layout duplicate: `layout/layouttree/LayoutBox.h:91,103`,
  `LayoutBox.cpp:201-207`; `LayoutTreeBuilder.cpp:437`;
  `LayoutIntegrationLineLayout.cpp:754-755`.
- Generated content: `RenderTreeUpdaterGeneratedContent.cpp:239-241` asserts
  before/after; `Element.cpp:5016-5025`; `PseudoElement.cpp:59`.
- Print: `PrintContext.cpp:247-328,978-1027`;
  `WebPrintOperationGtk.cpp:1040-1165`.
- Tests: `tests/render/test_footnotes.py` (9 checks),
  `test_native_paged.py:628-652`, `test_vertical.py:80`.
- Patch series: 45 patches.

## The design that must be authorized

A1a is a first-class footnote model:

1. **Parser/model.** Remove the `string-set`/absolute rewrite; keep
   `Style::Float::Footnote`. Gate the new behavior to print (`frame->isPrinting()`),
   not `webPrintPagedMedia` (default true). Files: `CSSParser.cpp`,
   `RenderStyleConstants.h`, `StyleComputedStyle.cpp/.h`.
2. **Render state.** Add `RenderObject::isFootnote()` and make it out of flow
   without being a float. Update all `isInFlow` / `isFloatingOrOutOfFlowPositioned`
   consumers, paint, hit-testing, line layout and render-tree builder.
3. **Modern layout parity.** Add the equivalent state to `LayoutBox` and all
   `layout/` consumers so flex/grid/inline/table layout does not treat the note
   as a float or an in-flow item.
4. **Inline call.** Keep a real inline placeholder at the reference with width
   and content; wire its position into `PrintContext::computeFootnotes()`. Do not
   use before/after pseudo backing.
5. **Print owner.** A print-only footnote-area owner that lays the body out at
   content width without contributing overflow to `documentRect`, plus a registry
   rebuilt on every layout.
6. **Measurement/paint.** The painter must consume the same layout height, not
   `countLines()`.
7. **Shape coverage.** Flex/grid/table/multicol/RTL/vertical each need explicit
   handling or a documented exclusion; the solver must not claim them.

This cannot be one dispatch. It must be split:

- **A1a-i:** parser gate + render state + modern-layout parity; note remains
  hidden (no call/area). Test: no crash, no float, no screen change.
- **A1a-ii:** real inline call box + `callX` wiring.
- **A1a-iii:** print owner/registry/measurement, then feed the existing solver.
- **A2:** replace clip-window pagination with re-layout.
- **A3:** policies, vertical, selectors, `target-counter`.

Each phase needs its own executable plan after the previous one lands.

## Files the authorized port must touch (minimum)

- `Source/WebCore/css/parser/CSSParser.cpp`
- `Source/WebCore/rendering/style/RenderStyleConstants.h`
- `Source/WebCore/style/computed/StyleComputedStyle.cpp/.h`
- `Source/WebCore/rendering/RenderObject.h/.cpp`
- `Source/WebCore/rendering/RenderBox.cpp/.h`
- `Source/WebCore/rendering/RenderBlock.cpp`
- `Source/WebCore/rendering/RenderBlockFlow.cpp`
- `Source/WebCore/rendering/RenderInline.cpp`
- `Source/WebCore/rendering/RenderText.cpp`
- `Source/WebCore/rendering/RenderView.cpp/.h`
- `Source/WebCore/rendering/FloatingObjects.cpp`
- `Source/WebCore/rendering/updating/RenderTreeBuilder*.cpp/.h`
- `Source/WebCore/rendering/updating/RenderTreeUpdater*.cpp`
- `Source/WebCore/layout/layouttree/LayoutBox.h/.cpp`
- `Source/WebCore/layout/layouttree/LayoutTreeBuilder.cpp`
- `Source/WebCore/layout/integration/inline/LayoutIntegrationLineLayout.cpp`
- `Source/WebCore/layout/formattingContexts/inline/InlineItemsBuilder.cpp`
- `Source/WebCore/page/PrintContext.cpp/.h`
- `Source/WebKit/WebProcess/WebPage/gtk/WebPrintOperationGtk.cpp`
- tests and patch series/docs

## What the operator must decide

1. Authorize the XL scope above (A1a stages i–iii), or
2. Switch to Route B: keep the clip-window approximation, rename it
   "approximate footnotes", and fix/document its regressions only.

No executable plan should be written until this is decided.

## Done criteria for this RFC

- [ ] Operator authorizes A1a (with the file list above) or selects Route B.
- [ ] The chosen route is split into executable plans, starting with A1a-i or a
      Route B containment plan.
- [ ] Those plans pass review with a dated premise verification.

## STOP conditions

- Do not dispatch A1a from this RFC.
- Do not add `isFootnote` to `RenderObject` without `LayoutBox` parity; modern
  layout will still treat the note as a float or in-flow item.
- Do not create a before/after-backed `::footnote-call`.
- Do not add an out-of-flow container to `RenderView` without proving it does
  not change `documentRect` / page count.
- Do not claim vertical/RTL/multicol/flex/grid/table coverage.

## Maintenance notes

- The current clip-window path is the only working behavior; keep its tests
  honest about unsupported shapes.
- `string-set: wpfootnote` must not become a public contract.
- Reconcile the "44-patch" strings in `UPSTREAM.md:88` and
  `webprint_status.md:116,151` when the series grows (currently 45).
