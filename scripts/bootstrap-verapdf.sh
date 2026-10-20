#!/usr/bin/env bash
# Fetch veraPDF and build a runnable CLI jar at third_party/verapdf-cli.jar
# (no root, no interactive installer). Requires java + jar.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/third_party/verapdf-cli.jar"
command -v java >/dev/null || { echo "java (JRE 11+) required" >&2; exit 1; }
command -v jar  >/dev/null || { echo "jar (JDK) required" >&2; exit 1; }

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
cd "$TMP"
VERAPDF_VERSION="${VERAPDF_VERSION:-latest}"
if [ "$VERAPDF_VERSION" = "latest" ]; then
  URL="https://software.verapdf.org/releases/verapdf-installer.zip"
else
  URL="https://software.verapdf.org/releases/verapdf-installer-${VERAPDF_VERSION}.zip"
fi
echo "downloading veraPDF installer ($VERAPDF_VERSION)..."
curl -fsSL -o verapdf-installer.zip "$URL"
unzip -q verapdf-installer.zip
INST=$(find . -name 'verapdf-izpack-installer-*.jar' | head -1)
echo "extracting CLI pack from $INST"
python3 - "$INST" pack.zip <<'PY'
import sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
open(sys.argv[2], "wb").write(z.read("resources/packs/pack-veraPDF CLI"))
PY
mkdir cli && (cd cli && unzip -q ../pack.zip)
jar cfm "$OUT" cli/META-INF/MANIFEST.MF -C cli .
echo "wrote $OUT"
java -jar "$OUT" --version >/dev/null 2>&1 || { echo "veraPDF jar is not runnable" >&2; exit 1; }
echo "veraPDF jar verified"
