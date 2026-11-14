#!/usr/bin/env bash
# CI: build the pinned WebKitGTK 6.0 fork image and run the full test suite
# against the image's own build (no host build tree). Intended for a
# self-hosted runner with Docker and a cached source tarball in
# engine/webkit-fork/cache.
#   GTK4=ON bash scripts/ci-build-test.sh            # default (ninja -j8)
#   JOBS=2 GTK4=ON bash scripts/ci-build-test.sh     # memory-constrained host
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PIN="$(cat "$ROOT/engine/webkit-fork/PIN")"
IMAGE="zwebkitgtk:${PIN}-gtk4-ON"
CI_NAME="${WEBPRINT_CI_CONTAINER:-webkit-ci}"

echo "== building $IMAGE =="
GTK4=ON "$ROOT/engine/webkit-fork/build.sh"
docker tag "$IMAGE" zwebkitgtk:ci

docker rm -f "$CI_NAME" >/dev/null 2>&1 || true
docker run -d --name "$CI_NAME" -v "$ROOT:/work" zwebkitgtk:ci sleep infinity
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
docker exec -e BUILD_DIR=/build "$CI_NAME" bash /work/engine/webkit-fork/setup-runtime.sh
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
  -e LIBGL_ALWAYS_SOFTWARE=1 \
  -e GSK_RENDERER=cairo \
  -e WEBPRINT_STRICT_TESTS=1 \
  "$CI_NAME" xvfb-run -a python3 /work/tests/run_all.py
