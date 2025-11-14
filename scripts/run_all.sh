#!/usr/bin/env bash
set -euo pipefail

declare -a PY_CMD

if [[ -n "${PYTHON_BIN:-}" ]]; then
  # Allow caller to provide multi-word command, e.g. "py -3"
  # shellcheck disable=SC2206
  PY_CMD=(${PYTHON_BIN})
elif command -v python.exe >/dev/null 2>&1; then
  PY_CMD=(python.exe)
elif command -v py >/dev/null 2>&1; then
  PY_CMD=(py -3)
elif command -v python >/dev/null 2>&1; then
  PY_CMD=(python)
elif command -v python3 >/dev/null 2>&1; then
  PY_CMD=(python3)
else
  echo "[ERROR] No python interpreter found in PATH. Set PYTHON_BIN env var." >&2
  exit 1
fi

DATA_DIR="${1:-data}"
DB_FILE="${2:-ecom.db}"

echo "[1/2] Generating CSV files in ${DATA_DIR}"
"${PY_CMD[@]}" scripts/generate_data.py --output-dir "${DATA_DIR}" --seed 42

echo "[2/2] Ingesting CSVs into ${DB_FILE}"
"${PY_CMD[@]}" scripts/ingest_sqlite.py --data-dir "${DATA_DIR}" --database "${DB_FILE}"

echo "[DONE] Synthetic dataset and SQLite database are ready."

