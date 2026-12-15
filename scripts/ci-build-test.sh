#!/usr/bin/env bash
# CI: run the full test suite against the pinned ZWebKitGTK 6.0 image.
# By default it uses the published image digest from engine/webkit.lock
# (no local WebKit compile); set WEBPRINT_SKIP_BUILD=0 to rebuild from the
# sibling zipreport/zwebkitgtk checkout instead.
#   bash scripts/ci-build-test.sh                    # pull pinned image + suite
#   WEBPRINT_SKIP_BUILD=0 GTK4=ON bash scripts/ci-build-test.sh  # rebuild image
#   WEBPRINT_SKIP_BUILD=1 WEBPRINT_CI_IMAGE=zwebkitgtk:... bash scripts/ci-build-test.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ZWEBKITGTK_DIR="${ZWEBKITGTK_DIR:-$ROOT/../zwebkitgtk}"
PYZWEBKITGTK_DIR="${PYZWEBKITGTK_DIR:-$ROOT/../pyzwebkitgtk}"
TOOLS="$ZWEBKITGTK_DIR/zwebkitgtk"
LOCK="$ROOT/engine/webkit.lock"
CI_NAME="${WEBPRINT_CI_CONTAINER:-webkit-ci}"

if [ "${WEBPRINT_SKIP_BUILD:-1}" = "1" ]; then
  LOCK_IMAGE="$(sed -n 's/^ZWEBKITGTK_IMAGE=//p' "$LOCK" 2>/dev/null || true)"
  IMAGE="${WEBPRINT_CI_IMAGE:-$LOCK_IMAGE}"
  [ -n "$IMAGE" ] || { echo "no image pin: set WEBPRINT_CI_IMAGE or ZWEBKITGTK_IMAGE in engine/webkit.lock" >&2; exit 1; }
  if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
    echo "== pulling $IMAGE =="
    docker pull "$IMAGE"
  fi
else
  PIN="$(cat "$TOOLS/PIN")"
  IMAGE="${WEBPRINT_CI_IMAGE:-zwebkitgtk:${PIN}-gtk4-ON}"
  echo "== building $IMAGE =="
  [ -x "$TOOLS/build.sh" ] || { echo "zwebkitgtk tooling not found at $TOOLS (set ZWEBKITGTK_DIR)" >&2; exit 1; }
  GTK4=ON "$TOOLS/build.sh"
fi

[ -d "$PYZWEBKITGTK_DIR/src/pyzwebkitgtk" ] || { echo "pyzwebkitgtk checkout not found at $PYZWEBKITGTK_DIR (set PYZWEBKITGTK_DIR)" >&2; exit 1; }
docker rm -f "$CI_NAME" >/dev/null 2>&1 || true
docker run -d --name "$CI_NAME" -v "$ROOT:/work" -v "$PYZWEBKITGTK_DIR:/pyzwebkitgtk:ro" "$IMAGE" sleep infinity
trap 'docker rm -f "$CI_NAME" >/dev/null 2>&1 || true' EXIT

echo "== installing test tooling =="
docker exec "$CI_NAME" bash -c '
  apt-get update -qq >/dev/null 2>&1
  apt-get install -y -qq xvfb python3-pip python3-gi gir1.2-gtk-4.0 \
      ghostscript default-jre-headless poppler-utils dbus-x11 \
      libgl1-mesa-dri bubblewrap unzip curl fonts-dejavu-core >/dev/null 2>&1
  pip install --quiet --break-system-packages "pypdf<8" reportlab >/dev/null 2>&1
'

# The image builds into /build (cmake -B /build).
docker exec -e BUILD_DIR=/build "$CI_NAME" bash /pyzwebkitgtk/scripts/setup-runtime.sh
docker exec "$CI_NAME" bash /work/scripts/bootstrap-verapdf.sh >/dev/null 2>&1 || true

echo "== running tests =="
docker exec -w /work \
  -e GI_TYPELIB_PATH=/build:/usr/lib/x86_64-linux-gnu/girepository-1.0 \
  -e LD_LIBRARY_PATH=/build/lib \
  -e WEBKIT_EXEC_PATH=/build/bin \
  -e WEBKIT_DISABLE_COMPOSITING_MODE=1 \
  -e WEBKIT_DISABLE_DMABUF_RENDERER=1 \
  -e WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1 \
  -e WEBPRINT_PDF_PYTHON=/usr/bin/python3 \
  -e PYZWEBKITGTK_SRC=/pyzwebkitgtk/src \
  -e LIBGL_ALWAYS_SOFTWARE=1 \
  -e GSK_RENDERER=cairo \
  -e WEBPRINT_STRICT_TESTS=1 \
  "$CI_NAME" xvfb-run -a python3 /work/tests/run_all.py
