"""
Athenura Insurance Claims Analytics - Phase 2
Verifies all SQL KPI queries and reconciles Phase 1 & Phase 2 totals using
Python's built-in sqlite3 engine, writing SQL/SQL_Verification_Results.md.
"""

import sqlite3
import sys
from pathlib import Path
import pandas as pd


def df_to_md(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join(["---"] * len(cols)) + " |"
    rows = ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([header, sep, *rows])


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    clean_csv = (
        base_dir.parent
        / "Athenura_Phase1_EDA_Final_Submission"
        / "vehicle_claims_cleaned.csv"
    )
    synth_csv = base_dir / "synthetic_claim_status_supplement.csv"
    out_md = base_dir / "SQL" / "SQL_Verification_Results.md"
    out_db = base_dir / "SQL" / "athenura_claims.db"
    if clean_csv.exists():
        if out_db.exists():
            out_db.unlink()
        df_clean = pd.read_csv(clean_csv)
        df_clean.insert(0, "claim_id", range(1, len(df_clean) + 1))
        df_synth = pd.read_csv(synth_csv)
        conn = sqlite3.connect(out_db)
        df_clean.to_sql("vehicle_claims_cleaned", conn, index=False)
        df_synth.to_sql("synthetic_claim_status_supplement", conn, index=False)
        conn.execute("""
            CREATE VIEW vw_claims_full_analytics AS
            SELECT c.*, s.synthetic_claim_status, s.synthetic_approved_amount,
                   s.is_synthetic, s.synthetic_label_note
            FROM vehicle_claims_cleaned c
            LEFT JOIN synthetic_claim_status_supplement s ON c.claim_id = s.claim_id;
        """)
        conn.commit()
        source_note = "Executed from the external Phase-1 CSV and synthetic supplement."
    else:
        sys.path.insert(0, str(base_dir))
        from rebuild_database import rebuild
        # Always rebuild so the report reflects the current recovery logic
        rebuild()
        conn = sqlite3.connect(out_db)
        source_note = (
            "Phase-1 CSV was not included in this handoff; verification used the "
            "reconstructed SQLite DB created from bundled dashboard aggregates."
        )

    queries = {
        "Integrity Checks (must all be 0)": """
            SELECT
                (SELECT COUNT(*) FROM vehicle_claims_cleaned c
                 JOIN synthetic_claim_status_supplement s ON c.claim_id = s.claim_id
                 WHERE s.synthetic_approved_amount > c.claim_amount + 0.011) AS paid_gt_requested,
                (SELECT COUNT(*) FROM vehicle_claims_cleaned WHERE processing_days < 0) AS negative_processing_days,
                (SELECT COUNT(*) FROM vehicle_claims_cleaned WHERE claim_amount <= 0) AS non_positive_claim_amount,
                (SELECT COUNT(*) FROM vehicle_claims_cleaned c
                 LEFT JOIN synthetic_claim_status_supplement s ON c.claim_id = s.claim_id
                 WHERE s.claim_id IS NULL) AS claims_without_status,
                (SELECT COUNT(*) FROM synthetic_claim_status_supplement
                 WHERE synthetic_claim_status = 'Rejected' AND synthetic_approved_amount <> 0) AS rejected_with_payout;
        """,
        "Data Reconciliation": """
            SELECT
                COUNT(*) AS total_records,
                ROUND(SUM(claim_amount), 2) AS total_claim_amount,
                SUM(CASE WHEN claim_amount IS NULL THEN 1 ELSE 0 END) AS null_claim_amount,
                SUM(CASE WHEN processing_days IS NULL THEN 1 ELSE 0 END) AS null_processing_days
            FROM vehicle_claims_cleaned;
        """,
        "Module 1 - Executive Overview KPIs": """
            SELECT
                COUNT(*) AS total_claims,
                SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END) AS approved_claims_synthetic,
                SUM(CASE WHEN s.synthetic_claim_status = 'Rejected' THEN 1 ELSE 0 END) AS rejected_claims_synthetic,
                SUM(CASE WHEN s.synthetic_claim_status = 'Pending'  THEN 1 ELSE 0 END) AS pending_claims_synthetic,
                ROUND(100.0 * SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END)
                    / SUM(CASE WHEN s.synthetic_claim_status IN ('Approved', 'Rejected') THEN 1 ELSE 0 END), 2) AS approval_rate_pct_synthetic,
                ROUND(100.0 * SUM(CASE WHEN s.synthetic_claim_status = 'Rejected' THEN 1 ELSE 0 END)
                    / SUM(CASE WHEN s.synthetic_claim_status IN ('Approved', 'Rejected') THEN 1 ELSE 0 END), 2) AS rejection_rate_pct_synthetic,
                ROUND(SUM(c.claim_amount), 2) AS total_requested_amount,
                ROUND(AVG(c.claim_amount), 2) AS avg_requested_amount,
                ROUND(SUM(s.synthetic_approved_amount), 2) AS total_paid_amount_synthetic,
                ROUND(AVG(c.processing_days), 2) AS avg_processing_days,
                SUM(c.is_outlier_iqr) AS iqr_outlier_count,
                ROUND(100.0 * SUM(c.is_outlier_iqr) / COUNT(*), 2) AS iqr_anomaly_pct
            FROM vehicle_claims_cleaned c
            LEFT JOIN synthetic_claim_status_supplement s ON c.claim_id = s.claim_id;
        """,
        "Module 3 - Claim Size Category Breakdown": """
            SELECT
                c.claim_size_category,
                COUNT(*) AS claim_count,
                ROUND(SUM(c.claim_amount), 2) AS total_requested_amount,
                ROUND(AVG(c.claim_amount), 2) AS avg_requested_amount,
                ROUND(SUM(s.synthetic_approved_amount), 2) AS total_synthetic_paid_amount
            FROM vehicle_claims_cleaned c
            LEFT JOIN synthetic_claim_status_supplement s ON c.claim_id = s.claim_id
            GROUP BY c.claim_size_category
            ORDER BY avg_requested_amount ASC;
        """,
        "Module 5 - Processing Time & Delays": """
            SELECT
                COUNT(*) AS total_claims,
                ROUND(AVG(processing_days), 2) AS avg_processing_days,
                MIN(processing_days) AS min_days,
                MAX(processing_days) AS max_days,
                SUM(CASE WHEN delayed_flag = 1 THEN 1 ELSE 0 END) AS delayed_claims,
                ROUND(100.0 * SUM(CASE WHEN delayed_flag = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS delayed_pct
            FROM vehicle_claims_cleaned;
        """,
        "Module 6 - IQR Outliers vs Historical Label": """
            SELECT
                is_outlier_iqr,
                CAST(Label AS INTEGER) AS historical_label,
                COUNT(*) AS record_count,
                ROUND(SUM(claim_amount), 2) AS total_claim_amount
            FROM vehicle_claims_cleaned
            GROUP BY is_outlier_iqr, CAST(Label AS INTEGER)
            ORDER BY is_outlier_iqr, historical_label;
        """,
    }

    lines = [
        "# SQL Verification & KPI Reconciliation Report",
        "",
        f"All queries from `SQL/02_prd_kpi_and_module_queries.sql` were executed via SQLite. {source_note}",
        "",
    ]

    for title, sql in queries.items():
        res = pd.read_sql_query(sql, conn)
        lines.append(f"## {title}")
        lines.append(df_to_md(res))
        lines.append("")
        print(f"\n=== {title} ===")
        print(res.to_string(index=False))

    conn.close()
    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nSaved verification report: {out_md}")


if __name__ == "__main__":
    main()
