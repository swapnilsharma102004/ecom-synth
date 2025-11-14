# ecom-synth

Synthetic e-commerce dataset generator and SQLite ingest pipeline for quick demos and local analytics experiments.

## Quick start
1. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\activate
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Generate CSVs and ingest into SQLite:
   ```powershell
   python scripts/generate_data.py --output-dir data --seed 42
   python scripts/ingest_sqlite.py --data-dir data --database ecom.db
   ```
   Or simply run:
   ```bash
   ./scripts/run_all.sh
   ```

## Artifacts
- Generated CSVs land in `data/`.
- SQLite database lives at `ecom.db` (git-ignored).
- Example analytical queries are in `sql/join_queries.sql`.

## Notes
- Regeneration is deterministic when the same `--seed` is used.
- The ingest script will recreate tables on each run and prints row counts for verification.
