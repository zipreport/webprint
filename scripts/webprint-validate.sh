#!/usr/bin/env bash
# Validate a PDF against PDF/A with veraPDF.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${WEBPRINT_PDF_PYTHON:-$ROOT/.venv/bin/python}"
[ -x "$PY" ] || PY=python3
exec "$PY" "$ROOT/pdf/validate.py" "$@"
