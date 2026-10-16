#!/usr/bin/env bash
# Import a new upstream WebKitGTK release and re-apply the WebPrint change set.
#   ./rebase.sh 2.54.1
# Steps: fetch+checksum the tarball, extract, apply patches/series/*.patch,
# report conflicts. Building/verify are separate (see build.sh / the test suite).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VER="${1:?usage: rebase.sh <webkitgtk-version>  e.g. 2.54.1}"

CACHE="$ROOT/cache"; mkdir -p "$CACHE"
TB="$CACHE/webkitgtk-$VER.tar.xz"
if [ ! -f "$TB" ]; then
  echo "downloading webkitgtk-$VER.tar.xz ..."
  curl -fsSL -o "$TB" "https://webkitgtk.org/releases/webkitgtk-$VER.tar.xz"
fi
SHA="$(sha256sum "$TB" | cut -d' ' -f1)"
grep -q "$SHA" "$ROOT/SHA256SUMS" || echo "$SHA  webkitgtk-$VER.tar.xz" >> "$ROOT/SHA256SUMS"
echo "sha256: $SHA"

WORK="$ROOT/build/webkitgtk-$VER"
rm -rf "$WORK"; mkdir -p "$ROOT/build"
tar xJf "$TB" -C "$ROOT/build"

echo "applying WebPrint series ..."
status=0
for p in "$ROOT"/patches/series/*.patch; do
  if ( cd "$WORK" && git apply --3way "$p" ) 2>/dev/null; then
    echo "  ok   $(basename "$p")"
  elif ( cd "$WORK" && patch -p1 --forward < "$p" >/dev/null ); then
    echo "  ok*  $(basename "$p") (patch(1))"
  else
    echo "  CONFLICT $(basename "$p") -> resolve under $WORK"
    status=1
  fi
done

echo "$VER" > "$ROOT/PIN.new"
echo
echo "next:"
echo "  1. resolve any conflicts (search for .rej/.orig under $WORK)"
echo "  2. build + test:  BUILD_DIR=$WORK ninja -j8   (or ./build.sh with WEBKIT=$VER)"
echo "  3. on green:  mv PIN.new PIN; tag fork 'webprint-$VER-r1'"
exit $status
