#!/usr/bin/env bash
# Like webprint6.sh, but renders untrusted content inside a bubblewrap sandbox
# with no network (--unshare-net). This is the enforcement point for the
# "no network egress" policy: WebKitGTK cannot block network from inside the
# engine, and the plain Docker path has normal networking.
#
#   ./scripts/webprint6-sandbox.sh render page.html -o out.pdf
#   ./scripts/webprint6-sandbox.sh --jobs jobs.json
#
# Requires a kernel that permits unprivileged user/network namespaces (host or a
# --privileged/--cap-add SYS_ADMIN container). In an unprivileged container
# bwrap fails with "Creating new namespace failed".
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ZWEBKITGTK_DIR="${ZWEBKITGTK_DIR:-$ROOT/../zwebkitgtk}"
HOST_BUILD="${WEBPRINT_BUILD_HOST:-$ZWEBKITGTK_DIR/zwebkitgtk/build}"
PYZWEBKITGTK_DIR="${PYZWEBKITGTK_DIR:-$ROOT/../pyzwebkitgtk}"
IMAGE="${WEBPRINT_IMAGE:-zwebkitgtk:dev}"
DEFAULT_NAME="webkit-dev-$(printf '%s' "$ROOT" | sha1sum | cut -c1-8)"
NAME="${WEBPRINT_CONTAINER:-$DEFAULT_NAME}"
BUILD="${WEBPRINT_BUILD_DIR:-/build/build254}"
ENTRY="${WEBPRINT_ENTRY:-/work/api/webprint_render.py}"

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

docker exec "$NAME" bash /pyzwebkitgtk/scripts/setup-runtime.sh >/dev/null

# The engine runs as an unprivileged user inside bwrap with no net namespace.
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
  "$NAME" bwrap \
    --unshare-net --unshare-pid --unshare-user --cap-drop ALL --die-with-parent \
    --ro-bind / / --dev-bind /dev /dev --proc /proc \
    --tmpfs /dev/shm --bind /tmp /tmp \
    --bind /work /work \
    --chdir /work \
    -- xvfb-run -a python3 "$ENTRY" "$@"
