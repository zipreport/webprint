#!/usr/bin/env bash
# Run the PDF post-processing stage (metadata, outline, PDF/A).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${WEBPRINT_PDF_PYTHON:-$ROOT/.venv/bin/python}"
[ -x "$PY" ] || { echo "tooling venv missing; run: python3 -m venv .venv && .venv/bin/pip install pypdf" >&2; exit 1; }
exec "$PY" "$ROOT/pdf/postprocess.py" "$@"
