#!/usr/bin/env bash
# Styled header/footer via band overlays:
#   render content (native) -> build header/footer bands -> render bands -> merge.
# usage: webprint-overlay.sh input.html out.pdf [header.html] [footer.html]
#   env: HEADER_MM (default 14), FOOTER_MM (default 10)
# input/output must be inside the repo (the engine runs in a container with the
# repo mounted at /work, so paths passed to it must be repo-relative).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
cd "$ROOT"

IN="$(realpath --relative-to="$ROOT" "$1")"
OUT="$(realpath --relative-to="$ROOT" "$2")"
HDR="${3:-}"; FTR="${4:-}"
HMM="${HEADER_MM:-14}"; FMM="${FOOTER_MM:-10}"
TMP=".webprint-overlay-tmp"
rm -rf "$TMP"; mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT

"$ROOT/scripts/webprint6.sh" render "$IN" -o "$TMP/content.pdf" >/dev/null

ARGS=(build-bands --content-pdf "$TMP/content.pdf" --source-html "$IN"
      --header-mm "$HMM" --footer-mm "$FMM" --out-dir "$TMP")
[ -n "$HDR" ] && ARGS+=(--header "$HDR")
[ -n "$FTR" ] && ARGS+=(--footer "$FTR")
[ -n "${FIRST_HEADER:-}" ] && ARGS+=(--first-header "$FIRST_HEADER")
[ -n "${FIRST_FOOTER:-}" ] && ARGS+=(--first-footer "$FIRST_FOOTER")
"$PY" "$ROOT/pdf/overlay.py" "${ARGS[@]}"

MERGE=(merge --content-pdf "$TMP/content.pdf" --header-mm "$HMM" --footer-mm "$FMM" --out "$OUT")
[ -n "$HDR" ] && { "$ROOT/scripts/webprint6.sh" render "$TMP/header.html" -o "$TMP/header.pdf" >/dev/null; MERGE+=(--header-pdf "$TMP/header.pdf"); }
[ -n "$FTR" ] && { "$ROOT/scripts/webprint6.sh" render "$TMP/footer.html" -o "$TMP/footer.pdf" >/dev/null; MERGE+=(--footer-pdf "$TMP/footer.pdf"); }
"$PY" "$ROOT/pdf/overlay.py" "${MERGE[@]}"
