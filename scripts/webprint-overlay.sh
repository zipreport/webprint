#!/usr/bin/env bash
# Styled header/footer via band overlays:
#   render content (native) -> build header/footer bands -> render bands -> merge.
# usage: webprint-overlay.sh input.html out.pdf [header.html] [footer.html]
#   env: HEADER_MM (default 14), FOOTER_MM (default 10)
# input/output must be inside the repo (the engine runs in a container with the
# repo mounted at /work, so paths passed to it must be repo-relative).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${WEBPRINT_PDF_PYTHON:-$ROOT/.venv/bin/python}"
# Resolve paths relative to the invocation directory (not $ROOT).
IN_ABS="$(realpath "$1")"
OUT_ABS="$(realpath -m "$2")"
HDR_ABS=""; [ -n "${3:-}" ] && HDR_ABS="$(realpath "$3")"
FTR_ABS=""; [ -n "${4:-}" ] && FTR_ABS="$(realpath "$4")"
FIRST_HDR_ABS=""; [ -n "${FIRST_HEADER:-}" ] && FIRST_HDR_ABS="$(realpath "$FIRST_HEADER")"
FIRST_FTR_ABS=""; [ -n "${FIRST_FOOTER:-}" ] && FIRST_FTR_ABS="$(realpath "$FIRST_FOOTER")"
cd "$ROOT"
rel() { realpath --relative-to="$ROOT" "$1"; }
IN="$(rel "$IN_ABS")"; OUT="$(rel "$OUT_ABS")"
HDR=""; [ -n "$HDR_ABS" ] && HDR="$(rel "$HDR_ABS")"
FTR=""; [ -n "$FTR_ABS" ] && FTR="$(rel "$FTR_ABS")"
[ -n "$FIRST_HDR_ABS" ] && FIRST_HEADER="$(rel "$FIRST_HDR_ABS")"
[ -n "$FIRST_FTR_ABS" ] && FIRST_FOOTER="$(rel "$FIRST_FTR_ABS")"
HMM="${HEADER_MM:-14}"; FMM="${FOOTER_MM:-10}"
TMP=".webprint-overlay-$$-$(date +%s)"
mkdir -p "$TMP"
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
