# Athenura Claims Analytics — Phase 2 (Final, Fixed)

Full-stack claims dashboard: static frontend (`frontend/index.html`) + Python standard-library API (`backend/app.py`) + SQLite database (`SQL/athenura_claims.db`). No `pip install` needed to run (pandas is only needed for `verify_phase2_deliverables.py`).

## Run

Linux/macOS:

```bash
./start_all.sh
```

Windows: double-click `start_all.bat`.

Or manually (two terminals):

```bash
python3 backend/app.py                                              # API  -> http://127.0.0.1:8000
python3 -m http.server 3000 --bind 127.0.0.1 --directory frontend    # UI   -> http://127.0.0.1:3000
```

Open `http://127.0.0.1:3000`. Optional env vars: `ATHENURA_HOST`, `ATHENURA_PORT`, `ATHENURA_FRONTEND_PORT`.

## Data note (important)

The original Phase-1 `vehicle_claims_cleaned.csv` was **not** in the archive, so the database is rebuilt by `rebuild_database.py` from the aggregate payload embedded in `Dashboard/Athenura_Claims_Interactive_Dashboard.html`. The API rebuilds it automatically if the DB is missing/empty/incomplete.

Preserved exactly: row count (53,765), per-group counts, requested amounts, paid amounts, processing-day totals, status counts, flags, Year/Maker/Bodytype/Fuel filters.
Not recoverable (marked `Unknown` / NULL, `data_provenance = RECONSTRUCTED_...`): Genmodel, Gearbox, claim_month, repair_hours, z-score and per-claim issue. The real Top-10 issues and Top-40 flagged records from the payload are stored in `issue_summary` and `flagged_records_sample` and are what the dashboard shows for those two panels.

Status/paid amounts are **synthetic practice data**, kept in a separate table (`synthetic_claim_status_supplement`) and never mixed into the requested-amount metrics. Anomaly flags are for human review and do not prove fraud.

If you have the original Phase-1 CSV (place it at `../Athenura_Phase1_EDA_Final_Submission/vehicle_claims_cleaned.csv`), `generate_synthetic_status_layer.py`, `build_interactive_dashboard.py` and `verify_phase2_deliverables.py` will use it and produce full-fidelity results.

## What was fixed in this version

- Synthetic status/paid amounts were assigned by row position and no longer matched each claim group (18,093 claims had paid > requested). They now follow each group's own status and paid total.
- Rounding drift removed: all totals now reproduce the dashboard payload exactly (rounding remainder is spread cent-by-cent, no negative processing days).
- `backend/app.py`: DB connections are now closed (leak), start-up self-heals instead of crashing when the DB is missing, DB check runs once instead of per request, LIKE search escapes `%`/`_`, clear message if the port is busy, broken-connection errors handled.
- Anomaly table and Top-Issues chart now show real data instead of "Unknown" placeholders.
- Frontend: fully redesigned (sidebar layout, dark/light theme, SVG charts, server-side sortable explorer, CSV export, maker×year heatmap, saved views); HTML-escaped output (XSS), null-safe cells, stale-response protection when filters change quickly, Enter-to-search, empty-state messages, un-truncated anomaly labels, correct data-source label.
- Removed leftover SQLite `-wal`/`-shm` files; DB now uses a normal journal.
- Power Query script: placeholder base path, clear usage steps, correct Phase-2 CSV path.
- `verify_phase2_deliverables.py`: integrity checks added; report regenerated.

## Validation

All API routes smoke-tested (200 / 400 on bad input / 404 on unknown path); all six frontend tabs, filters, search and pagination exercised in a headless browser with zero console errors; verification report (`SQL/SQL_Verification_Results.md`) shows all integrity checks = 0.

Note: the Power BI blueprint quotes £20,750,194.71 as total requested; the dashboard payload (rounded per group) sums to £20,750,195.19 (£0.48 rounding difference).
