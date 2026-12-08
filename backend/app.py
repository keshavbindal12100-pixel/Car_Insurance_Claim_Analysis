"""
Athenura Insurance Claims Analytics - Phase 2 Backend API
PRD-Compliant REST API built with Python standard library (http.server + sqlite3).

Endpoints:
  GET /api/health           - Health check, DB row count, PRD notices
  GET /api/filters          - Distinct filter options (years, makers, bodytypes, fuel_types)
  GET /api/overview         - Module 1: Claims Overview Analytics & Executive KPIs
  GET /api/claims-status    - Module 2: Claim Approval Analysis (Synthetic status layer)
  GET /api/claim-amounts    - Module 3: Claim Amount Analysis (Requested vs. Synthetic Paid)
  GET /api/categories       - Module 4: Vehicle Category Analysis
  GET /api/processing-time  - Module 5: Claim Processing Time & Delay Analysis
  GET /api/anomalies        - Module 6: Unusual Claims Analysis (Review flags != fraud)
  GET /api/claims           - Paginated claims explorer
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "SQL" / "athenura_claims.db"
DEFAULT_HOST = os.environ.get("ATHENURA_HOST", "127.0.0.1")
DEFAULT_PORT = int(os.environ.get("ATHENURA_PORT", "8000"))

PRD_SYNTHETIC_NOTE = (
    "Claim Approval/Rejection/Pending status and Paid Amounts come from the separate "
    "synthetic practice layer (synthetic_claim_status_supplement); all other fields "
    "come from the delivered vehicle claims layer; this handoff may use the bundled reconstructed aggregate fallback."
)
PRD_ANOMALY_NOTE = (
    "Statistical flags (IQR, Z-score, extreme repair hours) indicate unusual records "
    "for human review only and do NOT prove fraud."
)


_DB_READY = False
_RECONSTRUCTED: bool | None = None


def _database_is_reconstructed() -> bool:
    global _RECONSTRUCTED
    if _RECONSTRUCTED is None:
        with closing(sqlite3.connect(DB_PATH)) as probe:
            row = probe.execute(
                "SELECT 1 FROM pragma_table_info('vehicle_claims_cleaned') WHERE name='data_provenance'"
            ).fetchone()
        _RECONSTRUCTED = row is not None
    return _RECONSTRUCTED


def get_connection() -> sqlite3.Connection:
    ensure_database()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_database() -> None:
    """Ensure the handoff's database is usable (checked once per process)."""
    global _DB_READY, _RECONSTRUCTED
    if _DB_READY:
        return
    if DB_PATH.exists() and DB_PATH.stat().st_size > 0:
        try:
            with closing(sqlite3.connect(DB_PATH)) as probe:
                tables = {
                    row[0]
                    for row in probe.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    )
                }
                reconstructed = probe.execute(
                    "SELECT 1 FROM pragma_table_info('vehicle_claims_cleaned') WHERE name='data_provenance'"
                ).fetchone() is not None
            needed = {"vehicle_claims_cleaned", "synthetic_claim_status_supplement"}
            if reconstructed:
                needed |= {"flagged_records_sample", "issue_summary"}
            if needed <= tables:
                _DB_READY = True
                _RECONSTRUCTED = reconstructed
                return
        except sqlite3.DatabaseError:
            pass
    sys.path.insert(0, str(BASE_DIR))
    from rebuild_database import rebuild
    rebuild()
    _DB_READY = True
    _RECONSTRUCTED = None


def build_where_clause(params: dict[str, list[str]], alias: str = "c") -> tuple[str, list[Any]]:
    clauses: list[str] = []
    args: list[Any] = []

    year = params.get("year", [None])[0]
    if year and year.upper() != "ALL":
        clauses.append(f"{alias}.claim_year = ?")
        args.append(int(year))

    maker = params.get("maker", [None])[0]
    if maker and maker.upper() != "ALL":
        clauses.append(f"{alias}.Maker = ?")
        args.append(maker)

    bodytype = params.get("bodytype", [None])[0]
    if bodytype and bodytype.upper() != "ALL":
        clauses.append(f"{alias}.Bodytype = ?")
        args.append(bodytype)

    fuel = params.get("fuel_type", [None])[0]
    if fuel and fuel.upper() != "ALL":
        clauses.append(f"{alias}.Fuel_type = ?")
        args.append(fuel)

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return where_sql, args


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(r) for r in rows]


