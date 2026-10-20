#!/usr/bin/env bash
# Run the WebPrint engine inside a bubblewrap sandbox for untrusted HTML:
#   * no network (nothing to reach: --unshare-net)
#   * read-only filesystem except /tmp, /dev/shm and the current directory
#   * the process is killed with its parent
# WebKitGTK 2.52 cannot block network egress from inside the engine, so this is
# the enforcement point for the "no network" policy.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GI="$ROOT/third_party/webkit-gi/usr/lib/x86_64-linux-gnu/girepository-1.0"
[ -d "$GI" ] || { echo "typelibs missing; run scripts/bootstrap.sh" >&2; exit 1; }
command -v bwrap >/dev/null || { echo "bubblewrap (bwrap) is required" >&2; exit 1; }

PY="${WEBPRINT_PYTHON:-python3}"
ENTRY="${WEBPRINT_ENTRY:-$ROOT/api/webprint_render.py}"
PWD_ABS="$(pwd)"

exec bwrap \
  --unshare-net --unshare-pid --unshare-user --cap-drop ALL --die-with-parent \
  --ro-bind / / \
  --dev-bind /dev /dev \
  --proc /proc \
  --tmpfs /dev/shm \
  --bind /tmp /tmp \
  --bind "$PWD_ABS" "$PWD_ABS" \
  --chdir "$PWD_ABS" \
  --setenv GI_TYPELIB_PATH "$GI" \
  --setenv WEBKIT_DISABLE_COMPOSITING_MODE 1 \
  --setenv WEBKIT_DISABLE_DMABUF_RENDERER 1 \
  -- xvfb-run -a "$PY" "$ENTRY" "$@"
