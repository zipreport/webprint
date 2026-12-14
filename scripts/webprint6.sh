#!/usr/bin/env bash
# Run the WebPrint engine on the from-source WebKitGTK 6.0 build, inside the
# Ubuntu 24.04 build container (the 6.0 libs link ICU 74, not the host's 78).
#
#   ./scripts/webprint6.sh render page.html -o out.pdf [--paged ...]
#   WEBPRINT_ENTRY=/work/runtime/worker.py ./scripts/webprint6.sh --jobs jobs.json
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ZWEBKITGTK_DIR="${ZWEBKITGTK_DIR:-$ROOT/../zwebkitgtk}"
HOST_BUILD="${WEBPRINT_BUILD_HOST:-$ZWEBKITGTK_DIR/zwebkitgtk/build}"
PYZWEBKITGTK_DIR="${PYZWEBKITGTK_DIR:-$ROOT/../pyzwebkitgtk}"
IMAGE="${WEBPRINT_IMAGE:-zwebkitgtk:dev}"
DEFAULT_NAME="webkit-dev-$(printf '%s' "$ROOT" | sha1sum | cut -c1-8)"
NAME="${WEBPRINT_CONTAINER:-$DEFAULT_NAME}"
ENTRY="${WEBPRINT_ENTRY:-/work/api/webprint_render.py}"
BUILD="${WEBPRINT_BUILD_DIR:-/build/build254}"

# ensure the container exists and is running
if ! docker inspect -f '{{.State.Running}}' "$NAME" >/dev/null 2>&1; then
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  if [ ! -d "$HOST_BUILD" ]; then
    echo "ZWebKitGTK build tree not found at $HOST_BUILD (see zipreport/zwebkitgtk)" >&2
    exit 1
  fi
  if [ ! -d "$PYZWEBKITGTK_DIR/src/pyzwebkitgtk" ]; then
    echo "pyzwebkitgtk checkout not found at $PYZWEBKITGTK_DIR (see zipreport/pyzwebkitgtk)" >&2
    exit 1
  fi
  docker run -d --name "$NAME" \
    -v "$ROOT:/work" \
    -v "$HOST_BUILD:/build" \
    -v "$PYZWEBKITGTK_DIR:/pyzwebkitgtk:ro" \
    "$IMAGE" sleep infinity >/dev/null
elif [ "$(docker inspect -f '{{.State.Running}}' "$NAME")" != "true" ]; then
  docker start "$NAME" >/dev/null
fi

# one-time: make helpers/bundle discoverable
docker exec "$NAME" bash /pyzwebkitgtk/scripts/setup-runtime.sh >/dev/null

exec docker exec -w /work \
  -e GI_TYPELIB_PATH="$BUILD:/usr/lib/x86_64-linux-gnu/girepository-1.0" \
  -e LD_LIBRARY_PATH="$BUILD/lib" \
  -e WEBKIT_EXEC_PATH="$BUILD/bin" \
  -e WEBKIT_DISABLE_COMPOSITING_MODE=1 \
  -e WEBKIT_DISABLE_DMABUF_RENDERER=1 \
  -e WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1 \
  -e WEBPRINT_PDF_PYTHON=/usr/bin/python3 \
  -e PYZWEBKITGTK_SRC=/pyzwebkitgtk/src \
  -e LIBGL_ALWAYS_SOFTWARE=1 \
  -e GSK_RENDERER=cairo \
  -e G_MESSAGES_DEBUG= \
  "$NAME" xvfb-run -a python3 "$ENTRY" "$@"
