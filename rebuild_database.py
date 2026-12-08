"""Rebuild Athenura's SQLite database from bundled deliverables.

The original Phase-1 CSV is not included in the handoff archive. The bundled
interactive dashboard contains a lossless aggregate payload, so this utility
expands that payload into queryable claim rows while preserving every grouped
count, amount total, processing-day total, and filter dimension available in
the handoff. Rows are explicitly marked as reconstructed in the database.
"""
from __future__ import annotations

import csv
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
HTML_PATH = BASE_DIR / "Dashboard" / "Athenura_Claims_Interactive_Dashboard.html"
DB_PATH = BASE_DIR / "SQL" / "athenura_claims.db"
SYNTH_PATH = BASE_DIR / "synthetic_claim_status_supplement.csv"


def read_payload() -> dict:
    text = HTML_PATH.read_text(encoding="utf-8")
    match = re.search(r"const DATA = (\{.*?\});\s*\n", text, flags=re.S)
    if not match:
        raise RuntimeError("Bundled dashboard DATA payload was not found")
    return json.loads(match.group(1))


def spread(total: float, n: int, places: int = 2) -> list[float]:
    """Split `total` into n non-negative values (rounded to `places`) that sum
    exactly to `total`. The rounding remainder is spread one unit at a time, so
    no single row absorbs it (avoids negative/outsized values)."""
    scale = 10 ** places
    units = int(round(total * scale))
    q, r = divmod(units, n)
    return [round((q + (1 if i < r else 0)) / scale, places) for i in range(n)]


def rebuild() -> int:
    payload = read_payload()
    records = payload.get("records", [])
    if not records:
        raise RuntimeError("Dashboard payload contains no records")

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("", "-wal", "-shm", "-journal"):
        f = Path(str(DB_PATH) + suffix)
        if f.exists():
            f.unlink()

    claim_id = 0
    claim_rows = []
    synth_rows = []
    for group in records:
        n = int(group.get("n", 0))
        if n <= 0:
            continue
        status = str(group.get("st") or "Pending")
        # Spread group totals so that every aggregate (count, requested amount,
        # paid amount, processing days) is reproduced EXACTLY after expansion.
        amounts = spread(float(group.get("req", 0.0)), n)
        procs = spread(float(group.get("proc", 0.0)), n)
        if status == "Approved":
            paids = spread(float(group.get("paid", 0.0)), n)
        elif status == "Rejected":
            paids = [0.0] * n
        else:
            paids = [None] * n
        for i in range(n):
            claim_id += 1
            claim_rows.append((
                claim_id, int(group.get("y", 0)), "Unknown", str(group.get("m", "Unknown")),
                "Unknown", str(group.get("b", "Unknown")), str(group.get("f", "Unknown")),
                "Unknown", "Not available (aggregate recovery)", amounts[i], str(group.get("sz", "Unknown")),
                procs[i], int(group.get("dl", 0)), None, None, str(group.get("ar", "Normal")),
                int(group.get("iqr", 0)), int(group.get("eh", 0)), int(group.get("lb", 0)),
                "RECONSTRUCTED_FROM_BUNDLED_DASHBOARD_AGGREGATES",
            ))
            synth_rows.append((claim_id, status, paids[i], 1, "SYNTHETIC_PRACTICE_DATA_ONLY"))

    expected = sum(int(g.get("n", 0)) for g in records)
    if claim_id != expected:
        raise RuntimeError(f"Reconstructed {claim_id} rows, expected {expected}")

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("""
            CREATE TABLE vehicle_claims_cleaned (
                claim_id INTEGER PRIMARY KEY, claim_year INTEGER, claim_month TEXT,
                Maker TEXT, Genmodel TEXT, Bodytype TEXT, Fuel_type TEXT, Gearbox TEXT,
                issue TEXT, claim_amount REAL, claim_size_category TEXT,
                processing_days REAL, delayed_flag INTEGER, repair_hours REAL,
                zscore_amount REAL, anomaly_reason TEXT, is_outlier_iqr INTEGER,
                is_extreme_repair_hours INTEGER, Label INTEGER, data_provenance TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE synthetic_claim_status_supplement (
                claim_id INTEGER PRIMARY KEY, synthetic_claim_status TEXT,
                synthetic_approved_amount REAL, is_synthetic INTEGER,
                synthetic_label_note TEXT
            )
        """)
        # Real top flagged records carried inside the dashboard payload
        conn.execute("""
            CREATE TABLE flagged_records_sample (
                claim_id INTEGER, claim_year INTEGER, Maker TEXT, Genmodel TEXT, issue TEXT,
                claim_amount REAL, repair_hours REAL, processing_days INTEGER,
                zscore_amount REAL, anomaly_reason TEXT, is_extreme_repair_hours INTEGER,
                Label INTEGER
            )
        """)
        # Real top issues carried inside the dashboard payload
        conn.execute("""
            CREATE TABLE issue_summary (
                issue TEXT, claim_count INTEGER, total_requested_amount REAL, avg_requested_amount REAL
            )
        """)
        conn.executemany("INSERT INTO vehicle_claims_cleaned VALUES (" + ",".join("?" * 20) + ")", claim_rows)
        conn.executemany("INSERT INTO synthetic_claim_status_supplement VALUES (?,?,?,?,?)", synth_rows)
        conn.executemany(
            "INSERT INTO flagged_records_sample VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            [(f["id"], f["year"], f["maker"], f["model"], f["issue"], f["amt"], f["hrs"], f["days"],
              f["z"], f["reason"], f["eh"], f["label"]) for f in payload.get("flagged", [])],
        )
        conn.executemany(
            "INSERT INTO issue_summary VALUES (?,?,?,?)",
            [(i["issue"], i["n"], i["req"], i["avg"]) for i in payload.get("issues", [])],
        )
        conn.execute("""
            CREATE VIEW vw_claims_full_analytics AS
            SELECT c.*, s.synthetic_claim_status, s.synthetic_approved_amount,
                   s.is_synthetic, s.synthetic_label_note
            FROM vehicle_claims_cleaned c
            LEFT JOIN synthetic_claim_status_supplement s ON c.claim_id = s.claim_id
        """)
        conn.execute("CREATE INDEX idx_claims_year ON vehicle_claims_cleaned(claim_year)")
        conn.execute("CREATE INDEX idx_claims_maker ON vehicle_claims_cleaned(Maker)")
        conn.execute("CREATE INDEX idx_synth_status ON synthetic_claim_status_supplement(synthetic_claim_status)")
        conn.commit()

    # Keep the shipped CSV consistent with the database (same claim_id -> same status/amount)
    with SYNTH_PATH.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["claim_id", "synthetic_claim_status", "synthetic_approved_amount", "is_synthetic", "synthetic_label_note"])
        for r in synth_rows:
            w.writerow([r[0], r[1], "" if r[2] is None else f"{r[2]:.2f}", r[3], r[4]])
    print(f"Rebuilt {DB_PATH} with {claim_id:,} reconstructed claim rows")
    return claim_id


if __name__ == "__main__":
    rebuild()
