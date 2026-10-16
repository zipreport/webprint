#!/usr/bin/env bash
# Fetch the WebKitGTK GI typelibs needed to drive the engine from Python.
# No root required: the .debs are downloaded and extracted into third_party/.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/third_party/webkit-gi"
mkdir -p "$DEST"

python3 -c "import gi" 2>/dev/null || { echo "PyGObject (python3-gi) is required" >&2; exit 1; }

ldconfig -p | grep "libwebkit2gtk-4.1.so" >/dev/null || {
  echo "libwebkit2gtk-4.1 runtime not found (apt install libwebkit2gtk-4.1-0)" >&2; exit 1; }

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
cd "$TMP"
PKGS=(gir1.2-webkit2-4.1 gir1.2-javascriptcoregtk-4.1 gir1.2-soup-3.0)
apt-get download "${PKGS[@]}"
for d in ./*.deb; do dpkg -x "$d" "$DEST"; done

echo "typelibs extracted under $DEST"
find "$DEST" -name '*.typelib' -printf '%f\n' | sort
