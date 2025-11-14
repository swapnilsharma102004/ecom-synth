#!/usr/bin/env bash
set -euo pipefail

DATA_DIR="${1:-data}"
DB_FILE="${2:-ecom.db}"

echo "[1/2] Generating CSV files in ${DATA_DIR}"
python scripts/generate_data.py --output-dir "${DATA_DIR}" --seed 42

echo "[2/2] Ingesting CSVs into ${DB_FILE}"
python scripts/ingest_sqlite.py --data-dir "${DATA_DIR}" --database "${DB_FILE}"

echo "[DONE] Synthetic dataset and SQLite database are ready."

