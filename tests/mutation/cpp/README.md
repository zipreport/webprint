# Manual C++ mutations (fork delta)

These change the fork's C++ delta, so each one needs a rebuild before and after.
They are stored as patches next to this file, one per mutation, and can be run
automatically:

```sh
# inside the build container (two rebuilds per mutation).
# The source tree follows the pinned WebKitGTK version in engine/webkit.lock.
docker exec -w /work -e WEBPRINT_FORK_SRC=/build/webkitgtk-$(sed -n 's/^WEBKIT_VERSION=//p' engine/webkit.lock) \
  -e WEBPRINT_BUILD_CMD='ninja -C /build/build254 -j3' <runtime env...> \
  webkit-dev xvfb-run -a python3 tests/mutation/run_mutations.py --with-cpp
```

`run_mutations.py --with-cpp` applies `NN-*.patch`, rebuilds, runs the named
test, reverts, verifies the tree is byte-restored, and rebuilds the clean tree.
Without `--with-cpp` the runner lists them as MANUAL. The prose below is the
rationale for each patch; keep it in sync when a patch changes.

Run these when the build container is warm, not on every commit.

Every entry gives the edit, the test that must fail, and why. The point is to
check that the suite pins the *behaviour* the patch adds — a "caught" mutation
means a later refactor cannot silently undo it.

Rebuild + test, per mutation:

```sh
CONTAINER="$(docker ps --format '{{.Names}}' | grep '^webkit-dev' | head -1)"
docker exec -w /build/build254 "$CONTAINER" ninja -j8
# run the suite (or just the named module) inside the runtime env
GTK4=ON bash scripts/ci-build-test.sh        # or scripts/webprint-test.sh
```

---

## 1. Margin-box-only `@page` is dropped

`Source/WebCore/style/PageRuleCollector.cpp`, in `matchPageRulesForList`:

```cpp
        Ref properties = rule->properties();
        if (properties->isEmpty() && rule->childRules().isEmpty())
            continue;                                  // <-- delete this guard
```

Expected failure: `tests/render/test_native_paged.py` —
`margin-box-only @page paints (C2)` (both checks).

Why: upstream filters empty page rules; the fork only keeps them because a
`@page` carrying just margin boxes has no declarations. Removing the guard makes
the whole margin-box model disappear, which the native suite must notice.

## 2. Footnote reservation is ignored by the solver

`Source/WebCore/page/PrintContext.cpp`, in the call→page pass loop:

```cpp
int height = pageLogicalHeight - (p < reserved.size() ? reserved[p] : 0);
// mutation: int height = pageLogicalHeight;
```

Expected failure: `tests/render/test_footnotes.py` —
`footnote area does not overlap body content`, `long note continues on the next
page`, `measured lines match painted lines`.

Why: the reservation is what keeps painted footnote ink out of the body. If the
solver stops subtracting it, notes overprint body text while still "rendering",
so only the geometry/continuation assertions catch it.

## 3. Running-element reflow is disabled

`Source/WebCore/page/PrintContext.cpp`, in `PrintContext::begin`:

```cpp
    if (m_runningElementWidth > 0) {
// mutation: if (false) {
```

Expected failure: `tests/render/test_native_paged.py` —
`element() reflows wide text at the box width`, `element() subtree reflows at
the box width`, `element() per-box layouts reflow independently`,
`element() per-rule width gets its own layout`.

Why: disabling the pass falls back to exact scaling, which changes line counts
and fonts without changing the text, so the text-only assertions survive — the
line/size assertions are the ones that pin the behaviour.

## 4. Per-width clone loop is skipped

`Source/WebCore/page/PrintContext.cpp`, in the clone loop:

```cpp
                for (float width : runningWidths) {
// mutation: for (float width : Vector<float> { }) {
```

Expected failure: `tests/render/test_native_paged.py` —
`element() per-box layouts reflow independently`,
`element() per-rule width gets its own layout`,
`element() side box uses its own layout`.

Why: without the clones every margin box shares the first capture, so a wide and
a narrow box show the same layout. That is exactly the plan 011/012 regression
class.

## 5. Headings lose their page (outline/target-page cursor)

`Source/WebCore/page/PrintContext.cpp` (`targetPages` computation): force the
recorded page to `1`:

```cpp
pageMap.set(element.id(), pageIndex + 1);
// mutation: pageMap.set(element.id(), 1);
```

Expected failure: `tests/render/test_target_pages.py` —
`ch2 maps to a later page`, `target-counter resolves to the target page`.

Why: `target-counter` is the only observable consumer of the map; a loader that
always says page 1 still parses and paints, so only the resolved-number checks
catch it.

---

## Adding a mutation

1. Make the edit against the built tree (the zwebkitgtk checkout build tree (`zwebkitgtk/build/webkitgtk-<ver>`)).
2. Run the suite; note the first failing check.
3. Record the mutation here with the exact edit and that check.
4. Revert the edit and rebuild (or keep a stashed copy) so the tree is clean:
   `git -C <src> diff` must be empty apart from the patch series.
