#!/usr/bin/env bash
# Run the WebPrint test suite against the from-source WebKitGTK 6.0 build,
# inside the build container (the 6.0 libs link ICU 74, not the host's 78).
#
#   ./scripts/webprint-test.sh            # all test modules
#   ./scripts/webprint-test.sh tests/render/test_native_paged.py
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="${WEBPRINT_IMAGE:-zwebkitgtk:dev}"
NAME="${WEBPRINT_CONTAINER:-webkit-dev}"
BUILD="${WEBPRINT_BUILD_DIR:-/build/build254}"

if ! docker inspect -f '{{.State.Running}}' "$NAME" >/dev/null 2>&1; then
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  docker run -d --name "$NAME" \
    -v "$ROOT:/work" \
    -v "$ROOT/engine/webkit-fork/build:/build" \
    -v "$ROOT/engine/webkit-fork/cache:/cache:ro" \
    "$IMAGE" sleep infinity >/dev/null
elif [ "$(docker inspect -f '{{.State.Running}}' "$NAME")" != "true" ]; then
  docker start "$NAME" >/dev/null
fi

docker exec "$NAME" bash /work/engine/webkit-fork/setup-runtime.sh >/dev/null 2>&1 || true

# ensure the Python PDF tooling is present inside the container
docker exec "$NAME" bash -c 'python3 -c "import pypdf" 2>/dev/null || (pip install --quiet --break-system-packages pypdf >/dev/null 2>&1 || true)' || true

TARGET="${1:-/work/tests/run_all.py}"
[ "${TARGET#/}" = "$TARGET" ] || TARGET="$TARGET"

exec docker exec -w /work \
  -e GI_TYPELIB_PATH="$BUILD:/usr/lib/x86_64-linux-gnu/girepository-1.0" \
  -e LD_LIBRARY_PATH="$BUILD/lib" \
  -e WEBKIT_EXEC_PATH="$BUILD/bin" \
  -e WEBKIT_DISABLE_COMPOSITING_MODE=1 \
  -e WEBKIT_DISABLE_DMABUF_RENDERER=1 \
  -e WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1 \
  -e WEBPRINT_PDF_PYTHON=/usr/bin/python3 \
  -e LIBGL_ALWAYS_SOFTWARE=1 \
  -e GSK_RENDERER=cairo \
  -e G_MESSAGES_DEBUG= \
  "$NAME" xvfb-run -a python3 "$TARGET"