class ClaimsAPIHandler(BaseHTTPRequestHandler):
    server_version = "AthenuraClaimsAPI/1.0"

    def _send_json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def log_message(self, format: str, *args: Any) -> None:
        # Keep server logs concise
        print(f"[API] {self.address_string()} - {format % args}")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        params = parse_qs(parsed.query)

        try:
            if path == "/" or path == "/api/health":
                self._handle_health()
            elif path == "/api/filters":
                self._handle_filters()
            elif path == "/api/overview":
                self._handle_overview(params)
            elif path == "/api/claims-status":
                self._handle_claims_status(params)
            elif path == "/api/claim-amounts":
                self._handle_claim_amounts(params)
            elif path == "/api/categories":
                self._handle_categories(params)
            elif path == "/api/processing-time":
                self._handle_processing_time(params)
            elif path == "/api/anomalies":
                self._handle_anomalies(params)
            elif path == "/api/heatmap":
                self._handle_heatmap(params)
            elif path == "/api/claims":
                self._handle_claims(params)
            else:
                self._send_json(404, {"error": "Endpoint not found", "path": path})
        except ValueError as exc:
            self._send_json(400, {"error": f"Invalid query parameter: {exc}"})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            try:
                self._send_json(500, {"error": str(exc)})
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _handle_health(self) -> None:
        with closing(get_connection()) as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS total_claims, ROUND(SUM(claim_amount), 2) AS total_claim_amount FROM vehicle_claims_cleaned"
            ).fetchone()
        self._send_json(
            200,
            {
                "status": "ok",
                "service": "Athenura Insurance Claims Analytics API",
                "database": str(DB_PATH.name),
                "total_claims": row["total_claims"],
                "total_claim_amount": row["total_claim_amount"],
                "data_provenance": "bundled dashboard aggregate recovery" if _database_is_reconstructed() else "vehicle_claims_cleaned.csv",
                "prd_notes": {
                    "synthetic_layer": PRD_SYNTHETIC_NOTE,
                    "anomaly_policy": PRD_ANOMALY_NOTE,
                },
            },
        )

    def _handle_filters(self) -> None:
        with closing(get_connection()) as conn:
            years = [
                r[0]
                for r in conn.execute(
                    "SELECT DISTINCT claim_year FROM vehicle_claims_cleaned ORDER BY claim_year"
                ).fetchall()
            ]
            makers = [
                r[0]
                for r in conn.execute(
                    "SELECT Maker FROM vehicle_claims_cleaned GROUP BY Maker ORDER BY COUNT(*) DESC"
                ).fetchall()
            ]
            bodytypes = [
                r[0]
                for r in conn.execute(
                    "SELECT Bodytype FROM vehicle_claims_cleaned GROUP BY Bodytype ORDER BY COUNT(*) DESC"
                ).fetchall()
            ]
            fuel_types = [
                r[0]
                for r in conn.execute(
                    "SELECT Fuel_type FROM vehicle_claims_cleaned GROUP BY Fuel_type ORDER BY COUNT(*) DESC"
                ).fetchall()
            ]
        self._send_json(
            200,
            {
                "years": years,
                "makers": makers,
                "bodytypes": bodytypes,
                "fuel_types": fuel_types,
            },
        )

    def _handle_overview(self, params: dict[str, list[str]]) -> None:
        where_sql, args = build_where_clause(params, "c")
        with closing(get_connection()) as conn:
            kpis = dict(
                conn.execute(
                    f"""
                    SELECT
                        COUNT(*) AS total_claims,
                        SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END) AS approved_claims_synthetic,
                        SUM(CASE WHEN s.synthetic_claim_status = 'Rejected' THEN 1 ELSE 0 END) AS rejected_claims_synthetic,
                        SUM(CASE WHEN s.synthetic_claim_status = 'Pending'  THEN 1 ELSE 0 END) AS pending_claims_synthetic,
                        SUM(CASE WHEN s.synthetic_claim_status IN ('Approved', 'Rejected') THEN 1 ELSE 0 END) AS decided_claims_synthetic,
                        ROUND(
                            100.0 * SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END)
                            / NULLIF(SUM(CASE WHEN s.synthetic_claim_status IN ('Approved', 'Rejected') THEN 1 ELSE 0 END), 0),
                            2
                        ) AS claim_approval_rate_pct_synthetic,
                        ROUND(
                            100.0 * SUM(CASE WHEN s.synthetic_claim_status = 'Rejected' THEN 1 ELSE 0 END)
                            / NULLIF(SUM(CASE WHEN s.synthetic_claim_status IN ('Approved', 'Rejected') THEN 1 ELSE 0 END), 0),
                            2
                        ) AS claim_rejection_rate_pct_synthetic,
                        ROUND(COALESCE(SUM(c.claim_amount), 0), 2) AS total_requested_amount,
                        ROUND(COALESCE(AVG(c.claim_amount), 0), 2) AS avg_requested_amount,
                        ROUND(COALESCE(MAX(c.claim_amount), 0), 2) AS max_requested_amount,
                        ROUND(COALESCE(SUM(s.synthetic_approved_amount), 0), 2) AS total_paid_amount_synthetic,
                        ROUND(COALESCE(AVG(c.processing_days), 0), 2) AS avg_processing_days,
                        SUM(CASE WHEN c.delayed_flag = 1 THEN 1 ELSE 0 END) AS delayed_claims,
                        ROUND(100.0 * SUM(CASE WHEN c.delayed_flag = 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 2) AS delayed_claims_pct,
                        SUM(c.is_outlier_iqr) AS iqr_outlier_count,
                        ROUND(100.0 * SUM(c.is_outlier_iqr) / NULLIF(COUNT(*), 0), 2) AS anomaly_percentage_pct,
                        SUM(c.is_extreme_repair_hours) AS extreme_repair_hours_count,
                        SUM(CASE WHEN c.Label = 1 THEN 1 ELSE 0 END) AS historical_label_1_count
                    FROM vehicle_claims_cleaned c
                    LEFT JOIN synthetic_claim_status_supplement s ON c.claim_id = s.claim_id
                    {where_sql}
                    """,
                    args,
                ).fetchone()
            )
            yearly_trend = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        c.claim_year,
                        COUNT(*) AS claim_count,
                        ROUND(SUM(c.claim_amount), 2) AS total_requested_amount
                    FROM vehicle_claims_cleaned c
                    {where_sql}
                    GROUP BY c.claim_year
                    ORDER BY c.claim_year
                    """,
                    args,
                ).fetchall()
            )
            top_makers = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        c.Maker,
                        COUNT(*) AS claim_count,
                        ROUND(SUM(c.claim_amount), 2) AS total_requested_amount
                    FROM vehicle_claims_cleaned c
                    {where_sql}
                    GROUP BY c.Maker
                    ORDER BY claim_count DESC
                    LIMIT 10
                    """,
                    args,
                ).fetchall()
            )
        self._send_json(
            200,
            {
                "kpis": kpis,
                "yearly_trend": yearly_trend,
                "top_makers": top_makers,
                "synthetic_note": PRD_SYNTHETIC_NOTE,
            },
        )

    def _handle_claims_status(self, params: dict[str, list[str]]) -> None:
        where_sql, args = build_where_clause(params, "c")
        with closing(get_connection()) as conn:
            by_maker = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        c.Maker,
                        COUNT(*) AS total_claims,
                        SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END) AS approved,
                        SUM(CASE WHEN s.synthetic_claim_status = 'Rejected' THEN 1 ELSE 0 END) AS rejected,
                        SUM(CASE WHEN s.synthetic_claim_status = 'Pending'  THEN 1 ELSE 0 END) AS pending,
                        ROUND(
                            100.0 * SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END)
                            / NULLIF(SUM(CASE WHEN s.synthetic_claim_status IN ('Approved', 'Rejected') THEN 1 ELSE 0 END), 0),
                            2
                        ) AS approval_rate_pct
                    FROM vehicle_claims_cleaned c
                    JOIN synthetic_claim_status_supplement s ON c.claim_id = s.claim_id
                    {where_sql}
                    GROUP BY c.Maker
                    ORDER BY total_claims DESC
                    LIMIT 15
                    """,
                    args,
                ).fetchall()
            )
            by_size = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        c.claim_size_category,
                        COUNT(*) AS total_claims,
                        SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END) AS approved,
                        SUM(CASE WHEN s.synthetic_claim_status = 'Rejected' THEN 1 ELSE 0 END) AS rejected,
                        SUM(CASE WHEN s.synthetic_claim_status = 'Pending'  THEN 1 ELSE 0 END) AS pending
                    FROM vehicle_claims_cleaned c
                    JOIN synthetic_claim_status_supplement s ON c.claim_id = s.claim_id
                    {where_sql}
                    GROUP BY c.claim_size_category
                    """,
                    args,
                ).fetchall()
            )
            by_year = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        c.claim_year,
                        COUNT(*) AS total_claims,
                        SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END) AS approved,
                        SUM(CASE WHEN s.synthetic_claim_status = 'Rejected' THEN 1 ELSE 0 END) AS rejected,
                        SUM(CASE WHEN s.synthetic_claim_status = 'Pending'  THEN 1 ELSE 0 END) AS pending,
                        ROUND(
                            100.0 * SUM(CASE WHEN s.synthetic_claim_status = 'Approved' THEN 1 ELSE 0 END)
                            / NULLIF(SUM(CASE WHEN s.synthetic_claim_status IN ('Approved', 'Rejected') THEN 1 ELSE 0 END), 0),
                            2
                        ) AS approval_rate_pct
                    FROM vehicle_claims_cleaned c
                    JOIN synthetic_claim_status_supplement s ON c.claim_id = s.claim_id
                    {where_sql}
                    GROUP BY c.claim_year
                    ORDER BY c.claim_year
                    """,
                    args,
                ).fetchall()
            )
        self._send_json(
            200,
            {
                "is_synthetic": True,
                "synthetic_note": PRD_SYNTHETIC_NOTE,
                "by_maker": by_maker,
                "by_size_category": by_size,
                "by_year": by_year,
            },
        )

    def _handle_claim_amounts(self, params: dict[str, list[str]]) -> None:
        where_sql, args = build_where_clause(params, "c")
        with closing(get_connection()) as conn:
            by_size = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        c.claim_size_category,
                        COUNT(*) AS claim_count,
                        ROUND(SUM(c.claim_amount), 2) AS total_requested_amount,
                        ROUND(AVG(c.claim_amount), 2) AS avg_requested_amount,
                        ROUND(MIN(c.claim_amount), 2) AS min_requested_amount,
                        ROUND(MAX(c.claim_amount), 2) AS max_requested_amount,
                        ROUND(COALESCE(SUM(s.synthetic_approved_amount), 0), 2) AS total_synthetic_paid_amount
                    FROM vehicle_claims_cleaned c
                    LEFT JOIN synthetic_claim_status_supplement s ON c.claim_id = s.claim_id
                    {where_sql}
                    GROUP BY c.claim_size_category
                    ORDER BY avg_requested_amount ASC
                    """,
                    args,
                ).fetchall()
            )
            issues_note = None
            if _database_is_reconstructed():
                top_issues = rows_to_dicts(
                    conn.execute(
                        """
                        SELECT issue, claim_count, total_requested_amount, avg_requested_amount
                        FROM issue_summary ORDER BY total_requested_amount DESC LIMIT 10
                        """
                    ).fetchall()
                )
                issues_note = (
                    "Issue-level data is only available as a portfolio-wide Top-10 summary in the "
                    "recovered dataset, so this chart does not react to the filters."
                )
            else:
                top_issues = rows_to_dicts(
                    conn.execute(
                        f"""
                        SELECT
                            c.issue,
                            COUNT(*) AS claim_count,
                            ROUND(SUM(c.claim_amount), 2) AS total_requested_amount,
                            ROUND(AVG(c.claim_amount), 2) AS avg_requested_amount
                        FROM vehicle_claims_cleaned c
                        {where_sql}
                        GROUP BY c.issue
                        ORDER BY total_requested_amount DESC
                        LIMIT 10
                        """,
                        args,
                    ).fetchall()
                )
        self._send_json(
            200,
            {
                "by_size_category": by_size,
                "top_issues": top_issues,
                "top_issues_note": issues_note,
                "synthetic_note": PRD_SYNTHETIC_NOTE,
            },
        )

    def _handle_categories(self, params: dict[str, list[str]]) -> None:
        where_sql, args = build_where_clause(params, "c")
        with closing(get_connection()) as conn:
            by_bodytype = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        c.Bodytype,
                        COUNT(*) AS claim_count,
                        ROUND(SUM(c.claim_amount), 2) AS total_claim_amount,
                        ROUND(AVG(c.claim_amount), 2) AS avg_claim_amount
                    FROM vehicle_claims_cleaned c
                    {where_sql}
                    GROUP BY c.Bodytype
                    ORDER BY claim_count DESC
                    """,
                    args,
                ).fetchall()
            )
            by_fuel = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        c.Fuel_type,
                        COUNT(*) AS claim_count,
                        ROUND(SUM(c.claim_amount), 2) AS total_claim_amount,
                        ROUND(AVG(c.claim_amount), 2) AS avg_claim_amount
                    FROM vehicle_claims_cleaned c
                    {where_sql}
                    GROUP BY c.Fuel_type
                    ORDER BY claim_count DESC
                    """,
                    args,
                ).fetchall()
            )
            by_gearbox = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        c.Gearbox,
                        COUNT(*) AS claim_count,
                        ROUND(SUM(c.claim_amount), 2) AS total_claim_amount,
                        ROUND(AVG(c.claim_amount), 2) AS avg_claim_amount
                    FROM vehicle_claims_cleaned c
                    {where_sql}
                    GROUP BY c.Gearbox
                    ORDER BY claim_count DESC
                    """,
                    args,
                ).fetchall()
            )
        self._send_json(
            200,
            {
                "by_bodytype": by_bodytype,
                "by_fuel_type": by_fuel,
                "by_gearbox": by_gearbox,
            },
        )

    def _handle_processing_time(self, params: dict[str, list[str]]) -> None:
        where_sql, args = build_where_clause(params, "c")
        with closing(get_connection()) as conn:
            summary = dict(
                conn.execute(
                    f"""
                    SELECT
                        COUNT(*) AS total_claims,
                        ROUND(COALESCE(AVG(c.processing_days), 0), 2) AS avg_processing_days,
                        MIN(c.processing_days) AS min_processing_days,
                        MAX(c.processing_days) AS max_processing_days,
                        SUM(CASE WHEN c.delayed_flag = 1 THEN 1 ELSE 0 END) AS delayed_claims,
                        ROUND(100.0 * SUM(CASE WHEN c.delayed_flag = 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 2) AS delayed_claims_pct
                    FROM vehicle_claims_cleaned c
                    {where_sql}
                    """,
                    args,
                ).fetchone()
            )
            distribution = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        CAST(c.processing_days AS INTEGER) AS processing_days,
                        COUNT(*) AS claim_count
                    FROM vehicle_claims_cleaned c
                    {where_sql}
                    GROUP BY CAST(c.processing_days AS INTEGER)
                    ORDER BY processing_days ASC
                    """,
                    args,
                ).fetchall()
            )
            delayed_by_maker = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        c.Maker,
                        COUNT(*) AS total_claims,
                        SUM(CASE WHEN c.delayed_flag = 1 THEN 1 ELSE 0 END) AS delayed_claims,
                        ROUND(100.0 * SUM(CASE WHEN c.delayed_flag = 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 2) AS delayed_pct
                    FROM vehicle_claims_cleaned c
                    {where_sql}
                    GROUP BY c.Maker
                    ORDER BY delayed_claims DESC
                    LIMIT 10
                    """,
                    args,
                ).fetchall()
            )
        self._send_json(
            200,
            {
                "summary": summary,
                "distribution": distribution,
                "delayed_by_maker": delayed_by_maker,
            },
        )

    def _handle_anomalies(self, params: dict[str, list[str]]) -> None:
        where_sql, args = build_where_clause(params, "c")
        limit = min(max(int(params.get("limit", ["25"])[0]), 1), 200)
        offset = max(int(params.get("offset", ["0"])[0]), 0)

        with closing(get_connection()) as conn:
            by_reason = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        c.anomaly_reason,
                        COUNT(*) AS record_count,
                        ROUND(SUM(c.claim_amount), 2) AS total_claim_amount,
                        ROUND(AVG(c.claim_amount), 2) AS avg_claim_amount
                    FROM vehicle_claims_cleaned c
                    {where_sql}
                    GROUP BY c.anomaly_reason
                    ORDER BY record_count DESC
                    """,
                    args,
                ).fetchall()
            )
            outlier_vs_label = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        c.is_outlier_iqr,
                        CAST(c.Label AS INTEGER) AS historical_label,
                        COUNT(*) AS record_count,
                        ROUND(SUM(c.claim_amount), 2) AS total_claim_amount
                    FROM vehicle_claims_cleaned c
                    {where_sql}
                    GROUP BY c.is_outlier_iqr, CAST(c.Label AS INTEGER)
                    ORDER BY c.is_outlier_iqr, historical_label
                    """,
                    args,
                ).fetchall()
            )

            flagged_note = None
            if _database_is_reconstructed():
                # Row-level detail (model, repair hours, z-score) only survives for the
                # top flagged records carried in the dashboard payload.
                sub, sub_args = [], []
                year = params.get("year", [None])[0]
                if year and year.upper() != "ALL":
                    sub.append("claim_year = ?")
                    sub_args.append(int(year))
                maker = params.get("maker", [None])[0]
                if maker and maker.upper() != "ALL":
                    sub.append("Maker = ?")
                    sub_args.append(maker)
                sub_where = ("WHERE " + " AND ".join(sub)) if sub else ""
                flagged_records = rows_to_dicts(
                    conn.execute(
                        f"""
                        SELECT claim_id, claim_year, Maker, Genmodel, issue,
                               ROUND(claim_amount, 2) AS claim_amount,
                               ROUND(repair_hours, 1) AS repair_hours,
                               processing_days,
                               ROUND(zscore_amount, 2) AS zscore_amount,
                               anomaly_reason, is_extreme_repair_hours,
                               CAST(Label AS INTEGER) AS historical_label
                        FROM flagged_records_sample
                        {sub_where}
                        ORDER BY claim_amount DESC, repair_hours DESC
                        LIMIT ? OFFSET ?
                        """,
                        [*sub_args, limit, offset],
                    ).fetchall()
                )
                flagged_note = (
                    "Showing the top flagged records preserved in the recovered dataset "
                    "(filtered by Year/Maker only)."
                )
            else:
                flag_clause = "(c.is_outlier_iqr = 1 OR c.is_extreme_repair_hours = 1)"
                flagged_where = f"{where_sql} AND {flag_clause}" if where_sql else f"WHERE {flag_clause}"
                flagged_records = rows_to_dicts(
                    conn.execute(
                        f"""
                        SELECT
                            c.claim_id,
                            c.claim_year,
                            c.Maker,
                            c.Genmodel,
                            c.issue,
                            ROUND(c.claim_amount, 2) AS claim_amount,
                            ROUND(c.repair_hours, 1) AS repair_hours,
                            CAST(c.processing_days AS INTEGER) AS processing_days,
                            ROUND(c.zscore_amount, 2) AS zscore_amount,
                            c.anomaly_reason,
                            c.is_extreme_repair_hours,
                            CAST(c.Label AS INTEGER) AS historical_label
                        FROM vehicle_claims_cleaned c
                        {flagged_where}
                        ORDER BY c.claim_amount DESC, c.repair_hours DESC
                        LIMIT ? OFFSET ?
                        """,
                        [*args, limit, offset],
                    ).fetchall()
                )
        self._send_json(
            200,
            {
                "anomaly_policy_note": PRD_ANOMALY_NOTE,
                "by_reason": by_reason,
                "outlier_vs_label_crosstab": outlier_vs_label,
                "flagged_records": flagged_records,
                "flagged_records_note": flagged_note,
                "pagination": {"limit": limit, "offset": offset},
            },
        )

    def _handle_heatmap(self, params: dict[str, list[str]]) -> None:
        where_sql, args = build_where_clause(params, "c")
        with closing(get_connection()) as conn:
            top = [r[0] for r in conn.execute(
                f"SELECT c.Maker FROM vehicle_claims_cleaned c {where_sql} GROUP BY c.Maker ORDER BY COUNT(*) DESC LIMIT 12", args)]
            cells = rows_to_dicts(conn.execute(
                f"SELECT c.Maker, c.claim_year, COUNT(*) AS claim_count FROM vehicle_claims_cleaned c {where_sql} GROUP BY c.Maker, c.claim_year", args).fetchall())
        self._send_json(200, {"makers": top, "cells": [c for c in cells if c["Maker"] in top]})

    def _handle_claims(self, params: dict[str, list[str]]) -> None:
        where_sql, args = build_where_clause(params, "c")
        clauses = [where_sql[6:]] if where_sql else []

        status = params.get("status", [None])[0]
        if status and status.upper() != "ALL":
            clauses.append("s.synthetic_claim_status = ?")
            args.append(status)

        search = params.get("search", [None])[0]
        if search:
            clauses.append(
                "(c.Maker LIKE ? ESCAPE '\\' OR c.Genmodel LIKE ? ESCAPE '\\' OR c.issue LIKE ? ESCAPE '\\')"
            )
            escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{escaped}%"
            args.extend([like, like, like])

        full_where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        sortable = {
            "claim_id": "c.claim_id", "claim_year": "c.claim_year", "Maker": "c.Maker",
            "Genmodel": "c.Genmodel", "Bodytype": "c.Bodytype", "claim_amount": "c.claim_amount",
            "processing_days": "c.processing_days", "anomaly_reason": "c.anomaly_reason",
            "synthetic_claim_status": "s.synthetic_claim_status",
            "synthetic_approved_amount": "s.synthetic_approved_amount",
        }
        sort_col = sortable.get(params.get("sort", ["claim_id"])[0], "c.claim_id")
        sort_dir = "DESC" if params.get("dir", ["asc"])[0].lower() == "desc" else "ASC"
        limit = min(max(int(params.get("limit", ["25"])[0]), 1), 100)
        offset = max(int(params.get("offset", ["0"])[0]), 0)

        with closing(get_connection()) as conn:
            total = conn.execute(
                f"""
                SELECT COUNT(*)
                FROM vehicle_claims_cleaned c
                LEFT JOIN synthetic_claim_status_supplement s ON c.claim_id = s.claim_id
                {full_where}
                """,
                args,
            ).fetchone()[0]
            items = rows_to_dicts(
                conn.execute(
                    f"""
                    SELECT
                        c.claim_id, c.claim_year, c.claim_month, c.Maker, c.Genmodel,
                        c.Bodytype, c.Fuel_type, c.issue,
                        ROUND(c.claim_amount, 2) AS claim_amount,
                        c.claim_size_category,
                        CAST(c.processing_days AS INTEGER) AS processing_days,
                        c.delayed_flag, c.anomaly_reason,
                        CAST(c.Label AS INTEGER) AS historical_label,
                        s.synthetic_claim_status, s.synthetic_approved_amount
                    FROM vehicle_claims_cleaned c
                    LEFT JOIN synthetic_claim_status_supplement s ON c.claim_id = s.claim_id
                    {full_where}
                    ORDER BY {sort_col} {sort_dir}, c.claim_id ASC
                    LIMIT ? OFFSET ?
                    """,
                    [*args, limit, offset],
                ).fetchall()
            )
        self._send_json(
            200,
            {
                "total": total,
                "limit": limit,
                "offset": offset,
                "items": items,
            },
        )


def main() -> None:
    ensure_database()
    try:
        server = ThreadingHTTPServer((DEFAULT_HOST, DEFAULT_PORT), ClaimsAPIHandler)
    except OSError as exc:
        raise SystemExit(
            f"Could not start on {DEFAULT_HOST}:{DEFAULT_PORT} ({exc}). "
            "Is another backend already running? Set ATHENURA_PORT to use another port."
        )
    print(f"Athenura Claims Backend API running on http://{DEFAULT_HOST}:{DEFAULT_PORT}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down backend server...")
        server.server_close()


if __name__ == "__main__":
    main()
