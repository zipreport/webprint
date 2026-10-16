#!/usr/bin/env bash
# Wrapper: set up the WebKitGI typelib path, a headless display, and run the CLI.
# WEBPRINT_PYTHON can point at an interpreter with pypdf for page counts.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GI="$ROOT/third_party/webkit-gi/usr/lib/x86_64-linux-gnu/girepository-1.0"
if [ ! -d "$GI" ]; then
  echo "typelibs missing; run scripts/bootstrap.sh first" >&2
  exit 1
fi
export GI_TYPELIB_PATH="$GI${GI_TYPELIB_PATH:+:$GI_TYPELIB_PATH}"
export WEBKIT_DISABLE_COMPOSITING_MODE=1
export WEBKIT_DISABLE_DMABUF_RENDERER=1

PY="${WEBPRINT_PYTHON:-python3}"
ENTRY="${WEBPRINT_ENTRY:-$ROOT/api/webprint_render.py}"
exec xvfb-run -a "$PY" "$ENTRY" "$@"
