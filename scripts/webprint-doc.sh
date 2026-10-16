#!/usr/bin/env bash
# End-to-end: render HTML with the engine, then post-process (metadata, outline,
# optional PDF/A). Extra args after the two positional ones are passed to render.
#   usage: webprint-doc.sh input.html output.pdf [--js] [--page-size A4] ...
#   env:   WEBPRINT_PDFA=2b|3b|none (default none)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IN="$1"; OUT="$2"; shift 2

TMP="$(mktemp --suffix=.pdf)"
trap 'rm -f "$TMP"' EXIT
"$ROOT/scripts/webprint.sh" render "$IN" -o "$TMP" "$@"
"$ROOT/scripts/webprint-pdf.sh" apply "$TMP" -o "$OUT" --source-html "$IN" \
  --outline auto --pdfa "${WEBPRINT_PDFA:-none}"
