#!/usr/bin/env bash
# Run the WebPrint engine on the from-source WebKitGTK 6.0 build, inside the
# Ubuntu 24.04 build container (the 6.0 libs link ICU 74, not the host's 78).
#
#   ./scripts/webprint6.sh render page.html -o out.pdf [--paged ...]
#   WEBPRINT_ENTRY=/work/runtime/worker.py ./scripts/webprint6.sh --jobs jobs.json
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="${WEBPRINT_IMAGE:-zwebkitgtk:dev}"
DEFAULT_NAME="webkit-dev-$(printf '%s' "$ROOT" | sha1sum | cut -c1-8)"
NAME="${WEBPRINT_CONTAINER:-$DEFAULT_NAME}"
ENTRY="${WEBPRINT_ENTRY:-/work/api/webprint_render.py}"

# ensure the container exists and is running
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

# one-time: make helpers/bundle discoverable
docker exec "$NAME" bash /work/engine/webkit-fork/setup-runtime.sh >/dev/null

exec docker exec -w /work \
  -e GI_TYPELIB_PATH=/build/build254:/usr/lib/x86_64-linux-gnu/girepository-1.0 \
  -e LD_LIBRARY_PATH=/build/build254/lib \
  -e WEBKIT_EXEC_PATH=/build/build254/bin \
  -e WEBKIT_DISABLE_COMPOSITING_MODE=1 \
  -e WEBKIT_DISABLE_DMABUF_RENDERER=1 \
  -e WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1 \
  -e WEBPRINT_PDF_PYTHON=/usr/bin/python3 \
  -e LIBGL_ALWAYS_SOFTWARE=1 \
  -e GSK_RENDERER=cairo \
  -e G_MESSAGES_DEBUG= \
  "$NAME" xvfb-run -a python3 "$ENTRY" "$@"
